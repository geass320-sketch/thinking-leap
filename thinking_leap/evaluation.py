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
    for k in ("elapsed_minutes", "total_cost_usd", "human_minutes"):
        base, leap = float(a[k]), float(b[k])
        metrics[k] = {"baseline": base, "leap": leap, "saved": round(base-leap, 4),
                      "reduction_percent": round((base-leap)/base*100, 2) if base > 0 else None}
    if exp["data_kind"] == "synthetic":
        verdict = "illustration_only"
    elif not all(c[k] for k in ("same_model", "same_tools", "same_task_and_criteria")):
        verdict = "not_comparable"
    elif not (a["acceptance_passed"] and b["acceptance_passed"]):
        verdict = "quality_gate_failed"
    elif all(metrics[k]["saved"] >= 0 for k in metrics) and any(metrics[k]["saved"] > 0 for k in metrics):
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
