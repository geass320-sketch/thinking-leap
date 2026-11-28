import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from thinking_leap.core import InvalidData
from thinking_leap.workflow import review_workflow

ROOT = Path(__file__).resolve().parents[1]


def read(relative):
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.case = {"schema_version": 1, "id": "WF-TEST",
                     "goal_case": read("examples/reframing/shot-style-granularity.json")}

    def test_examples_cover_baseline_and_bounded_research(self):
        simple = review_workflow(read("examples/workflows/simple-task.json"))
        full = review_workflow(read("examples/workflows/director-review.json"))
        self.assertEqual(simple["recommendation"], "use_baseline")
        self.assertIsNone(simple["research_review"])
        self.assertFalse(simple["zoom_out"]["triggered"])
        self.assertEqual(full["recommendation"], "bounded_research")
        self.assertFalse(full["context_review"]["missing_in_original"])
        self.assertFalse(full["execution_authorized"])

    def test_review_does_not_mutate_input_or_authorize(self):
        original = copy.deepcopy(self.case)
        result = review_workflow(self.case)
        self.assertEqual(self.case, original)
        self.assertEqual(result["recommendation"], "pilot_with_verification")
        self.assertFalse(result["execution_authorized"])

    def test_ambiguous_goal_without_candidates_still_needs_clarification(self):
        self.case["goal_case"]["candidates"] = []
        self.case["goal_case"]["request"]["goal_confidence"] = "ambiguous"
        self.assertEqual(review_workflow(self.case)["recommendation"], "clarify_goal")

    def test_known_conflict_overrides_research_plan(self):
        self.case["signals"] = {"goal_conflict": True}
        self.case["research"] = read("examples/research/bounded-research.json")
        result = review_workflow(self.case)
        self.assertEqual(result["recommendation"], "resolve_goal_conflict")
        self.assertFalse(result["research_execution_allowed_by_route"])

    def test_second_failure_triggers_one_reframe_and_no_loop(self):
        self.case["goal_case"]["candidates"] = []
        self.case["signals"] = {"repeated_failures": 2}
        self.assertEqual(review_workflow(self.case)["recommendation"], "reframe_once")
        self.case["signals"]["reframe_rounds_used"] = 1
        result = review_workflow(self.case)
        self.assertEqual(result["recommendation"], "stop_exploration_use_baseline_or_report_blocker")
        self.assertEqual(result["zoom_out"]["remaining_reframes"], 0)

    def test_unreferenced_supported_assumption_remains_unknown(self):
        self.case["assumptions"] = [{"id": "a", "statement": "控制层可复用", "category": "assumption",
                                     "status": "supported", "critical": True, "evidence_refs": []}]
        result = review_workflow(self.case)
        self.assertEqual(result["critical_unknowns"], ["a"])
        self.assertEqual(result["recommendation"], "verify_before_pilot")

    def test_refuted_critical_assumption_requires_reframe(self):
        self.case["assumptions"] = [{"id": "a", "statement": "控制层可复用", "category": "boundary",
                                     "status": "refuted", "critical": True, "evidence_refs": ["test.log"]}]
        self.assertEqual(review_workflow(self.case)["recommendation"], "reframe_once")

    def test_goal_locks_cannot_be_omitted_from_context(self):
        self.case["context"] = read("examples/context/director-brief.json")
        result = review_workflow(self.case)
        self.assertEqual(result["recommendation"], "restore_required_context")
        self.assertTrue(result["context_review"]["missing_in_original"])

    def test_budget_exhaustion_stops_research(self):
        self.case["research"] = read("examples/research/bounded-research.json")
        self.case["research"]["budget"] = {"total_steps": 1}
        self.assertEqual(review_workflow(self.case)["recommendation"], "stop_research_report_gap")

    def test_mandatory_method_check_precedes_new_research(self):
        self.case["goal_case"]["request"]["method_status"] = "mandatory"
        self.case["research"] = read("examples/research/bounded-research.json")
        self.assertEqual(review_workflow(self.case)["recommendation"], "check_existing_authorization")

    def test_rejected_candidate_falls_back_without_more_research(self):
        self.case["goal_case"]["candidates"][0]["preserves"]["constraints"] = False
        self.case["research"] = read("examples/research/bounded-research.json")
        self.assertEqual(review_workflow(self.case)["recommendation"], "use_baseline")

    def test_empty_candidates_cannot_bypass_mandatory_method_via_baseline(self):
        self.case["goal_case"] = read("examples/reframing/mandatory-method.json")
        self.case["goal_case"]["baseline"]["method"] = "通过程序批量生成水彩画"
        self.case["goal_case"]["candidates"] = []
        result = review_workflow(self.case)
        self.assertEqual(result["recommendation"], "check_existing_authorization")
        self.assertEqual(result["goal_review"]["recommendation"], "check_existing_authorization")

    def test_rejected_candidates_cannot_fall_back_to_conflicting_baseline(self):
        self.case["goal_case"] = read("examples/reframing/mandatory-method.json")
        self.case["goal_case"]["baseline"]["method"] = "通过另一程序批量生成水彩画"
        self.assertEqual(review_workflow(self.case)["recommendation"], "check_existing_authorization")

    def test_max_two_candidates_in_unified_entry(self):
        template = self.case["goal_case"]["candidates"][0]
        for number in (2, 3):
            self.case["goal_case"]["candidates"].append({**copy.deepcopy(template), "id": str(number)})
        with self.assertRaises(InvalidData):
            review_workflow(self.case)

    def test_bad_signal_types_and_typos_fail_closed(self):
        for signals in ({"repeated_failures": True}, {"cost_overrun": 1},
                        {"reframe_rounds_used": 2}, {"goal_confict": True}):
            with self.subTest(signals=signals), self.assertRaises(InvalidData):
                review_workflow({**self.case, "signals": signals})

    def test_invalid_candidate_container_is_validation_error(self):
        self.case["goal_case"]["candidates"] = None
        with self.assertRaises(InvalidData):
            review_workflow(self.case)

    def test_cli_rejects_duplicate_json_keys_and_nan(self):
        for text in ('{"id":"a","id":"b"}', '{"id":NaN}'):
            with self.subTest(text=text), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "bad.json"
                path.write_text(text, encoding="utf-8")
                run = subprocess.run([sys.executable, "-m", "thinking_leap", "think", str(path)],
                                     cwd=ROOT, capture_output=True, encoding="utf-8")
                self.assertEqual(run.returncode, 2)
                self.assertIn("ERROR:", run.stderr)
                self.assertNotIn("Traceback", run.stderr)

    def test_cli_think_has_machine_readable_output(self):
        run = subprocess.run([sys.executable, "-m", "thinking_leap", "think",
                              "examples/workflows/director-review.json"], cwd=ROOT,
                             capture_output=True, encoding="utf-8", check=True)
        self.assertEqual(json.loads(run.stdout)["recommendation"], "bounded_research")


if __name__ == "__main__":
    unittest.main()
