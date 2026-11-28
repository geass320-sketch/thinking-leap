"""Release regressions for dependency eligibility, small costs and JSON types."""
import copy
import json
import unittest
from pathlib import Path

from thinking_leap.core import InvalidData, match_task, validate_card
from thinking_leap.evaluation import compare_experiment
from thinking_leap.reframing import validate_goal_case


ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def depends_on(target):
    return {"type": "depends_on", "target": target, "reason": "Required for this path"}


class DependencyRegressionTests(unittest.TestCase):
    def setUp(self):
        self.task = read("examples/tasks/blender-consistency.json")
        source = read("memory/cards/LC-001-shared-control.json")
        self.cards = []
        for card_id in ("A", "B", "C"):
            card = copy.deepcopy(source)
            card["id"] = card_id
            card["relations"] = []
            if card_id != "A":
                # Dependencies need not be direct tag matches to this task.
                card["pattern_tags"] = ["supporting_capability"]
            self.cards.append(card)
        self.cards[0]["relations"] = [depends_on("B")]

    def root_result(self):
        rows = match_task(self.task, self.cards)["matches"]
        return next(row for row in rows if row["card_id"] == "A")

    def test_deprecated_dependency_blocks_trial(self):
        self.cards[1]["status"] = "deprecated"
        row = self.root_result()
        self.assertFalse(row["precheck_passed"])
        self.assertIn("dependency card deprecated: B", row["blockers"])

    def test_missing_dependency_blocks_trial(self):
        self.cards = self.cards[:1]
        self.assertIn("missing dependency card: B", self.root_result()["blockers"])

    def test_dependency_conditions_must_be_true(self):
        self.cards[1]["preconditions"] = ["dependency_ready"]
        for observed in (False, None):
            with self.subTest(observed=observed):
                self.task["observed_conditions"]["dependency_ready"] = observed
                row = self.root_result()
                self.assertFalse(row["precheck_passed"])
                self.assertTrue(any("B/dependency_ready" in reason for reason in row["blockers"]))

    def test_transitive_condition_is_checked(self):
        self.cards[1]["relations"] = [depends_on("C")]
        self.cards[2]["preconditions"] = ["third_ready"]
        self.task["observed_conditions"]["third_ready"] = False
        self.assertIn("dependency precondition false: C/third_ready", self.root_result()["blockers"])

    def test_transitive_missing_dependency_is_checked(self):
        self.cards[1]["relations"] = [depends_on("missing")]
        self.assertIn("missing dependency card: missing", self.root_result()["blockers"])

    def test_cycle_is_reported_instead_of_recursing_forever(self):
        self.cards[1]["relations"] = [depends_on("C")]
        self.cards[2]["relations"] = [depends_on("A")]
        row = self.root_result()
        self.assertFalse(row["precheck_passed"])
        self.assertIn("dependency cycle: A -> B -> C -> A", row["blockers"])

    def test_unverified_dependency_domain_blocks_trial(self):
        self.cards[1]["documented_domains"] = []
        self.cards[1]["candidate_domains"] = ["blender"]
        row = self.root_result()
        self.assertFalse(row["precheck_passed"])
        self.assertIn("dependency cross-domain mapping requires local validation: B", row["blockers"])

    def test_valid_transitive_dependencies_do_not_need_matching_tags(self):
        self.cards[1]["relations"] = [depends_on("C")]
        before = copy.deepcopy((self.task, self.cards))
        self.assertTrue(self.root_result()["precheck_passed"])
        self.assertEqual(before, (self.task, self.cards))

    def test_duplicate_ids_cannot_make_dependency_resolution_ambiguous(self):
        self.cards.append(copy.deepcopy(self.cards[1]))
        with self.assertRaises(InvalidData):
            self.root_result()


