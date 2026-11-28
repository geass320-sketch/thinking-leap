"""有预算的研究预检。只整理输入记录，不联网、不验证事实、不授予权限。"""
from __future__ import annotations

from copy import deepcopy
from datetime import date, datetime
from typing import Any
from urllib.parse import urlsplit

from .core import InvalidData, _obj, _string, _strings


def _integer(value: Any, label: str, minimum: int = 0, maximum: int | None = None) -> int:
    if type(value) is not int or value < minimum or (maximum is not None and value > maximum):
        raise InvalidData(f"{label} must be an integer between {minimum} and {maximum}")
    return value


def _date(value: str, label: str) -> None:
    try:
        if "T" in value:
            datetime.fromisoformat(value.replace("Z", "+00:00"))
        else:
            date.fromisoformat(value)
    except ValueError as exc:
        raise InvalidData(f"{label} must be an ISO date or datetime") from exc


def _validate(plan: dict[str, Any]) -> tuple[dict, list[dict], dict[str, dict], str, int]:
    _obj(plan, "research")
    _string(plan, "id", label="research")
    _string(plan, "decision", label="research")
    budget = _obj(plan.get("budget", {}), "research.budget")
    limits = {
        "total_steps": _integer(budget.get("total_steps", 8), "budget.total_steps"),
        "per_task_steps": _integer(budget.get("per_task_steps", 3), "budget.per_task_steps"),
        "max_parallel": _integer(budget.get("max_parallel", 2), "budget.max_parallel", 1, 2),
    }
    phase = plan.get("phase", "initial")
    if phase not in ("initial", "gap", "complete"):
        raise InvalidData("research.phase must be initial/gap/complete")
    rounds = _integer(plan.get("gap_rounds_used", 0), "research.gap_rounds_used", 0, 1)
    if (phase == "initial" and rounds != 0) or (phase == "gap" and rounds != 1):
        raise InvalidData("initial phase requires zero gap rounds; gap phase requires one")
    sources = plan.get("sources")
    if not isinstance(sources, list):
        raise InvalidData("research.sources must be a list")
    source_map: dict[str, dict] = {}
    for index, source in enumerate(sources):
        label = f"sources[{index}]"
        _obj(source, label)
        sid = _string(source, "id", label=label)
        if sid in source_map:
            raise InvalidData(f"duplicate source id: {sid}")
        for key in ("locator", "checked_at", "claim"):
            _string(source, key, label=label)
        _date(source["checked_at"], f"{label}.checked_at")
        if source.get("kind") not in ("primary", "secondary", "local"):
            raise InvalidData(f"{label}.kind must be primary/secondary/local")
        if source.get("status") not in ("supports", "opposes", "uncertain"):
            raise InvalidData(f"{label}.status must be supports/opposes/uncertain")
        if ("url" in source) == ("path" in source):
            raise InvalidData(f"{label} requires exactly one of url/path")
        if "url" in source:
            url = _string(source, "url", label=label)
            try:
                parsed = urlsplit(url)
                valid = parsed.scheme in ("https", "http") and bool(parsed.hostname)
                valid = valid and parsed.username is None and parsed.password is None
            except ValueError:
                valid = False
            if not valid:
                raise InvalidData(f"{label}.url must be an HTTP(S) URL without credentials")
        else:
            _string(source, "path", label=label)
        source_map[sid] = source
    tasks = plan.get("tasks")
    if not isinstance(tasks, list):
        raise InvalidData("research.tasks must be a list")
    task_ids: set[str] = set()
    for index, task in enumerate(tasks):
        label = f"tasks[{index}]"
        _obj(task, label)
        tid = _string(task, "id", label=label)
        if tid in task_ids:
            raise InvalidData(f"duplicate task id: {tid}")
        task_ids.add(tid)
        for key in ("question", "scope", "decision"):
            _string(task, key, label=label)
        if task.get("status") not in ("open", "answered", "blocked", "conflicted"):
            raise InvalidData(f"{label}.status must be open/answered/blocked/conflicted")
        _integer(task.get("steps_used"), f"{label}.steps_used")
        if type(task.get("critical")) is not bool:
            raise InvalidData(f"{label}.critical must be true/false")
        refs = _strings(task, "source_ids", label=label)
        if any(sid not in source_map for sid in refs):
            raise InvalidData(f"{label}.source_ids contains an unknown source")
        if task["status"] == "answered":
            _string(task, "answer", label=label)
        elif "answer" in task:
            _string(task, "answer", label=label)
        if task["status"] == "blocked":
            _string(task, "blocker", label=label)
        elif "blocker" in task:
            _string(task, "blocker", label=label)
    return limits, tasks, source_map, phase, rounds


