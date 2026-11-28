import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path

from thinking_leap.core import InvalidData
from thinking_leap.reframing import review_goal_case, validate_goal_case

ROOT = Path(__file__).resolve().parents[1]


def example(name):
    return json.loads((ROOT / "examples/reframing" / name).read_text(encoding="utf-8"))


class GoalReframingTests(unittest.TestCase):
    def setUp(self):
        self.good = example("shot-style-granularity.json")

    def test_examples_all_validate(self):
        for path in sorted((ROOT / "examples/reframing").glob("*.json")):
            with self.subTest(name=path.name):
                validate_goal_case(json.loads(path.read_text(encoding="utf-8")))

    def test_granularity_change_eligible_for_manual_pilot(self):
        result = review_goal_case(self.good)
        self.assertEqual(result["candidates"][0]["status"], "eligible_for_manual_pilot")
        self.assertIn("not independent", result["notice"])

    def test_original_goal_is_unchanged_by_review(self):
        before = copy.deepcopy(self.good)
        review_goal_case(self.good)
        self.assertEqual(before, self.good)

    def test_goal_change_requires_user_decision(self):
        row = review_goal_case(example("goal-change-needs-approval.json"))["candidates"][0]
        self.assertEqual(row["status"], "human_decision_required")
        self.assertNotEqual(row["proposed_outcome"], row["original_goal"])

    def test_hard_constraint_violation_is_rejected(self):
        row = review_goal_case(example("mandatory-method.json"))["candidates"][0]
        self.assertEqual(row["status"], "reject_use_baseline")
        self.assertTrue(row["blockers"])

    def test_mandatory_method_change_needs_approval_even_if_other_flags_true(self):
        case = copy.deepcopy(self.good)
        case["request"]["method_status"] = "mandatory"
        row = review_goal_case(case)["candidates"][0]
        self.assertEqual(row["status"], "human_decision_required")
        self.assertTrue(any("method" in x for x in row["human_decisions"]))

    def test_approval_ref_does_not_authenticate_authorization(self):
        case = copy.deepcopy(self.good)
        case["request"]["risk"] = "high"
        case["candidates"][0]["approval_ref"] = "UNVERIFIED-USER-CONSENT"
        row = review_goal_case(case)["candidates"][0]
        self.assertEqual(row["status"], "human_decision_required")
        self.assertTrue(row["approval_reference_supplied"])

    def test_unverified_precondition_requires_evidence(self):
        row = review_goal_case(example("unknown-precondition.json"))["candidates"][0]
        self.assertEqual(row["status"], "verify_before_pilot")
        self.assertIn("required condition unverified: comp_expression_supported", row["unverified"])

    def test_false_precondition_rejects(self):
        case = copy.deepcopy(self.good)
        case["observed_conditions"]["shot_exceptions_mapped"] = False
        self.assertEqual(review_goal_case(case)["candidates"][0]["status"], "reject_use_baseline")

    def test_unknown_preservation_requires_evidence(self):
        case = copy.deepcopy(self.good)
        case["candidates"][0]["preserves"]["constraints"] = None
        self.assertEqual(review_goal_case(case)["candidates"][0]["status"], "verify_before_pilot")

    def test_explicitly_changed_goal_cannot_be_disguised_as_same_goal(self):
        case = copy.deepcopy(self.good)
        case["candidates"][0]["proposed_outcome"] = "只交付一条片子"
        with self.assertRaises(InvalidData):
            validate_goal_case(case)

    def test_different_outcome_with_unverified_goal_flag_still_needs_human(self):
        case = copy.deepcopy(self.good)
        case["candidates"][0]["proposed_outcome"] = "只交付一条片子"
        case["candidates"][0]["preserves"]["goal"] = None
        self.assertEqual(review_goal_case(case)["candidates"][0]["status"], "human_decision_required")

    def test_ambiguous_goal_needs_clarification(self):
        case = copy.deepcopy(self.good)
        case["request"]["goal_confidence"] = "ambiguous"
        self.assertEqual(review_goal_case(case)["candidates"][0]["status"], "human_decision_required")

    def test_inferred_goal_needs_confirmation(self):
        case = copy.deepcopy(self.good)
        case["request"]["goal_confidence"] = "inferred"
        self.assertEqual(review_goal_case(case)["candidates"][0]["status"], "human_decision_required")

    def test_zero_candidates_is_valid_and_defaults_to_baseline(self):
        result = review_goal_case(example("direct-task.json"))
        self.assertEqual(result["recommendation"], "use_baseline")
        self.assertEqual(result["candidates"], [])

    def test_duplicate_candidate_ids_rejected(self):
        case = copy.deepcopy(self.good)
        case["candidates"].append(copy.deepcopy(case["candidates"][0]))
        with self.assertRaises(InvalidData):
            validate_goal_case(case)

    def test_granularity_must_change_work_unit(self):
        case = copy.deepcopy(self.good)
        case["candidates"][0]["work_unit"] = "单个镜头"
        with self.assertRaises(InvalidData):
            validate_goal_case(case)

    def test_invalid_condition_type_rejected(self):
        case = copy.deepcopy(self.good)
        case["observed_conditions"]["shot_exceptions_mapped"] = 1
        with self.assertRaises(InvalidData):
            validate_goal_case(case)

    def test_no_duplicate_work_item_when_method_unchanged(self):
        case = copy.deepcopy(self.good)
        case["candidates"][0]["change_type"] = "method"
        case["candidates"][0]["method"] = case["baseline"]["method"]
        with self.assertRaises(InvalidData):
            validate_goal_case(case)

    def test_cli_reframe_produces_structured_json(self):
        run = subprocess.run(
            [sys.executable, "-m", "thinking_leap", "reframe", "examples/reframing/shot-style-granularity.json"],
            cwd=ROOT, capture_output=True, text=True, check=True
        )
        self.assertEqual(json.loads(run.stdout)["case_id"], "GR-BL-001")


if __name__ == "__main__":
    unittest.main()
