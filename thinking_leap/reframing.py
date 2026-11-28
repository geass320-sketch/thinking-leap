"""Goal Reframing preflight.

The agent/user proposes alternatives; this deterministic module checks their stated
invariants and decision boundaries. It never proposes goals, verifies evidence,
or grants real-world authority to execute a plan.
"""
from __future__ import annotations

from typing import Any

from .core import InvalidData, _choice, _obj, _string, _strings

GOAL_CONFIDENCE = frozenset({"explicit", "inferred", "ambiguous"})
METHOD_STATUS = frozenset({"mandatory", "suggested", "unspecified"})
CHANGE_TYPES = frozenset({"method", "granularity", "goal"})
RISK = frozenset({"low", "medium", "high"})


def _bool_or_unknown(value: Any, label: str) -> None:
    if value is not True and value is not False and value is not None:
        raise InvalidData(f"{label} must be true / false / null")


def validate_goal_case(case: dict[str, Any]) -> None:
    """Validate the supplied case format, not the correctness of its claims."""
    _obj(case, "case")
    _string(case, "id", label="case")

    request = _obj(case.get("request"), "case.request")
    for key in ("verbatim", "outcome"):
        _string(request, key, label="request")
    _choice(request, "goal_confidence", GOAL_CONFIDENCE, label="request")
    _choice(request, "method_status", METHOD_STATUS, label="request")
    _choice(request, "risk", RISK, label="request")
    _strings(request, "hard_constraints", label="request")
    _strings(request, "acceptance", label="request", empty_ok=False)
    if request["method_status"] != "unspecified":
        _string(request, "method", label="request")
    elif request.get("method") is not None and (not isinstance(request["method"], str) or not request["method"].strip()):
        raise InvalidData("request.method must be nonempty text when provided")

    baseline = _obj(case.get("baseline"), "case.baseline")
    for key in ("method", "work_unit"):
        _string(baseline, key, label="baseline")

    observations = _obj(case.get("observed_conditions"), "case.observed_conditions")
    for key, value in observations.items():
        if not isinstance(key, str) or not key.strip():
            raise InvalidData("observed_conditions keys must be nonempty text")
        _bool_or_unknown(value, f"observed_conditions.{key}")

    candidates = case.get("candidates")
    if not isinstance(candidates, list):
        raise InvalidData("case.candidates must be a list")
    ids: set[str] = set()
    for index, candidate in enumerate(candidates):
        prefix = f"candidates[{index}]"
        _obj(candidate, prefix)
        cid = _string(candidate, "id", label=prefix)
        if cid in ids:
            raise InvalidData(f"duplicate candidate id: {cid}")
        ids.add(cid)
        _choice(candidate, "change_type", CHANGE_TYPES, label=prefix)
        for key in ("proposed_outcome", "method", "work_unit", "rationale", "counterexample"):
            _string(candidate, key, label=prefix)
        _strings(candidate, "required_conditions", label=prefix)
        _strings(candidate, "evidence_refs", label=prefix)
        preserves = _obj(candidate.get("preserves"), f"{prefix}.preserves")
        for key in ("goal", "constraints", "acceptance"):
            if key not in preserves:
                raise InvalidData(f"{prefix}.preserves.{key} is required")
            _bool_or_unknown(preserves[key], f"{prefix}.preserves.{key}")
        approval = candidate.get("approval_ref")
        if approval is not None and (not isinstance(approval, str) or not approval.strip()):
            raise InvalidData(f"{prefix}.approval_ref must be nonempty text or null")
        if candidate["change_type"] == "method" and candidate["method"] == baseline["method"]:
            raise InvalidData(f"{prefix}.method must differ from baseline.method")
        if candidate["change_type"] == "granularity" and candidate["work_unit"] == baseline["work_unit"]:
            raise InvalidData(f"{prefix}.granularity must change work_unit")
        if candidate["change_type"] == "goal" and preserves["goal"] is True:
            raise InvalidData(f"{prefix}.goal-change must not claim original goal is unchanged")
        if candidate["change_type"] != "goal" and candidate["proposed_outcome"].strip() != request["outcome"].strip():
            # A textual mismatch is not proof of a changed goal, but is enough
            # to require explicit review before claiming goal preservation.
            if preserves["goal"] is True:
                raise InvalidData(f"{prefix}.proposed_outcome differs from the locked goal; use goal-change or mark goal preservation unverified")


