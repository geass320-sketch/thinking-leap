"""Review a reversible context reduction without claiming semantic equivalence.

Only blocks explicitly marked ``optional`` may be dropped automatically. Source
headers count toward measured text. The archive stays outside the model prompt.
The default path never asks tiktoken to load/download an encoding.
"""
from __future__ import annotations

import hashlib
import importlib
from typing import Any, Callable

from .core import InvalidData, _obj, _string, _strings

KINDS = frozenset({"protected", "evidence", "conflict", "optional"})


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _span(block: dict[str, str]) -> str:
    return f"[{block['source_ref']} | {block['locator']}]\n{block['text']}"


def _locks(value: Any, label: str) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(x, str) and x.strip() for x in value):
        raise InvalidData(f"{label} must be a list of nonempty strings")
    return list(dict.fromkeys(value))


def _validate(case: dict[str, Any], required_locks: list[str] | None) -> list[str]:
    _obj(case, "context")
    allowed = {"id", "blocks", "drop_optional_ids", "candidate", "locked_spans", "encoding"}
    if set(case) - allowed:
        raise InvalidData("context contains unknown fields")
    _string(case, "id", label="context")
    blocks = case.get("blocks")
    if not isinstance(blocks, list) or not blocks:
        raise InvalidData("context.blocks must be a nonempty list")
    ids: set[str] = set()
    for index, block in enumerate(blocks):
        label = f"context.blocks[{index}]"
        _obj(block, label)
        if set(block) != {"id", "kind", "text", "source_ref", "locator"}:
            raise InvalidData(f"{label} requires exactly id/kind/text/source_ref/locator")
        for key in ("id", "kind", "text", "source_ref", "locator"):
            _string(block, key, label=label)
        if block["kind"] not in KINDS:
            raise InvalidData(f"{label}.kind is invalid")
        if block["id"] in ids:
            raise InvalidData("context block ids must be unique")
        ids.add(block["id"])
        # Keep the citation header single-line and unambiguous.
        if any(c in block["source_ref"] + block["locator"] for c in "\r\n[]|"):
            raise InvalidData(f"{label} source_ref/locator contain header delimiters")
    if "candidate" in case:
        _string(case, "candidate", label="context")
        if "drop_optional_ids" in case:
            raise InvalidData("supply candidate or drop_optional_ids, not both")
    if "drop_optional_ids" in case:
        dropped = _strings(case, "drop_optional_ids", label="context")
        by_id = {block["id"]: block for block in blocks}
        for block_id in dropped:
            if block_id not in by_id or by_id[block_id]["kind"] != "optional":
                raise InvalidData("drop_optional_ids may reference only known optional blocks")
    if "encoding" in case:
        _string(case, "encoding", label="context")
    locks = _locks(case.get("locked_spans", []), "context.locked_spans")
    locks.extend(_locks(required_locks if required_locks is not None else [], "required_locks"))
    return list(dict.fromkeys(locks))


def _token_counter(encoding: str | None, allow_download: bool):
    """Use a preloaded tiktoken Encoding unless public-data loading is allowed."""
    if encoding is None:
        return None, "encoding_not_specified"
    try:
        tiktoken = importlib.import_module("tiktoken")
    except ImportError:
        return None, "tiktoken_not_installed"
    try:
        if allow_download:
            encoder = tiktoken.get_encoding(encoding)
        else:
            registry = importlib.import_module("tiktoken.registry")
            encoder = registry.ENCODINGS.get(encoding)
            if encoder is None:
                return None, "encoding_not_preloaded_download_disabled"
        return lambda text: len(encoder.encode(text, disallowed_special=())), None
    except Exception as exc:
        # Unknown encoding, missing data, incompatible optional dependency or
        # network failure cannot become a fabricated token count.
        return None, f"tokenizer_unavailable:{type(exc).__name__}"


def _measure(original: str, candidate: str, *, encoding: str | None,
             counter: Callable[[str], int] | None, counter_label: str,
             allow_download: bool) -> dict[str, Any]:
    metric: dict[str, Any] = {
        "status": "unmeasured", "encoding": encoding,
        "original_characters": len(original), "candidate_characters": len(candidate),
        "original_tokens": None, "candidate_tokens": None,
        "saving_fraction": None, "token_saving_claim": False,
        "scope": "rendered text including source headers; excludes archive and request framing",
    }
    supplied = counter is not None
    if supplied:
        metric["counter_label"] = counter_label
    else:
        counter, reason = _token_counter(encoding, allow_download)
        if counter is None:
            metric["reason"] = reason
            return metric
    try:
        counts = [counter(original), counter(candidate)]
    except Exception as exc:
        metric["reason"] = f"counter_failed:{type(exc).__name__}"
        return metric
    if any(isinstance(x, bool) or not isinstance(x, int) or x < 0 for x in counts):
        raise InvalidData("counter must return nonnegative integers, not bool/float/NaN")
    before, after = counts
    if before == 0:
        metric["reason"] = "zero_original_count"
        return metric
    if supplied:
        metric.update(status="supplied_counter", original_units=before, candidate_units=after,
                      unit_saving_fraction=(before - after) / before,
                      reason="caller-supplied counter is not authenticated token measurement")
    else:
        metric.update(status="measured", original_tokens=before, candidate_tokens=after,
                      saving_fraction=(before - after) / before,
                      token_saving_claim=after < before)
    return metric


