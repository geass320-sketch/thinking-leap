"""Evidence-aware, paired run comparison; no unearned claims of causality."""
from __future__ import annotations

import math
from typing import Any

from .core import InvalidData, _obj, _string, _strings


def _nonnegative(obj: dict, key: str, label: str) -> float:
    value = obj.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        raise InvalidData(f"{label}.{key} must be a finite nonnegative number")
    return float(value)


def validate_experiment(exp: dict[str, Any]) -> None:
    _obj(exp, "experiment")
    _string(exp, "id", label="experiment")
    _string(exp, "task_id", label="experiment")
    if exp.get("data_kind") not in ("synthetic", "measured"):
        raise InvalidData("experiment.data_kind must be synthetic or measured")
    _strings(exp, "acceptance", label="experiment", empty_ok=False)
    comparability = _obj(exp.get("comparability"), "experiment.comparability")
    for key in ("same_model", "same_tools", "same_task_and_criteria"):
        if not isinstance(comparability.get(key), bool):
            raise InvalidData(f"comparability.{key} must be boolean")
    for name in ("baseline", "leap"):
        run = _obj(exp.get(name), name)
        if not isinstance(run.get("acceptance_passed"), bool):
            raise InvalidData(f"{name}.acceptance_passed must be boolean")
        _nonnegative(run, "elapsed_minutes", name)
        _nonnegative(run, "total_cost_usd", name)
        _nonnegative(run, "human_minutes", name)
        _strings(run, "evidence_refs", label=name)
        if exp["data_kind"] == "measured" and not run["evidence_refs"]:
            raise InvalidData(f"{name}.evidence_refs required for measured runs")


def compare_experiment(exp: dict[str, Any]) -> dict[str, Any]:
    validate_experiment(exp)
    a, b = exp["baseline"], exp["leap"]
    c = exp["comparability"]
    comparable = all(c[k] for k in ("same_model", "same_tools", "same_task_and_criteria")) and a["acceptance_passed"] and b["acceptance_passed"]
    metrics = {}
    raw_savings = {}
    for k in ("elapsed_minutes", "total_cost_usd", "human_minutes"):
        base, leap = float(a[k]), float(b[k])
        saved = base - leap
        raw_savings[k] = saved
        rounded_saved = round(saved, 4)
        percent = saved / base * 100 if base > 0 else None
        # Keep small nonzero changes visible. Rounding must not hide a regression
        # as -0.0, and display precision must never decide the verdict.
        rounded_percent = round(percent, 2) if percent is not None and math.isfinite(percent) else None
        metrics[k] = {"baseline": base, "leap": leap,
                      "saved": rounded_saved if rounded_saved != 0 else saved,
                      "reduction_percent": (percent if rounded_percent == 0 else rounded_percent)}
        if percent is not None and not math.isfinite(percent):
            metrics[k]["reduction_percent_note"] = "percentage exceeds finite numeric range"
    if exp["data_kind"] == "synthetic":
        verdict = "illustration_only"
    elif not all(c[k] for k in ("same_model", "same_tools", "same_task_and_criteria")):
        verdict = "not_comparable"
    elif not (a["acceptance_passed"] and b["acceptance_passed"]):
        verdict = "quality_gate_failed"
    elif all(value >= 0 for value in raw_savings.values()) and any(value > 0 for value in raw_savings.values()):
        verdict = "promising_single_observation"
    else:
        verdict = "tradeoff_or_no_gain"
    return {
        "experiment_id": exp["id"],
        "task_id": exp["task_id"],
        "verdict": verdict,
        "quality_and_conditions_comparable": comparable,
        "metrics": metrics,
        "notice": "All run records are user-supplied. Referenced evidence is not independently authenticated. A single pair cannot prove causal or cross-domain generalization.",
    }
