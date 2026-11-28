import copy
import json
import unittest
from pathlib import Path

from thinking_leap.core import InvalidData
from thinking_leap.research import review_research


def source(sid="S1", status="supports", kind="local"):
    return {"id": sid, "path": "examples/research/source-notes.md", "locator": "模拟记录 1",
            "checked_at": "2026-11-28", "kind": kind, "claim": "模拟前提成立", "status": status}


def task(tid="T1", **changes):
    result = {"id": tid, "question": "共享控制是否适用？", "scope": "单个试验镜头",
              "decision": "是否进入小规模试验", "status": "open", "steps_used": 0,
              "source_ids": [], "critical": True}
    result.update(changes)
    return result


def plan(*tasks, sources=None, **changes):
    result = {"id": "P1", "decision": "是否采用共享控制", "tasks": list(tasks),
              "sources": [] if sources is None else sources}
    result.update(changes)
    return result


class ResearchTests(unittest.TestCase):
    def test_default_budget_is_bounded_and_no_research_is_run(self):
        result = review_research(plan(task()))
        self.assertEqual(result["allocated_steps"], 3)
        self.assertEqual(result["remaining_steps"], 8)
        self.assertEqual(result["unallocated_steps"], 5)
        self.assertFalse(result["verified"])
        self.assertIn("no tools or agents were run", result["notice"])

    def test_duplicate_cost_and_evidence_are_preserved(self):
        result = review_research(plan(task(steps_used=1), task("T2", steps_used=1, source_ids=["S1"]), sources=[source()]))
        self.assertEqual(result["reported_steps_used"], 2)
        self.assertEqual(result["allocated_steps"], 1)
        self.assertEqual(result["tasks"][0]["source_ids"], ["S1"])
        self.assertEqual(result["duplicates"][0]["task_id"], "T2")
        self.assertEqual(result["duplicates"][0]["reported_steps_used"], 1)

    def test_different_scope_or_decision_is_not_deduplicated(self):
        result = review_research(plan(task(), task("T2", scope="另一个场景"), task("T3", decision="是否直接交付")))
        self.assertEqual(len(result["tasks"]), 3)
        self.assertEqual(result["duplicates"], [])
        self.assertEqual(result["allocated_steps"], 8)
        self.assertEqual(result["suggested_parallel_limit"], 2)

    def test_source_conflict_survives_deduplication(self):
        result = review_research(plan(
            task(status="answered", answer="可以使用", source_ids=["S1"]),
            task("T2", status="answered", answer="可以使用", source_ids=["S2"]),
            sources=[source(), source("S2", "opposes")]))
        self.assertEqual(len(result["conflicts"]), 1)
        self.assertNotEqual(result["status"], "evidence_recorded")
        self.assertEqual(result["conflicts"][0]["opposing_source_ids"], ["S2"])

    def test_answer_requires_support_but_never_claims_independent_verification(self):
        case = plan(task(status="answered", answer="可以使用", source_ids=["S1"]), sources=[source()])
        result = review_research(case)
        self.assertEqual(result["status"], "evidence_recorded")
        self.assertEqual(result["allocated_steps"], 0)
        self.assertFalse(result["verified"])
        case["sources"][0]["kind"] = "secondary"
        self.assertEqual(review_research(case)["status"], "research_planned")
        case["sources"][0]["kind"] = "primary"
        case["sources"][0]["status"] = "uncertain"
        self.assertEqual(review_research(case)["status"], "research_planned")

    def test_unknown_source_and_missing_answer_are_rejected(self):
        with self.assertRaises(InvalidData):
            review_research(plan(task(source_ids=["missing"])))
        with self.assertRaises(InvalidData):
            review_research(plan(task(status="answered")))

    def test_exhaustion_keeps_unresolved_questions(self):
        result = review_research(plan(task(steps_used=8)))
        self.assertEqual(result["allocated_steps"], 0)
        self.assertEqual(result["stop_reason"], "total_budget_exhausted")
        self.assertEqual(result["unresolved"][0]["question"], "共享控制是否适用？")
        self.assertFalse(result["gap_round_available"])

    def test_overspending_is_recorded_and_stopped(self):
        result = review_research(plan(task(steps_used=9)))
        self.assertTrue(result["budget_exceeded"])
        self.assertEqual(result["reported_steps_used"], 9)
        self.assertEqual(result["remaining_steps"], 0)
        self.assertEqual(result["allocated_steps"], 0)

    def test_task_budget_exhaustion_does_not_reset_in_gap_round(self):
        result = review_research(plan(task(steps_used=3), phase="gap", gap_rounds_used=1))
        self.assertEqual(result["tasks"][0]["stop_reason"], "task_budget_exhausted")
        self.assertEqual(result["allocated_steps"], 0)

    def test_only_one_critical_gap_round(self):
        result = review_research(plan(task(critical=False), task("T2", question="关键缺口？"), phase="gap", gap_rounds_used=1))
        self.assertEqual(result["tasks"][0]["allocated_steps"], 0)
        self.assertEqual(result["tasks"][1]["allocated_steps"], 3)
        self.assertFalse(result["gap_round_available"])
        for phase, rounds in (("initial", 1), ("gap", 0), ("gap", 2), ("complete", 2)):
            with self.subTest(phase=phase, rounds=rounds), self.assertRaises(InvalidData):
                review_research(plan(task(), phase=phase, gap_rounds_used=rounds))

    def test_complete_never_schedules_followup(self):
        for rounds in (0, 1):
            result = review_research(plan(task(), phase="complete", gap_rounds_used=rounds))
            self.assertEqual(result["status"], "stopped")
            self.assertEqual(result["allocated_steps"], 0)
            self.assertFalse(result["gap_round_available"])

    def test_blocker_is_preserved_and_not_automatically_retried(self):
        result = review_research(plan(task(status="blocked", blocker="缺少项目工程")))
        self.assertEqual(result["allocated_steps"], 0)
        self.assertEqual(result["tasks"][0]["blockers"], ["缺少项目工程"])

    def test_invalid_numeric_values_are_rejected(self):
        for value in (True, False, -1, 1.5, float("nan"), float("inf"), "3", None):
            with self.subTest(value=value), self.assertRaises(InvalidData):
                review_research(plan(task(steps_used=value)))
            with self.subTest(budget=value), self.assertRaises(InvalidData):
                review_research(plan(task(), budget={"total_steps": value}))
        for value in (0, 3, True, 1.5):
            with self.subTest(parallel=value), self.assertRaises(InvalidData):
                review_research(plan(task(), budget={"max_parallel": value}))

    def test_source_provenance_is_required(self):
        for key in ("locator", "checked_at", "claim"):
            item = source()
            del item[key]
            with self.subTest(key=key), self.assertRaises(InvalidData):
                review_research(plan(task(), sources=[item]))
        item = source()
        item["checked_at"] = "2026-13-42"
        with self.assertRaises(InvalidData):
            review_research(plan(task(), sources=[item]))

    def test_source_locations_and_duplicate_ids_are_validated(self):
        for url in ("javascript:alert(1)", "https:///missing-host", "https://user:secret@example.com"):
            item = source()
            del item["path"]
            item["url"] = url
            with self.subTest(url=url), self.assertRaises(InvalidData):
                review_research(plan(task(), sources=[item]))
        with self.assertRaises(InvalidData):
            review_research(plan(task(), task()))
        with self.assertRaises(InvalidData):
            review_research(plan(task(), sources=[source(), source()]))

    def test_review_does_not_modify_input_or_share_mutable_sources(self):
        case = plan(task(), sources=[source()])
        before = copy.deepcopy(case)
        result = review_research(case)
        result["sources"][0]["claim"] = "changed"
        self.assertEqual(case, before)

    def test_no_tasks_does_not_force_exploration(self):
        result = review_research(plan())
        self.assertEqual(result["status"], "no_research_needed")
        self.assertEqual(result["allocated_steps"], 0)
        self.assertEqual(result["suggested_parallel_limit"], 0)

    def test_examples_have_explicit_synthetic_notice(self):
        folder = Path(__file__).resolve().parents[1] / "examples" / "research"
        for path in folder.glob("*.json"):
            with self.subTest(path=path.name):
                case = json.loads(path.read_text(encoding="utf-8"))
                self.assertIn("模拟", case["notice"])
                review_research(case)


if __name__ == "__main__":
    unittest.main()