def review_goal_case(case: dict[str, Any]) -> dict[str, Any]:
    """Classify proposed paths without writing files, invoking models, or executing tools."""
    validate_goal_case(case)
    req = case["request"]
    baseline = case["baseline"]
    observed = case["observed_conditions"]
    baseline_method_differs = (req["method_status"] == "mandatory"
                               and baseline["method"].strip() != req["method"].strip())
    rows: list[dict[str, Any]] = []

    for candidate in case["candidates"]:
        blockers: list[str] = []
        needs_evidence: list[str] = []
        needs_decision: list[str] = []
        preserves = candidate["preserves"]
        is_goal_change = candidate["change_type"] == "goal"
        approval_ref = candidate.get("approval_ref")

        if preserves["constraints"] is False:
            blockers.append("hard constraints not preserved; revise the goal contract first")
        if preserves["acceptance"] is False:
            blockers.append("acceptance criteria not preserved; revise the goal contract first")
        if not is_goal_change and preserves["goal"] is False:
            blockers.append("candidate changes the goal despite being labeled a method/granularity change")

        for key in ("constraints", "acceptance"):
            if preserves[key] is None:
                needs_evidence.append(f"preservation of {key} not established")
        if not is_goal_change and preserves["goal"] is None:
            needs_evidence.append("preservation of original goal not established")

        for condition in candidate["required_conditions"]:
            value = observed.get(condition)
            if value is False:
                blockers.append(f"required condition false: {condition}")
            elif value is None:
                needs_evidence.append(f"required condition unverified: {condition}")

        if req["goal_confidence"] == "ambiguous":
            needs_decision.append("original goal is ambiguous; ask user to clarify the outcome")
        elif req["goal_confidence"] == "inferred":
            needs_decision.append("original goal is inferred; confirm before acting on a reframe")

        if is_goal_change or candidate["proposed_outcome"].strip() != req["outcome"].strip():
            needs_decision.append("different outcome proposed or wording differs; user confirmation required")
        if req["method_status"] == "mandatory" and candidate["method"] != req["method"]:
            needs_decision.append("user-mandated method would change; explicit user approval required")
        if req["risk"] in ("medium", "high"):
            needs_decision.append("medium/high-risk task needs authorization before execution")

        if blockers:
            status = "reject_use_baseline"
        elif needs_decision:
            # A string claiming prior approval cannot be independently verified
            # by this offline program. Always surface the decision to the user.
            status = "human_decision_required"
        elif needs_evidence:
            status = "verify_before_pilot"
        else:
            status = "eligible_for_manual_pilot"

        rows.append({
            "candidate_id": candidate["id"],
            "change_type": candidate["change_type"],
            "original_goal": req["outcome"],
            "proposed_outcome": candidate["proposed_outcome"],
            "old_unit": baseline["work_unit"],
            "new_unit": candidate["work_unit"],
            "status": status,
            "blockers": blockers,
            "unverified": needs_evidence,
            "human_decisions": needs_decision,
            "approval_reference_supplied": bool(approval_ref),
            "evidence_references_supplied": len(candidate["evidence_refs"]),
        })

    return {
        "case_id": case["id"],
        "goal_contract": {"original_goal": req["outcome"], "goal_confidence": req["goal_confidence"],
                          "hard_constraints": req["hard_constraints"], "acceptance": req["acceptance"]},
        "default_path": baseline["method"],
        "baseline_review": {
            "status": ("check_existing_authorization" if baseline_method_differs
                       else "no_textual_method_conflict"),
            "reasons": (["baseline wording differs from the mandatory method; verify the contract before fallback"]
                        if baseline_method_differs else []),
            "notice": "Text comparison is conservative and cannot certify semantic compliance with every constraint.",
        },
        "recommendation": ("review_candidates" if rows else
                           "check_existing_authorization" if baseline_method_differs else "use_baseline"),
        "candidates": rows,
        "notice": (
            "Candidates and preservation flags are supplied claims, not independent findings. "
            "An approval_ref is a text reference, not authenticated consent. "
            "No goal was changed, no method executed, and no evidence was independently checked."
        ),
    }