class PrecisionRegressionTests(unittest.TestCase):
    def setUp(self):
        self.exp = read("examples/experiments/synthetic-pair.json")
        self.exp["data_kind"] = "measured"
        for name in ("baseline", "leap"):
            self.exp[name]["evidence_refs"] = [f"{name}.log"]

    def test_tiny_cost_regression_prevents_unqualified_gain_verdict(self):
        self.exp["baseline"]["total_cost_usd"] = 0.00001
        self.exp["leap"]["total_cost_usd"] = 0.00004
        result = compare_experiment(self.exp)
        self.assertEqual(result["verdict"], "tradeoff_or_no_gain")
        self.assertLess(result["metrics"]["total_cost_usd"]["saved"], 0)
        self.assertEqual(result["metrics"]["total_cost_usd"]["reduction_percent"], -300.0)

    def test_tiny_real_improvement_is_not_rounded_away(self):
        self.exp["leap"] = copy.deepcopy(self.exp["baseline"])
        self.exp["baseline"]["total_cost_usd"] = 0.00001
        self.exp["leap"]["total_cost_usd"] = 0.000009
        result = compare_experiment(self.exp)
        self.assertEqual(result["verdict"], "promising_single_observation")
        self.assertGreater(result["metrics"]["total_cost_usd"]["saved"], 0)

    def test_small_negative_percent_retains_its_sign(self):
        self.exp["baseline"]["total_cost_usd"] = 1000000
        self.exp["leap"]["total_cost_usd"] = 1000000.00001
        metric = compare_experiment(self.exp)["metrics"]["total_cost_usd"]
        self.assertLess(metric["saved"], 0)
        self.assertLess(metric["reduction_percent"], 0)

    def test_extreme_percentage_does_not_emit_nonfinite_json(self):
        self.exp["baseline"]["total_cost_usd"] = 1e-308
        self.exp["leap"]["total_cost_usd"] = 1e308
        result = compare_experiment(self.exp)
        self.assertEqual(result["verdict"], "tradeoff_or_no_gain")
        self.assertIsNone(result["metrics"]["total_cost_usd"]["reduction_percent"])
        json.dumps(result, allow_nan=False)


class EnumTypeRegressionTests(unittest.TestCase):
    def test_card_enum_json_types_raise_invalid_data(self):
        for field in ("status", "mechanism"):
            for value in ([], {}, 1, True, None):
                with self.subTest(field=field, value=value):
                    card = read("memory/cards/LC-001-shared-control.json")
                    card[field] = value
                    with self.assertRaises(InvalidData):
                        validate_card(card)

    def test_relation_enum_json_types_raise_invalid_data(self):
        for value in ([], {}, 1, True, None):
            with self.subTest(value=value):
                card = read("memory/cards/LC-001-shared-control.json")
                card["relations"][0]["type"] = value
                with self.assertRaises(InvalidData):
                    validate_card(card)

    def test_goal_request_enum_json_types_raise_invalid_data(self):
        for field in ("goal_confidence", "method_status", "risk"):
            for value in ([], {}, 1, True, None):
                with self.subTest(field=field, value=value):
                    case = read("examples/reframing/shot-style-granularity.json")
                    case["request"][field] = value
                    with self.assertRaises(InvalidData):
                        validate_goal_case(case)

    def test_change_type_json_types_raise_invalid_data(self):
        for value in ([], {}, 1, True, None):
            with self.subTest(value=value):
                case = read("examples/reframing/shot-style-granularity.json")
                case["candidates"][0]["change_type"] = value
                with self.assertRaises(InvalidData):
                    validate_goal_case(case)

    def test_overlap_wrong_types_raise_invalid_data(self):
        task = read("examples/tasks/blender-consistency.json")
        card = read("memory/cards/LC-001-shared-control.json")
        for value in (None, [], {}, True, "0.5", float("inf"), float("nan")):
            with self.subTest(value=value), self.assertRaises(InvalidData):
                match_task(task, [card], minimum_overlap=value)


if __name__ == "__main__":
    unittest.main()
