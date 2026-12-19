# WARP3/warp2/webs/later_fit.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/later_fit.py
#  Used by   : warp2/webs/meaning_webs.py (write - before each concept's members join a web).
#  Uses      : nothing beyond Python.
#  Description:
#    When several concepts are matched to ONE meaning web, their members join
#    under that web one concept after another, and for a thing reached by two
#    of them the later concept's fit stands (the order is fixed: bigger
#    concepts first, smaller ones later). That can LOWER a thing's belonging:
#    fit 1.0 through a big concept, then 0.4 through a smaller one.
#    This counts it, and changes nothing: how many things were met again by a
#    later concept, how many had their fit lowered, raised or left the same,
#    the total drop and the worst single drop. Count only - no membership
#    reads it. Whether the later fit or the larger fit should stand is a
#    meaning choice; the counts are what it will be judged from.
#  User intention (Muse 3984, carried by the relay, 2026-12-18): "Do not change
#    it yet. First count it, on a natural turn: how many members get lowered this
#    way, by how much in total, and the worst single drop." BUILD_LOG 3070.
# ============================================================================
"""Counts, without changing anything, the fits a later concept lowered when it joined the same meaning web."""
from __future__ import annotations


class LaterFitCount:
    """How often the later concept's fit replaced an earlier one in the same web, and by how much - count only."""

    def __init__(self) -> None:
        """Intention: every count starts at nothing."""
        self.met_again, self.lowered, self.raised, self.same = 0, 0, 0, 0
        self.total_drop, self.worst_drop = 0.0, 0.0
        self.webs_with_lowered = 0

    def add(self, so_far: dict, held: dict) -> None:
        """Intention: before `held` joins a web that already holds `so_far`, count each thing whose fit it replaces."""
        lowered_here = 0
        for subject, fit in held.items():
            old = so_far.get(subject)
            if old is None:
                continue
            self.met_again += 1
            drop = float(old) - float(fit)
            if drop > 0:
                self.lowered += 1
                lowered_here += 1
                self.total_drop += drop
                self.worst_drop = max(self.worst_drop, drop)
            elif drop < 0:
                self.raised += 1
            else:
                self.same += 1
        self.webs_with_lowered += lowered_here > 0

    def as_dict(self) -> dict:
        """Intention: the line as it goes into the turn's record; it says it is a count only."""
        return {"count_only": True, "met_again": self.met_again, "lowered": self.lowered,
                "raised": self.raised, "same": self.same, "total_drop": round(self.total_drop, 4),
                "worst_drop": round(self.worst_drop, 4), "webs_with_lowered": self.webs_with_lowered}