def review_research(plan: dict[str, Any]) -> dict[str, Any]:
    """返回有界研究建议。source.status 表示对所记录答案的支持关系，由调用者提供。

    每个任务需要 id/question/scope/decision/status/steps_used/source_ids/critical；
    answered 还需 answer，blocked 还需 blocker。来源需要 id、url 或 path、
    locator、checked_at、kind、claim、status。所有次数都是输入声明，无法证明真实使用。
    去重仅折叠空白后比较 question/scope/decision，不推测语义等价。
    """
    budget, tasks, sources, phase, rounds = _validate(plan)
    groups: dict[tuple[str, str, str], list[dict]] = {}
    for task in tasks:
        key = tuple(" ".join(task[field].split()) for field in ("question", "scope", "decision"))
        groups.setdefault(key, []).append(task)

    spent = sum(task["steps_used"] for task in tasks)
    remaining = max(0, budget["total_steps"] - spent)
    available = remaining
    rows: list[dict] = []
    gaps: list[dict] = []
    conflicts: list[dict] = []
    duplicates: list[dict] = []
    gap_available = False

    for members in groups.values():
        task = members[0]
        group_spent = sum(member["steps_used"] for member in members)
        task_remaining = max(0, budget["per_task_steps"] - group_spent)
        source_ids = list(dict.fromkeys(sid for member in members for sid in member["source_ids"]))
        evidence = [sources[sid] for sid in source_ids]
        answers = list(dict.fromkeys(member["answer"] for member in members if member["status"] == "answered"))
        critical = any(member["critical"] for member in members)
        has_primary_support = any(s["kind"] in ("primary", "local") and s["status"] == "supports" for s in evidence)
        opposition = [s["id"] for s in evidence if s["status"] == "opposes"]
        conflict = bool(opposition or len(answers) > 1 or any(m["status"] == "conflicted" for m in members))
        blocked = any(member["status"] == "blocked" for member in members)
        answered = len(answers) == 1 and has_primary_support and not conflict and not blocked
        reasons: list[str] = []
        if not answers:
            reasons.append("answer_not_recorded")
        if not has_primary_support:
            reasons.append("primary_or_local_support_not_recorded")
        if conflict:
            reasons.append("conflicting_or_opposing_evidence")
            conflicts.append({"task_id": task["id"], "source_ids": source_ids,
                              "opposing_source_ids": opposition, "supplied_answers": answers})
        if blocked:
            reasons.append("reported_blocker")

        allocated = 0
        if answered:
            status, stop = "evidence_recorded", "supplied_answer_has_support"
        elif phase == "complete":
            status, stop = "stopped", "phase_complete"
        elif blocked:
            status, stop = "stopped", "reported_blocker"
        elif phase == "gap" and not critical:
            status, stop = "stopped", "gap_round_is_for_critical_questions_only"
        elif remaining == 0:
            status, stop = "stopped", "total_budget_exhausted"
        elif task_remaining == 0:
            status, stop = "stopped", "task_budget_exhausted"
        elif available == 0:
            status, stop = "deferred", "remaining_budget_reserved_for_earlier_tasks"
        else:
            allocated = min(task_remaining, available)
            available -= allocated
            status, stop = "research_planned", "bounded_allocation"

        if not answered:
            gaps.append({"task_id": task["id"], "question": task["question"],
                         "decision": task["decision"], "critical": critical, "reasons": reasons})
            if phase == "initial" and rounds == 0 and critical and not blocked and remaining and task_remaining:
                gap_available = True
        rows.append({
            "task_id": task["id"], "member_ids": [m["id"] for m in members],
            "question": task["question"], "scope": task["scope"], "decision": task["decision"],
            "status": status, "stop_reason": stop, "critical": critical,
            "reported_steps_used": group_spent, "remaining_steps": task_remaining,
            "allocated_steps": allocated, "source_ids": source_ids, "supplied_answers": answers,
            "blockers": [m["blocker"] for m in members if m["status"] == "blocked"],
            "unresolved_reasons": reasons, "verified": False,
        })
        for duplicate in members[1:]:
            row = {"task_id": duplicate["id"], "duplicate_of": task["id"],
                   "reported_steps_used": duplicate["steps_used"], "remaining_steps": 0,
                   "allocated_steps": 0, "status": "deduplicated", "stop_reason": "duplicate_task",
                   "source_ids": list(duplicate["source_ids"])}
            duplicates.append(row)

    allocated_total = sum(row["allocated_steps"] for row in rows)
    if phase == "complete":
        status, stop, next_action = "stopped", "phase_complete", "review_findings_and_gaps"
    elif not tasks:
        status, stop, next_action = "no_research_needed", "no_tasks", "use_existing_evidence"
    elif not gaps:
        status, stop, next_action = "evidence_recorded", "supplied_answers_cover_tasks", "review_evidence_and_decide"
    elif allocated_total:
        status, stop, next_action = "research_planned", "bounded_allocation", "collect_evidence_within_budget"
    else:
        status, next_action = "stopped", "return_findings_and_unresolved_gaps"
        stop = "total_budget_exhausted" if remaining == 0 else "no_eligible_task_budget"
    return {
        "plan_id": plan["id"], "decision": plan["decision"], "phase": phase,
        "status": status, "stop_reason": stop, "next_action": next_action,
        "budget": budget, "reported_steps_used": spent,
        "remaining_steps": remaining, "allocated_steps": allocated_total,
        "unallocated_steps": available, "budget_exceeded": spent > budget["total_steps"],
        "gap_rounds_used": rounds, "gap_round_available": gap_available,
        "suggested_parallel_limit": min(budget["max_parallel"], sum(r["allocated_steps"] > 0 for r in rows)),
        "tasks": rows, "duplicates": duplicates, "unresolved": gaps, "conflicts": conflicts,
        "sources": deepcopy(list(sources.values())), "verified": False,
        "notice": "Offline review of supplied claims and counters only. Sources, answers, costs and authority are not independently verified. Allocations are plans, not spent steps; no tools or agents were run. A completed plan cannot schedule a follow-up; continuing elsewhere must retain this ledger and its single-gap-round limit.",
    }
