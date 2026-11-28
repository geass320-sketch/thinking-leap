import copy
import json
import unittest
from pathlib import Path

from thinking_leap.core import InvalidData, load_cards, match_task, validate_card
from thinking_leap.evaluation import compare_experiment, validate_experiment

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class CardsTests(unittest.TestCase):
    def setUp(self):
        self.card = read("memory/cards/LC-001-shared-control.json")

    def test_card_examples_validate(self):
        self.assertEqual(len(load_cards(ROOT / "memory/cards")), 2)

    def test_validated_requires_evidence_and_approval(self):
        c = copy.deepcopy(self.card)
        c["status"] = "validated"
        with self.assertRaises(InvalidData):
            validate_card(c)
        c["evidence_refs"] = ["logs/experiment-01.json"]
        c["approval"] = {"reviewer": "human-reviewer", "date": "2026-11-20"}
        validate_card(c)

    def test_reframing_requires_changed_unit(self):
        c = copy.deepcopy(self.card)
        c["new_unit"] = c["old_unit"]
        with self.assertRaises(InvalidData):
            validate_card(c)

    def test_no_self_relation(self):
        c = copy.deepcopy(self.card)
        c["relations"][0]["target"] = c["id"]
        with self.assertRaises(InvalidData):
            validate_card(c)

    def test_no_overlapping_domain_labels(self):
        c = copy.deepcopy(self.card)
        c["candidate_domains"].append("blender")
        with self.assertRaises(InvalidData):
            validate_card(c)


class MatchTests(unittest.TestCase):
    def setUp(self):
        self.cards = load_cards(ROOT / "memory/cards")
        self.blender = read("examples/tasks/blender-consistency.json")

    def test_blender_matches_reframing_card_for_manual_pilot(self):
        result = match_task(self.blender, self.cards)
        self.assertEqual(result["recommendation"], "consider_manual_pilot")
        shared = next(x for x in result["matches"] if x["card_id"] == "LC-001")
        self.assertTrue(shared["precheck_passed"])
        self.assertEqual(shared["structural_overlap"], 1.0)
        self.assertEqual(shared["card_status"], "hypothesis")
        self.assertEqual(shared["next_step"], "manual_pilot_with_verification")

    def test_unknown_and_false_conditions_block_transfer(self):
        task = read("examples/tasks/ae-transfer.json")
        result = match_task(task, self.cards)
        shared = next(x for x in result["matches"] if x["card_id"] == "LC-001")
        self.assertEqual(result["recommendation"], "baseline_or_precheck")
        self.assertEqual(shared["domain_relation"], "transfer_hypothesis")
        self.assertIn("precondition unverified: shared_controller_exists", shared["blockers"])
        self.assertIn("precondition false: exception_rules_identified", shared["blockers"])

    def test_simple_task_is_not_forced_into_leap(self):
        result = match_task(read("examples/tasks/single-task.json"), self.cards)
        self.assertEqual(result["matches"], [])
        self.assertEqual(result["recommendation"], "baseline_or_precheck")

    def test_high_risk_blocks_manual_pilot(self):
        task = copy.deepcopy(self.blender)
        task["risk"] = "high"
        result = match_task(task, self.cards)
        shared = next(x for x in result["matches"] if x["card_id"] == "LC-001")
        self.assertFalse(shared["precheck_passed"])
        self.assertIn("medium/high-risk task requires human authorization", shared["blockers"])

    def test_false_condition_blocks_manual_pilot(self):
        task = copy.deepcopy(self.blender)
        task["observed_conditions"]["shared_controller_exists"] = False
        result = match_task(task, self.cards)
        shared = next(x for x in result["matches"] if x["card_id"] == "LC-001")
        self.assertFalse(shared["precheck_passed"])

    def test_conflict_relation_is_reported(self):
        cards = copy.deepcopy(self.cards)
        cards[0]["relations"].append({"type": "conflicts_with", "target": cards[1]["id"], "reason": "demo conflict"})
        task = copy.deepcopy(self.blender)
        task["pattern_tags"].append("single_source")
        result = match_task(task, cards)
        affected = next(x for x in result["matches"] if x["card_id"] == cards[0]["id"])
        self.assertTrue(any("conflicts with matched card" in x for x in affected["blockers"]))

    def test_match_does_not_edit_cards(self):
        before = copy.deepcopy(self.cards)
        match_task(self.blender, self.cards)
        self.assertEqual(before, self.cards)

    def test_bool_condition_value_rejected_when_integer(self):
        task = copy.deepcopy(self.blender)
        task["observed_conditions"]["shared_controller_exists"] = 1
        with self.assertRaises(InvalidData):
            match_task(task, self.cards)


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        self.exp = read("examples/experiments/synthetic-pair.json")

    def test_synthetic_never_counts_as_verified_result(self):
        result = compare_experiment(self.exp)
        self.assertEqual(result["verdict"], "illustration_only")
        self.assertEqual(result["metrics"]["elapsed_minutes"]["reduction_percent"], 58.33)

    def test_real_without_evidence_rejected(self):
        exp = copy.deepcopy(self.exp)
        exp["data_kind"] = "measured"
        with self.assertRaises(InvalidData):
            validate_experiment(exp)

    def test_measured_pair_is_only_one_promising_observation(self):
        exp = copy.deepcopy(self.exp)
        exp["data_kind"] = "measured"
        exp["baseline"]["evidence_refs"] = ["evidence/baseline.log"]
        exp["leap"]["evidence_refs"] = ["evidence/leap.log"]
        result = compare_experiment(exp)
        self.assertEqual(result["verdict"], "promising_single_observation")

    def test_quality_gate_blocks_gain_claim(self):
        exp = copy.deepcopy(self.exp)
        exp["data_kind"] = "measured"
        exp["baseline"]["evidence_refs"] = ["evidence/baseline.log"]
        exp["leap"]["evidence_refs"] = ["evidence/leap.log"]
        exp["leap"]["acceptance_passed"] = False
        self.assertEqual(compare_experiment(exp)["verdict"], "quality_gate_failed")

    def test_different_tools_not_comparable(self):
        exp = copy.deepcopy(self.exp)
        exp["data_kind"] = "measured"
        exp["baseline"]["evidence_refs"] = ["evidence/baseline.log"]
        exp["leap"]["evidence_refs"] = ["evidence/leap.log"]
        exp["comparability"]["same_tools"] = False
        self.assertEqual(compare_experiment(exp)["verdict"], "not_comparable")

    def test_tradeoff_not_claimed_as_net_gain(self):
        exp = copy.deepcopy(self.exp)
        exp["data_kind"] = "measured"
        exp["baseline"]["evidence_refs"] = ["evidence/baseline.log"]
        exp["leap"]["evidence_refs"] = ["evidence/leap.log"]
        exp["leap"]["total_cost_usd"] = 5.0
        self.assertEqual(compare_experiment(exp)["verdict"], "tradeoff_or_no_gain")

    def test_reject_invalid_negative_and_nonfinite_metrics(self):
        for value in (-1, float('inf'), float('nan'), True):
            exp = copy.deepcopy(self.exp)
            exp["baseline"]["elapsed_minutes"] = value
            with self.subTest(value=value), self.assertRaises(InvalidData):
                validate_experiment(exp)


if __name__ == "__main__":
    unittest.main()
