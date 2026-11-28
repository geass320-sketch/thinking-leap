"""Strict validation and simple structural matching for leap hypotheses.

Only explicit, human/agent-provided structure is used. No semantic embeddings,
model calls, unobserved tool execution, or automatic memory promotion occur.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

MECHANISMS = {"reuse", "abstraction", "transfer", "reframing", "composition"}
STATUS = {"hypothesis", "pilot", "validated", "deprecated"}
RELATIONS = {"depends_on", "composes_with", "conflicts_with", "specializes", "similar_to"}


class InvalidData(ValueError):
    """Input violates the public Thinking Leap format."""


def _obj(value: Any, label: str) -> dict:
    if not isinstance(value, dict):
        raise InvalidData(f"{label} must be an object")
    return value


def _string(obj: dict, key: str, *, label: str = "object") -> str:
    value = obj.get(key)
    if not isinstance(value, str) or not value.strip():
        raise InvalidData(f"{label}.{key} must be nonempty text")
    return value


def _choice(obj: dict, key: str, choices, *, label: str = "object") -> str:
    """Validate the type before set membership, including malformed JSON values."""
    value = _string(obj, key, label=label)
    if value not in choices:
        raise InvalidData(f"{label}.{key} is invalid")
    return value


def _strings(obj: dict, key: str, *, label: str = "object", empty_ok: bool = True) -> list[str]:
    value = obj.get(key)
    if not isinstance(value, list) or not all(isinstance(s, str) and s.strip() for s in value):
        raise InvalidData(f"{label}.{key} must be a list of nonempty strings")
    if not empty_ok and not value:
        raise InvalidData(f"{label}.{key} must not be empty")
    if len(value) != len(set(value)):
        raise InvalidData(f"{label}.{key} must not contain duplicates")
    return value


def validate_card(card: dict[str, Any]) -> None:
    _obj(card, "card")
    _string(card, "id", label="card")
    _string(card, "title", label="card")
    _choice(card, "status", STATUS, label="card")
    _choice(card, "mechanism", MECHANISMS, label="card")
    _string(card, "invariant", label="card")
    _strings(card, "pattern_tags", label="card", empty_ok=False)
    _string(card, "old_unit", label="card")
    _string(card, "new_unit", label="card")
    if card["old_unit"].strip() == card["new_unit"].strip() and card["mechanism"] == "reframing":
        raise InvalidData("reframing requires a changed unit of work")
    _string(card, "insight", label="card")
    _strings(card, "documented_domains", label="card")
    _strings(card, "candidate_domains", label="card")
    _strings(card, "preconditions", label="card")
    _string(card, "verification_plan", label="card")
    _string(card, "fallback", label="card")
    if set(card["documented_domains"]) & set(card["candidate_domains"]):
        raise InvalidData("documented_domains and candidate_domains must not overlap")
    if not isinstance(card.get("relations", []), list):
        raise InvalidData("card.relations must be a list")
    for i, rel in enumerate(card.get("relations", [])):
        _obj(rel, f"relations[{i}]")
        _choice(rel, "type", RELATIONS, label=f"relations[{i}]")
        _string(rel, "target", label=f"relations[{i}]")
        _string(rel, "reason", label=f"relations[{i}]")
        if rel["target"] == card["id"]:
            raise InvalidData("self-relations are not allowed")
    _strings(card, "evidence_refs", label="card")
    if card["status"] == "validated":
        approval = _obj(card.get("approval"), "card.approval")
        _string(approval, "reviewer", label="approval")
        _string(approval, "date", label="approval")
        if not card["evidence_refs"]:
            raise InvalidData("validated card requires evidence_refs")


def validate_task(task: dict[str, Any]) -> None:
    _obj(task, "task")
    _string(task, "id", label="task")
    _string(task, "domain", label="task")
    _string(task, "goal", label="task")
    _string(task, "baseline", label="task")
    _strings(task, "pattern_tags", label="task", empty_ok=False)
    _strings(task, "constraints", label="task")
    _strings(task, "acceptance", label="task", empty_ok=False)
    checks = _obj(task.get("observed_conditions"), "task.observed_conditions")
    if any(not isinstance(k, str) or not k or (v is not True and v is not False and v is not None) for k, v in checks.items()):
        raise InvalidData("task.observed_conditions values must be true / false / null")
    _choice(task, "risk", ("low", "medium", "high"), label="task")


def load_cards(folder: Path) -> list[dict[str, Any]]:
    result = []
    if not folder.is_dir():
        raise InvalidData(f"card folder does not exist: {folder}")
    for path in sorted(folder.glob("*.json")):
        card = json.loads(path.read_text(encoding="utf-8"))
        validate_card(card)
        result.append(card)
    ids = [x["id"] for x in result]
    if len(ids) != len(set(ids)):
        raise InvalidData("duplicate card ids in folder")
    return result


def match_task(task: dict[str, Any], cards: list[dict[str, Any]], *, minimum_overlap: float = 0.5) -> dict[str, Any]:
    """Match shared structural tags; never authorize task execution or skill promotion."""
    validate_task(task)
    if isinstance(minimum_overlap, bool) or not isinstance(minimum_overlap, (int, float)) or not 0 <= minimum_overlap <= 1:
        raise InvalidData("minimum_overlap must be between 0 and 1")
    for card in cards:
        validate_card(card)
    by_id = {card["id"]: card for card in cards}
    if len(by_id) != len(cards):
        raise InvalidData("duplicate card ids")

    def dependency_blockers(card_id: str, trail: tuple[str, ...]) -> list[str]:
        """Check the entire required path, even if its cards do not match tags."""
        if card_id in trail:
            return [f"dependency cycle: {' -> '.join((*trail, card_id))}"]
        dependency = by_id.get(card_id)
        if dependency is None:
            return [f"missing dependency card: {card_id}"]
        if dependency["status"] == "deprecated":
            return [f"dependency card deprecated: {card_id}"]
        blockers = []
        domain = task["domain"]
        if domain not in dependency["documented_domains"]:
            if domain in dependency["candidate_domains"]:
                blockers.append(f"dependency cross-domain mapping requires local validation: {card_id}")
            else:
                blockers.append(f"dependency domain mapping not documented: {card_id}")
        for condition in dependency["preconditions"]:
            observed = task["observed_conditions"].get(condition)
            if observed is False:
                blockers.append(f"dependency precondition false: {card_id}/{condition}")
            elif observed is None:
                blockers.append(f"dependency precondition unverified: {card_id}/{condition}")
        for relation in dependency.get("relations", []):
            if relation["type"] == "depends_on":
                blockers.extend(dependency_blockers(relation["target"], (*trail, card_id)))
        return list(dict.fromkeys(blockers))

    results = []
    for card in cards:
        if card["status"] == "deprecated":
            continue
        overlap = sorted(set(task["pattern_tags"]) & set(card["pattern_tags"]))
        score = len(overlap) / len(card["pattern_tags"])
        if score < minimum_overlap:
            continue
        domain = task["domain"]
        domain_relation = (
            "documented" if domain in card["documented_domains"]
            else "transfer_hypothesis" if domain in card["candidate_domains"]
            else "unknown"
        )
        blockers = []
        if domain_relation == "unknown":
            blockers.append("domain mapping not documented")
        if domain_relation == "transfer_hypothesis":
            blockers.append("cross-domain mapping requires local validation")
        if task["risk"] != "low":
            blockers.append("medium/high-risk task requires human authorization")
        for condition in card["preconditions"]:
            observed = task["observed_conditions"].get(condition)
            if observed is False:
                blockers.append(f"precondition false: {condition}")
            elif observed is None:
                blockers.append(f"precondition unverified: {condition}")
        for relation in card.get("relations", []):
            if relation["type"] == "depends_on":
                blockers.extend(dependency_blockers(relation["target"], (card["id"],)))
        blockers = list(dict.fromkeys(blockers))
        results.append({
            "card_id": card["id"],
            "title": card["title"],
            "mechanism": card["mechanism"],
            "card_status": card["status"],
            "structural_overlap": round(score, 3),
            "shared_tags": overlap,
            "domain_relation": domain_relation,
            "precheck_passed": not blockers,
            "blockers": blockers,
            "next_step": "manual_pilot_with_verification" if not blockers else "verify_conditions_or_use_baseline",
        })
    matched_ids = {r["card_id"] for r in results}
    for row in results:
        card = next(c for c in cards if c["id"] == row["card_id"])
        for rel in card.get("relations", []):
            if rel["type"] == "conflicts_with" and rel["target"] in matched_ids:
                row["blockers"].append(f"conflicts with matched card: {rel['target']}")
                row["precheck_passed"] = False
                row["next_step"] = "verify_conditions_or_use_baseline"
    results.sort(key=lambda x: (-x["structural_overlap"], not x["precheck_passed"], x["card_id"]))
    return {
        "task_id": task["id"],
        "recommendation": "consider_manual_pilot" if any(x["precheck_passed"] for x in results) else "baseline_or_precheck",
        "matches": results,
        "notice": "Tag matches suggest hypotheses only. No model ran and no task, evidence, or domain mapping was verified.",
    }
