# WARP3/warp2/train/paired.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/paired.py
#  Used by   : warp2/train/candidate_check.py (a round's model set against what
#              it would replace, job by job), warp2/train/runner.py (graduated:
#              the promotion reads it).
#  Uses      : stdlib math.
#  Description:
#    TWO MODELS JUDGED ON THE SAME JOBS, JOB BY JOB. Each job on a scorecard
#    has a score (a point for the gate, a point for its test passing). The
#    per-job differences between two cards are taken over the jobs both did;
#    their mean is how much better the new model is, and the standard error of
#    that mean is how far chance alone moves it. A round has shown it is
#    better only when the mean is above nought by more than its own standard
#    error. Measured 2026-11-09 on the record: 47 rounds were each judged by
#    two whole-benchmark rates on 53 points, where one unpaired rate carries
#    about 7 points of noise - rounds 2 points apart were being told apart by
#    chance. (Adding Error Bars to Evals, arXiv 2411.00640: paired
#    differences on the same questions.)
#    How many jobs it would take to see a difference of a given size is said
#    too (jobs_needed), from the spread already measured.
#  User intention (Andrew, 2026-11-09 21:37): "we ought to be able to do it
#    pretty well ... Maybe into exotic forms of testing or learning." 21:46:
#    "Yeah, let's get all that in there." (BUILD_LOG 1488.)
# ============================================================================
"""Two scorecards compared job by job: the mean difference, its standard error, and whether one is really better."""
from __future__ import annotations

import math


def job_scores(card: dict) -> dict:
    """Intention: {job id: its score} from a scorecard - the fixed jobs (a point each) and the held-out jobs (a point
    for the gate, a point for the test)."""
    out = {}
    for row in (card or {}).get("results") or ():
        if isinstance(row, dict) and row.get("task_id") is not None:
            out["fixed:" + str(row["task_id"])] = float(bool(row.get("gate_passed")))
    for row in ((card or {}).get("held_out") or {}).get("results") or ():
        if isinstance(row, dict) and row.get("task_id") is not None:
            out["held:" + str(row["task_id"])] = float(bool(row.get("gate_passed"))) + float(bool(row.get("test_passed")))
    return out


def paired(new: dict, old: dict) -> dict:
    """{"jobs", "mean", "se", "better", "wins", "losses"} over the jobs both cards did; {} when they share none.

    Intention: `better` is the mean difference standing above nought by more than its own standard error. With one
    shared job there is no spread to measure, so nothing is shown.
    """
    mine, theirs = job_scores(new), job_scores(old)
    shared = sorted(set(mine) & set(theirs))
    if not shared:
        return {}
    diffs = [mine[job] - theirs[job] for job in shared]
    count = len(diffs)
    mean = sum(diffs) / count
    if count < 2:
        return {"jobs": count, "mean": round(mean, 6), "se": None, "better": False,
                "wins": sum(d > 0 for d in diffs), "losses": sum(d < 0 for d in diffs)}
    spread = sum((d - mean) ** 2 for d in diffs) / (count - 1)
    se = math.sqrt(spread / count)
    return {"jobs": count, "mean": round(mean, 6), "se": round(se, 6), "better": mean > se,
            "wins": sum(d > 0 for d in diffs), "losses": sum(d < 0 for d in diffs)}


def jobs_needed(found: dict, effect: float) -> int | None:
    """Intention: how many jobs it takes for a mean difference of `effect` to stand one standard error clear, from the
    spread this comparison measured; None when there is no spread or no effect to plan for."""
    if not found or not found.get("se") or not effect:
        return None
    spread = float(found["se"]) ** 2 * int(found["jobs"])
    return max(2, math.ceil(spread / float(effect) ** 2))