def review_context(case: dict[str, Any], *, required_locks: list[str] | None = None,
                   counter: Callable[[str], int] | None = None,
                   counter_label: str = "supplied_counter",
                   allow_tokenizer_download: bool = False) -> dict[str, Any]:
    """Check declared locks and token counts; retain the full source for recovery.

    ``counter`` is an evaluation hook. Its counts are labelled units, never
    trusted as tokens, and cannot select a compressed production prompt.
    Only real token measurement can select a smaller candidate. Even then,
    ``candidate_for_review`` does not certify semantic equivalence.
    """
    locks = _validate(case, required_locks)
    if type(allow_tokenizer_download) is not bool:
        raise InvalidData("allow_tokenizer_download must be bool")
    if counter is not None and not callable(counter):
        raise InvalidData("counter must be callable")
    if not isinstance(counter_label, str) or not counter_label.strip():
        raise InvalidData("counter_label must be nonempty text")
    blocks = case["blocks"]
    spans = [_span(block) for block in blocks]
    original = "\n\n".join(spans)
    discarded: list[str] = []
    kept: list[str] = []
    if "candidate" in case:
        candidate = case["candidate"]
        selection_method = "supplied_candidate"
    else:
        seen: set[str] = set()
        requested = set(case.get("drop_optional_ids", []))
        for block, span in zip(blocks, spans):
            if block["kind"] == "optional" and (block["id"] in requested or span in seen):
                discarded.append(block["id"])
                continue
            kept.append(span)
            seen.add(span)
        candidate = "\n\n".join(kept)
        selection_method = "explicit_optional_selection_and_exact_deduplication"
    missing_original = [lock for lock in locks if lock not in original]
    missing_candidate = [lock for lock in locks if lock not in candidate]
    missing_blocks = [block["id"] for block, span in zip(blocks, spans)
                      if block["kind"] != "optional" and span not in candidate]
    metric = _measure(original, candidate, encoding=case.get("encoding"), counter=counter,
                      counter_label=counter_label, allow_download=allow_tokenizer_download)
    if missing_original:
        status = "source_incomplete"
    elif missing_candidate or missing_blocks:
        status = "protected_content_missing"
    elif metric["status"] == "measured":
        status = ("candidate_for_review" if metric["candidate_tokens"] < metric["original_tokens"]
                  else "no_gain")
    elif metric["status"] == "supplied_counter":
        status = ("no_gain" if metric["candidate_units"] >= metric["original_units"]
                  else "unmeasured")
    else:
        status = "unmeasured"
    use_candidate = status == "candidate_for_review"
    # A shorter rejected candidate must not be reported as realized savings.
    metric["token_saving_claim"] = use_candidate
    metric["selected_tokens"] = (
        metric["candidate_tokens"] if use_candidate else metric["original_tokens"]
    )
    metric["selected_saving_fraction"] = (
        metric["saving_fraction"] if use_candidate else (0.0 if metric["status"] == "measured" else None)
    )
    index = []
    offset = 0
    for block, span in zip(blocks, spans):
        index.append({"block_id": block["id"], "kind": block["kind"],
                      "source_ref": block["source_ref"], "locator": block["locator"],
                      "start": offset, "end": offset + len(span),
                      "sha256": _digest(span), "present_in_candidate": span in candidate})
        offset += len(span) + 2
    return {
        "case_id": case["id"], "status": status,
        "selection": "candidate" if use_candidate else "original",
        "selected_text": candidate if use_candidate else original,
        "candidate_text": candidate, "selection_method": selection_method,
        "dropped_optional_ids": discarded,
        "missing_in_original": missing_original, "missing_in_candidate": missing_candidate,
        "missing_protected_blocks": missing_blocks,
        "declared_checks_passed": not (missing_original or missing_candidate or missing_blocks),
        "semantic_equivalence_verified": False,
        "measurement": metric,
        "source_archive": {"text": original, "sha256": _digest(original)},
        "source_index": index,
        "notice": (
            "Block labels, locks and source locators are supplied claims. Checks preserve declared "
            "text, not all meaning or source authenticity. Keep archive/index outside the prompt; "
            "send selected_text only. Unmeasured or unsafe reductions retain the source. "
            "A source_incomplete result requires restoring missing goal constraints before use."
        ),
    }


def restore_context(result: dict[str, Any], block_id: str | None = None) -> str:
    """Recover exact archived text; hashes detect corruption, not authenticity."""
    _obj(result, "result")
    archive = _obj(result.get("source_archive"), "source_archive")
    text = archive.get("text")
    if not isinstance(text, str) or archive.get("sha256") != _digest(text):
        raise InvalidData("source archive is missing or corrupted")
    if block_id is None:
        return text
    if not isinstance(block_id, str) or not block_id.strip():
        raise InvalidData("block_id must be nonempty text")
    entries = result.get("source_index")
    if not isinstance(entries, list):
        raise InvalidData("source_index must be a list")
    matches = [entry for entry in entries if isinstance(entry, dict) and entry.get("block_id") == block_id]
    if len(matches) != 1:
        raise InvalidData("source block id is unknown or ambiguous")
    row = matches[0]
    start, end = row.get("start"), row.get("end")
    if type(start) is not int or type(end) is not int or not 0 <= start < end <= len(text):
        raise InvalidData("source block offsets are invalid")
    span = text[start:end]
    if row.get("sha256") != _digest(span):
        raise InvalidData("source block is corrupted")
    return span
