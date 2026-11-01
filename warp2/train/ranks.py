# WARP2/warp2/train/ranks.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/ranks.py
#  Used by   : warp2/train/learned_weight.py (whether the code weigher's
#              readings are used at all).
#  Uses      : (stdlib) math.
#  Description:
#    Whether a model's readings rank outcomes better than chance, from
#    readings taken BEFORE each outcome was learned (so every one is held
#    out). The measure is the rank score (AUC: the chance that a worthwhile
#    case is read higher than a worthless one; 0.5 is chance) and its
#    standard error (Hanley and McNeil, 1982). It beats chance when the score
#    is above 0.5 by more than two standard errors — no set count of cases.
#  User intention (Andrew, 2026-10-03): take the code weigher out of the
#    weighting until it can do the job ("Code weigher decision"), and "we need
#    to make sure that everything does steady improvements".
# ============================================================================
"""Does a model rank outcomes better than chance, on held-out readings?"""
from __future__ import annotations

import math


def rank_score(scored: list) -> dict:
    """The rank score of (reading, outcome) pairs — outcome above nought is worthwhile — with its standard error.

    Intention: ties count a half, as the usual definition does.
    """
    good = [float(p) for p, worth in scored if float(worth) > 0.0]
    bad = [float(p) for p, worth in scored if float(worth) <= 0.0]
    if not good or not bad:
        return {"auc": 0.5, "se": float("inf"), "good": len(good), "bad": len(bad)}
    ordered = sorted([(p, 1) for p in good] + [(p, 0) for p in bad])
    rank_sum, i = 0.0, 0
    while i < len(ordered):
        j = i
        while j < len(ordered) and ordered[j][0] == ordered[i][0]:
            j += 1
        mean_rank = (i + 1 + j) / 2.0
        rank_sum += mean_rank * sum(1 for k in range(i, j) if ordered[k][1])
        i = j
    n1, n0 = len(good), len(bad)
    auc = (rank_sum - n1 * (n1 + 1) / 2.0) / (n1 * n0)
    q1, q2 = auc / (2.0 - auc), 2.0 * auc * auc / (1.0 + auc)
    se = math.sqrt(max(0.0, (auc * (1 - auc) + (n1 - 1) * (q1 - auc ** 2) + (n0 - 1) * (q2 - auc ** 2)) / (n1 * n0)))
    return {"auc": auc, "se": se, "good": n1, "bad": n0}


def beats_chance(scored: list) -> bool:
    """Intention: the rank score above chance by more than two standard errors."""
    said = rank_score(scored)
    return said["auc"] - 2.0 * said["se"] > 0.5
