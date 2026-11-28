"""Constraint, provenance and accounting tests; synthetic counters are labelled."""
import copy
import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from thinking_leap.context import _token_counter, restore_context, review_context
from thinking_leap.core import InvalidData

ROOT = Path(__file__).resolve().parents[1]


def source_case():
    return {
        "id": "CTX-TEST", "encoding": "o200k_base",
        "locked_spans": ["不得改台词", "最多 20 个 CUT", "16:9", "对白：回家。"],
        "blocks": [
            {"id": "goal", "kind": "protected", "text": "交付成片；不得改台词；最多 20 个 CUT；16:9；对白：回家。",
             "source_ref": "brief-v1", "locator": "第 1 段"},
            {"id": "evidence", "kind": "evidence", "text": "来源 A 报告耗时 10 分钟，尚未复测。",
             "source_ref": "source-a", "locator": "记录 1"},
            {"id": "conflict", "kind": "conflict", "text": "来源 B 报告耗时 30 分钟，与 A 不一致。",
             "source_ref": "source-b", "locator": "记录 2"},
            {"id": "background", "kind": "optional", "text": "背景说明已在素材表中记录。",
             "source_ref": "notes", "locator": "第 3 段"},
            {"id": "repeat", "kind": "optional", "text": "背景说明已在素材表中记录。",
             "source_ref": "notes", "locator": "第 3 段"},
        ],
    }


