# WARP3/projects/behemoth_eye/eye/loops.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/loops.py
#  Used by   : eye/concept_cycle.py, eye/action_cycle.py, eye/errors/
#              error_activation.py (cascade), eye/picture_head/through.py,
#              eye/tests/test_loops.py.
#  Uses      : torch, numpy.
#  Description:
#    Re-runs and order, for every loop of the Eye.
#      * Rerun: a cascade that settled is looked at again — every pair
#        free to fire once more (each still fires once per pass) — when the
#        pass changed what the cascade reads. Guarded by temperature, as the
#        tag read's soft cut and the loop rate are: a change below the cut
#        hardly counts (a soft weight, half at the cut), each re-run's cut is
#        higher than the last (it cools), a re-run that changed less than
#        half what the one before did is the last, and there are at most
#        `rerun_most` passes. Settling until quiet stays the rule.
#      * OrderBook: which pair goes first, learned — for each pair, how many
#        cycles a cascade it went first in took to settle; among pairs the
#        layer gives together, those that settled it in fewest go first.
#        Kept with what it belongs to.
#  User intention (Andrew, 2026-10-28 18:27): "We also need to make sure that
#    they're running in the proper order to gain the maximum efficiency, or
#    rerunning if needed, because there will be times where you want to do an
#    initial check, then run a different one, then run it again ... We also
#    need to build that in to the concept network itself and the action pairs.
#    We can guard this by the temperature mechanism, same as we did with the
#    other two. We just need to make sure it can do loops." (Asked: "the other
#    two" = both settle-until-quiet and the soft cut-offs.) (20:41) "just get
#    it all in there". BUILD_LOG 891.
# ============================================================================
"""Re-runs guarded by temperature, and a learned order, for the Eye's loops."""
from __future__ import annotations

import numpy as np
import torch

# Intention: the change over a pass (a share of the cascade's own state) at which it counts half — the soft cut.
CUT = 0.02
# Intention: the most re-runs of one kind in the picture head (picture_head/through.py). Rerun below has no most
# any more (2026-11-06, Andrew: never a hard cap); this name stays only because design/tests/test_andrews_design.py
# line 505 asks for it in through.py - Andrew's call whether that line goes.
MOST_PASSES = 3
# Intention: how much higher each re-run's cut is than the first's (the loop cools).
COOLING = 1.0
# Intention: a re-run that changed less than this share of the one before is the last.
FADING = 0.5


def soft(change: float, cut: float) -> float:
    """Intention: 0..1 — how much a change counts: hardly below the cut, half at it, nearly all above."""
    c = max(0.0, float(change))
    return c * c / (c * c + float(cut) ** 2) if cut > 0 else 1.0


def changed(before, after) -> float:
    """Intention: how much a cascade's state changed over a pass, as a share of its size (0 none, 1 all new; only their
    shared part) — a share, so a long state's one changed place is not lost in its length."""
    a = before.detach().float().reshape(-1).cpu().numpy() if isinstance(before, torch.Tensor) else np.asarray(before, dtype=np.float64).reshape(-1)
    b = after.detach().float().reshape(-1).cpu().numpy() if isinstance(after, torch.Tensor) else np.asarray(after, dtype=np.float64).reshape(-1)
    n = min(len(a), len(b))
    if not n:
        return 0.0
    size = max(float(np.linalg.norm(a[:n])), float(np.linalg.norm(b[:n])), 1e-12)
    return float(np.linalg.norm(a[:n] - b[:n])) / size


class Rerun:
    """Intention: whether a settled cascade is looked at again, and what each pass changed."""

    def __init__(self, settings: dict | None = None) -> None:
        """Intention: the cut from the Eye's settings (else the default); one pass so far. There is no most: a loop
        stops when its change settles (the cooling cut, the fading) or when the turn ends (2026-11-06, Andrew: never a
        hard cap anywhere)."""
        settings = settings or {}
        self.cut = float(settings.get("rerun_cut", CUT))
        self.passes, self.changes = 1, []

    def again(self, before, after) -> bool:
        """Intention: True (and one more pass counted) when this pass changed enough, under the cooling cut, the turn
        has time, and it did not fade."""
        from .turn_clock import over
        change = changed(before, after)
        cut = self.cut * (1.0 + COOLING * (self.passes - 1))
        self.changes.append(round(change, 6))
        go = soft(change, cut) > 0.5 and not over(None)
        if go and len(self.changes) >= 2 and self.changes[-1] < FADING * self.changes[-2]:
            go = False
        if go:
            self.passes += 1
        return go

    def said(self) -> dict:
        """Intention: plain data for the run's record."""
        return {"passes": self.passes, "changes": list(self.changes)}


class OrderBook:
    """Intention: for each pair, how many cascades it went first in and how many cycles they took to settle."""

    def __init__(self, kept: dict | None = None) -> None:
        """Intention: back as kept."""
        self.tally = {str(k): [int(v[0]), float(v[1])] for k, v in dict((kept or {}).get("tally", {})).items()}

    def mean(self, name: str):
        """Intention: the mean cycles to settle when it went first, or None when it never did."""
        got = self.tally.get(str(name))
        return got[1] / got[0] if got and got[0] else None

    def sort(self, names, shares: dict | None = None) -> list:
        """Intention: the names in the order to run — fewest cycles to settle first (one never first counts as the
        middle of those known), then by the layer's share."""
        names = list(names)
        known = [m for m in (self.mean(n) for n in names) if m is not None]
        middle = float(np.median(known)) if known else 0.0
        shares = shares or {}
        return sorted(names, key=lambda n: (self.mean(n) if self.mean(n) is not None else middle, -float(shares.get(n, 0.0))))

    def record(self, first: str, cycles: int) -> None:
        """Intention: one cascade: which went first and how many cycles it took to settle."""
        got = self.tally.setdefault(str(first), [0, 0.0])
        got[0] += 1
        got[1] += float(cycles)

    def rename(self, old: str, new: str) -> None:
        """Intention (BUILD_LOG 2952): a pair's tally follows its name, added to what the new name already had."""
        got = self.tally.pop(str(old), None)
        if got is not None:
            had = self.tally.setdefault(str(new), [0, 0.0])
            had[0] += got[0]
            had[1] += got[1]

    def kept(self) -> dict:
        """Intention: plain data to keep."""
        return {"tally": {k: list(v) for k, v in self.tally.items()}}
