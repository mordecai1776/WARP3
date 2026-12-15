# WARP3/warp2/progress/graded.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/progress/graded.py
#  Used by   : warp2/progress/gather.py.
#  Uses      : warp2/progress/{files,trend}.py; reads state/training/outputs.jsonl
#              (warp2/train/outputs.py — every answer, graded).
#  Description:
#    Every graded answer, by day: how many, what share passed, the mean score
#    — and which way the daily pass share is going. A day with few answers
#    says less, so the count is shown beside it.
#  User intention (Andrew, 2026-09-25): "everything every model does must be
#    kept as training"; 2026-10-16: is it improving as a whole.
# ============================================================================
from __future__ import annotations

from pathlib import Path

from warp2.progress import files
from warp2.progress.trend import heat


class GradedByDay:
    """Graded answers, day by day."""

    def __init__(self, state) -> None:
        """Intention: where the graded answers are."""
        self.path = Path(state) / "training" / "outputs.jsonl"

    def read(self) -> dict:
        """Intention: one line per day with answers, oldest first, and the heat of the pass share over the newest ten days."""
        out = files.derived(self.path, "graded_by_day", by_day) or []
        # Intention (BUILD_LOG 2977; Andrew 2026-12-15 12:45: the one graph "I wanted you to split into several that
        # showed how each one was doing"): the same days counted for each model apart (`by_model`).
        models = files.derived(self.path, "graded_by_model", by_model) or {}
        return {"days": out, "total": sum(d["n"] for d in out),
                "pass_heat": heat([d["passed_share"] for d in out[-10:]]), "models": models}


def _counted(days: dict) -> list:
    """Intention: kept day counts as the lines a chart draws, oldest day first."""
    out = []
    for day in sorted(days):
        held = days[day]
        out.append({"day": day, "n": held["n"],
                    "passed_share": round(held["passed"] / held["n"], 4),
                    "mean_score": round(held["score_sum"] / held["scored"], 4) if held["scored"] else None})
    return out


def _count(days: dict, row: dict, day: str) -> None:
    """Intention: one graded answer added to its day."""
    held = days.setdefault(day, {"day": day, "n": 0, "passed": 0, "score_sum": 0.0, "scored": 0})
    held["n"] += 1
    held["passed"] += 1 if row.get("passed") else 0
    score = row.get("score")
    if type(score) in (int, float):
        held["score_sum"] += float(score)
        held["scored"] += 1


def whose(row: dict) -> list:
    """Intention: whose answer a graded row is - every name its `by` holds (the model or the part of the warp
    that answered); a row that names nobody is its kind's (a judge's vote read against the verdict: "judge:kg"
    is the judges')."""
    by = row.get("by")
    if isinstance(by, dict) and by:
        return [str(name) for name in by]
    kind = str(row.get("kind") or "").partition(":")[0].strip()
    return [f"({kind or 'nobody named'})"]


def by_model(path) -> dict:
    """Intention: {model: its graded answers day by day} - the same count as `by_day`, each model on its own."""
    models: dict = {}
    for row in files.each_row(path):
        if row.get("e") != "graded":
            continue
        day = str(row.get("at") or "").partition("T")[0]
        if not day:
            continue
        for name in whose(row):
            _count(models.setdefault(name, {}), row, day)
    return {name: _counted(days) for name, days in sorted(models.items())}


def by_day(path) -> list:
    """Intention: the graded answers counted day by day as the file is streamed."""
    days: dict = {}
    for row in files.each_row(path):
        if row.get("e") != "graded":
            continue
        day = str(row.get("at") or "")[:10]
        if not day:
            continue
        held = days.setdefault(day, {"day": day, "n": 0, "passed": 0, "score_sum": 0.0, "scored": 0})
        held["n"] += 1
        held["passed"] += 1 if row.get("passed") else 0
        score = row.get("score")
        if type(score) in (int, float):
            held["score_sum"] += float(score)
            held["scored"] += 1
    out = []
    for day in sorted(days):
        held = days[day]
        out.append({"day": day, "n": held["n"],
                    "passed_share": round(held["passed"] / held["n"], 4),
                    "mean_score": round(held["score_sum"] / held["scored"], 4) if held["scored"] else None})
    return out