class ContextTests(unittest.TestCase):
    def test_unmeasured_keeps_original_and_restores_exact_blocks(self):
        result = review_context(source_case())
        self.assertEqual(result["selection"], "original")
        self.assertEqual(result["selected_text"], restore_context(result))
        self.assertEqual(result["dropped_optional_ids"], ["repeat"])
        self.assertEqual(restore_context(result, "repeat"), "[notes | 第 3 段]\n背景说明已在素材表中记录。")
        self.assertIsNone(result["measurement"]["original_tokens"])

    def test_declared_negation_numbers_dialogue_and_conflict_are_retained(self):
        result = review_context(source_case(), counter=len)
        text = result["candidate_text"]
        for text_span in ("不得改台词", "最多 20 个 CUT", "16:9", "对白：回家。", "10 分钟", "30 分钟", "尚未复测", "source-a", "source-b"):
            self.assertIn(text_span, text)
        self.assertTrue(result["declared_checks_passed"])
        self.assertFalse(result["semantic_equivalence_verified"])

    def test_source_missing_external_goal_lock_is_not_accepted(self):
        result = review_context(source_case(), required_locks=["禁止新增角色"])
        self.assertEqual(result["status"], "source_incomplete")
        self.assertEqual(result["missing_in_original"], ["禁止新增角色"])
        self.assertFalse(result["declared_checks_passed"])
        self.assertEqual(result["selection"], "original")

    def test_candidate_losing_negation_restores_original(self):
        case = source_case()
        original = restore_context(review_context(case))
        case["candidate"] = original.replace("不得改台词", "可改台词")
        result = review_context(case)
        self.assertEqual(result["status"], "protected_content_missing")
        self.assertIn("不得改台词", result["missing_in_candidate"])
        self.assertEqual(result["selected_text"], original)

    def test_candidate_cannot_detach_claim_from_source(self):
        case = source_case()
        original = restore_context(review_context(case))
        case["candidate"] = original.replace("[source-b | 记录 2]", "[source-a | 记录 1]")
        result = review_context(case)
        self.assertEqual(result["missing_protected_blocks"], ["conflict"])
        self.assertEqual(result["selection"], "original")

    def test_rejected_short_candidate_cannot_claim_realized_savings(self):
        case = source_case()
        case["candidate"] = "16:9"
        with patch("thinking_leap.context._token_counter", return_value=(len, None)):
            result = review_context(case)
        self.assertEqual(result["status"], "protected_content_missing")
        self.assertGreater(result["measurement"]["saving_fraction"], 0)
        self.assertEqual(result["measurement"]["selected_saving_fraction"], 0)
        self.assertFalse(result["measurement"]["token_saving_claim"])

    def test_explicit_optional_drop_can_not_delete_locked_text(self):
        case = source_case()
        case["locked_spans"].append("背景说明已在素材表中记录。")
        case["drop_optional_ids"] = ["background", "repeat"]
        result = review_context(case)
        self.assertEqual(result["status"], "protected_content_missing")
        self.assertIn("背景说明已在素材表中记录。", result["selected_text"])

    def test_drop_protected_or_unknown_block_is_invalid(self):
        for block_id in ("goal", "evidence", "conflict", "missing"):
            with self.subTest(block_id=block_id):
                case = source_case()
                case["drop_optional_ids"] = [block_id]
                with self.assertRaises(InvalidData):
                    review_context(case)

    def test_same_text_with_different_source_is_not_deduplicated(self):
        case = source_case()
        case["blocks"][-1]["source_ref"] = "different-source"
        result = review_context(case)
        self.assertEqual(result["dropped_optional_ids"], [])

    def test_measured_smaller_candidate_remains_for_review(self):
        # Mock only the tokenizer boundary to test selection, not real savings.
        with patch("thinking_leap.context._token_counter", return_value=(len, None)):
            result = review_context(source_case())
        self.assertEqual(result["status"], "candidate_for_review")
        self.assertEqual(result["selection"], "candidate")
        self.assertFalse(result["semantic_equivalence_verified"])

    def test_measured_no_gain_or_growth_restores_original(self):
        for extra in ("", "\n新增冗余内容"):
            with self.subTest(extra=extra):
                case = source_case()
                original = restore_context(review_context(case))
                case["candidate"] = original + extra
                with patch("thinking_leap.context._token_counter", return_value=(len, None)):
                    result = review_context(case)
                self.assertEqual(result["status"], "no_gain")
                self.assertEqual(result["selected_text"], original)

    def test_supplied_counter_never_claims_tokens_or_selects_candidate(self):
        result = review_context(source_case(), counter=len, counter_label="synthetic-character-count")
        metric = result["measurement"]
        self.assertEqual(metric["status"], "supplied_counter")
        self.assertIsNone(metric["original_tokens"])
        self.assertIsNone(metric["saving_fraction"])
        self.assertFalse(metric["token_saving_claim"])
        self.assertEqual(result["selection"], "original")

    def test_default_never_loads_or_downloads_encoding(self):
        fake = SimpleNamespace(get_encoding=Mock())
        registry = SimpleNamespace(ENCODINGS={})
        def importer(name):
            return fake if name == "tiktoken" else registry
        with patch("thinking_leap.context.importlib.import_module", side_effect=importer):
            result = review_context(source_case())
        fake.get_encoding.assert_not_called()
        self.assertEqual(result["measurement"]["reason"], "encoding_not_preloaded_download_disabled")

    def test_unknown_encoding_with_explicit_loading_is_unmeasured(self):
        fake = SimpleNamespace(get_encoding=Mock(side_effect=ValueError("Unknown encoding")))
        with patch("thinking_leap.context.importlib.import_module", return_value=fake):
            counter, reason = _token_counter("unknown-encoding", True)
        self.assertIsNone(counter)
        self.assertEqual(reason, "tokenizer_unavailable:ValueError")

    def test_preloaded_encoder_counts_source_headers(self):
        encode = Mock(side_effect=lambda text, **kwargs: list(text.encode("utf-8")))
        fake = SimpleNamespace(get_encoding=Mock())
        registry = SimpleNamespace(ENCODINGS={"o200k_base": SimpleNamespace(encode=encode)})
        with patch("thinking_leap.context.importlib.import_module", side_effect=lambda name: fake if name == "tiktoken" else registry):
            result = review_context(source_case())
        fake.get_encoding.assert_not_called()
        self.assertEqual(encode.call_args_list[0].args[0], restore_context(result))
        self.assertIn("[brief-v1 | 第 1 段]", encode.call_args_list[0].args[0])

    def test_bad_counter_types_are_rejected(self):
        for value in (True, -1, 1.5, float("nan"), float("inf")):
            with self.subTest(value=value), self.assertRaises(InvalidData):
                review_context(source_case(), counter=lambda text: value)

    def test_counter_failure_and_zero_are_not_fabricated_savings(self):
        for counter in (lambda text: 0, Mock(side_effect=RuntimeError("failure"))):
            result = review_context(source_case(), counter=counter)
            self.assertEqual(result["measurement"]["status"], "unmeasured")
            self.assertFalse(result["measurement"]["token_saving_claim"])
            self.assertEqual(result["selection"], "original")

    def test_non_json_types_and_ambiguous_header_are_rejected(self):
        cases = []
        for key, value in (("blocks", ()), ("candidate", 3), ("encoding", True), ("locked_spans", {"x"}), ("unknown", float("nan"))):
            case = source_case()
            case[key] = value
            cases.append(case)
        case = source_case()
        case["blocks"][0]["source_ref"] = "a\nb"
        cases.append(case)
        for case in cases:
            with self.subTest(case=case), self.assertRaises(InvalidData):
                review_context(case)

    def test_duplicate_ids_and_ambiguous_selection_are_invalid(self):
        case = source_case()
        case["blocks"][-1]["id"] = "goal"
        with self.assertRaises(InvalidData):
            review_context(case)
        case = source_case()
        case.update(candidate="text", drop_optional_ids=[])
        with self.assertRaises(InvalidData):
            review_context(case)

    def test_input_is_unchanged(self):
        case = source_case()
        original = copy.deepcopy(case)
        review_context(case, required_locks=["16:9"], counter=len)
        self.assertEqual(case, original)

    def test_archive_corruption_and_bad_offsets_are_detected(self):
        result = review_context(source_case())
        damaged = copy.deepcopy(result)
        damaged["source_archive"]["text"] += "tampered"
        with self.assertRaises(InvalidData):
            restore_context(damaged)
        damaged = copy.deepcopy(result)
        damaged["source_index"][0]["end"] = True
        with self.assertRaises(InvalidData):
            restore_context(damaged, "goal")
        with self.assertRaises(InvalidData):
            restore_context(result, "missing")

    def test_examples_are_serializable_and_recoverable(self):
        for path in sorted((ROOT / "examples/context").glob("*.json")):
            with self.subTest(path=path):
                case = json.loads(path.read_text(encoding="utf-8"))
                result = review_context(case)
                json.dumps(result, ensure_ascii=False, allow_nan=False)
                self.assertEqual(restore_context(result), result["source_archive"]["text"])


if __name__ == "__main__":
    unittest.main()
