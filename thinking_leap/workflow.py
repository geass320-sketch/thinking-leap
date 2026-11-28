"""One bounded Thinking Leap review, with no model calls or external actions."""
from __future__ import annotations

from typing import Any

from .core import InvalidData, _obj, _string, _strings
from .reframing import review_goal_case
from .research import review_research
from .context import review_context


def _signals(value: Any) -> dict[str, Any]:
    obj = _obj(value, "signals")
    allowed = {"repeated_failures", "goal_conflict", "cost_overrun", "reframe_rounds_used"}
    if set(obj) - allowed:
        raise InvalidData("signals contains an unknown field")
    result = {"repeated_failures": 0, "goal_conflict": False,
              "cost_overrun": False, "reframe_rounds_used": 0, **obj}
    for key in ("repeated_failures", "reframe_rounds_used"):
        if type(result[key]) is not int or result[key] < 0:
            raise InvalidData(f"signals.{key} must be a nonnegative integer")
    if result["reframe_rounds_used"] > 1:
        raise InvalidData("signals.reframe_rounds_used cannot exceed one per decision")
    for key in ("goal_conflict", "cost_overrun"):
        if type(result[key]) is not bool:
            raise InvalidData(f"signals.{key} must be boolean")
    return result


def _assumptions(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        raise InvalidData("assumptions must be a list")
    result, seen = [], set()
    for index, row in enumerate(value):
        label = f"assumptions[{index}]"
        _obj(row, label)
        aid = _string(row, "id", label=label)
        _string(row, "statement", label=label)
        if aid in seen:
            raise InvalidData(f"duplicate assumption id: {aid}")
        seen.add(aid)
        if row.get("category") not in ("goal", "rule", "assumption", "boundary"):
            raise InvalidData(f"{label}.category is invalid")
        if row.get("status") not in ("supported", "unverified", "refuted"):
            raise InvalidData(f"{label}.status is invalid")
        if type(row.get("critical")) is not bool:
            raise InvalidData(f"{label}.critical must be boolean")
        refs = _strings(row, "evidence_refs", label=label)
        # A declaration alone cannot make an assumption supported or refuted.
        effective = row["status"] if refs else "unverified"
        result.append({**row, "effective_status": effective,
                       "evidence_authenticity": "not_independently_checked"})
    return result


def review_workflow(case: dict[str, Any], *, allow_tokenizer_download: bool = False) -> dict[str, Any]:
    """Review one supplied decision snapshot; never advance its counters in place.

    The host agent supplies observations, checks sources and performs authorized
    work. This function only checks the declared contract and proposes a next step.
    """
    _obj(case, "workflow")
    if set(case) - {"schema_version", "id", "goal_case", "signals", "assumptions", "research", "context", "notice"}:
        raise InvalidData("workflow contains an unknown field")
    if type(allow_tokenizer_download) is not bool:
        raise InvalidData("allow_tokenizer_download must be boolean")
    if type(case.get("schema_version")) is not int or case["schema_version"] != 1:
        raise InvalidData("workflow.schema_version must be 1")
    _string(case, "id", label="workflow")
    goal_case = _obj(case.get("goal_case"), "workflow.goal_case")
    goal = review_goal_case(goal_case)
    if len(goal["candidates"]) > 2:
        raise InvalidData("think accepts at most two distinct candidates per decision")
    req = goal_case["request"]
    signals = _signals(case.get("signals", {}))
    audit = _assumptions(case.get("assumptions", []))
    unknown = [r["id"] for r in audit if r["critical"] and r["effective_status"] == "unverified"]
    refuted = [r["id"] for r in audit if r["critical"] and r["effective_status"] == "refuted"]
    triggers = []
    if signals["repeated_failures"] >= 2:
        triggers.append("repeated_failures")
    if signals["goal_conflict"]:
        triggers.append("goal_conflict")
    if signals["cost_overrun"]:
        triggers.append("cost_overrun")
    if refuted:
        triggers.append("refuted_assumption")

    research = None
    if case.get("research") is not None:
        research = review_research(_obj(case["research"], "workflow.research"))
    context = None
    if case.get("context") is not None:
        locks = [req["verbatim"], req["outcome"], *req["hard_constraints"], *req["acceptance"]]
        if req["method_status"] == "mandatory":
            locks.append(req["method"])
        context = review_context(_obj(case["context"], "workflow.context"),
                                 required_locks=list(dict.fromkeys(locks)),
                                 allow_tokenizer_download=allow_tokenizer_download)

    rows = goal["candidates"]
    eligible = [r["candidate_id"] for r in rows if r["status"] == "eligible_for_manual_pilot"]
    uncertain = [r["candidate_id"] for r in rows if r["status"] == "verify_before_pilot"]
    decisions = [r["candidate_id"] for r in rows if r["status"] == "human_decision_required"]
    if req["goal_confidence"] != "explicit":
        recommendation = "clarify_goal"
    elif signals["goal_conflict"]:
        recommendation = "resolve_goal_conflict"
    elif context and context["missing_in_original"]:
        recommendation = "restore_required_context"
    elif refuted or (triggers and not rows):
        recommendation = ("reframe_once" if signals["reframe_rounds_used"] == 0
                          else "stop_exploration_use_baseline_or_report_blocker")
    elif decisions and not (eligible or uncertain):
        recommendation = "check_existing_authorization"
    elif rows and not (eligible or uncertain or decisions):
        recommendation = "use_baseline"
    elif research and research.get("allocated_steps", 0) > 0:
        recommendation = "bounded_research"
    elif research and research.get("unresolved"):
        recommendation = "stop_research_report_gap"
    elif unknown or uncertain:
        recommendation = "verify_before_pilot"
    elif eligible:
        recommendation = "pilot_with_verification"
    else:
        recommendation = "use_baseline"

    if recommendation in ("use_baseline", "stop_exploration_use_baseline_or_report_blocker"):
        if goal["baseline_review"]["status"] == "check_existing_authorization":
            recommendation = "check_existing_authorization"

    # A blocked goal must not silently become permission for a research branch.
    research_allowed = recommendation == "bounded_research"
    return {
        "workflow_id": case["id"],
        "recommendation": recommendation,
        "goal_review": goal,
        "zoom_out": {"triggered": bool(triggers), "reasons": triggers,
                     "remaining_reframes": 1 - signals["reframe_rounds_used"]},
        "assumption_audit": audit,
        "critical_unknowns": unknown,
        "critical_refutations": refuted,
        "eligible_candidate_ids": eligible,
        "research_review": research,
        "research_execution_allowed_by_route": research_allowed,
        "context_review": context,
        "execution_authorized": False,
        "notice": (
            "Offline review of supplied claims only. No source was opened, no task executed, "
            "and no approval authenticated. The host must apply existing user authorization "
            "without asking again when it already covers the action. Reframing counters and "
            "research usage are supplied snapshots, not a persistent enforcement service."
        ),
    }
