# WARP3/warp2/work/side/size_that_fits.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/size_that_fits.py
#  Used by   : warp2/work/side/true_image_lessons.py (the rung a turn works
#              at, and whether that rung is the top of the ladder for now).
#  Uses      : stdlib statistics.
#  Description:
#    THE TOP OF THE SIZE LADDER IS THE BIGGEST SIZE THIS MACHINE CAN TRAIN
#    AT, NOT FULL SIZE. A rung fits when, by what its lessons measured to
#    cost here (the kept rows' `seconds`, teaching and reading alike), the
#    evidence the pass bar asks for (PASS_STREAK lessons) can be taught
#    within one turn. A rung never measured yet fits (it is measured by
#    being taught). The rung a turn works at is the saved rung or the
#    highest that fits, whichever is lower; a step passes at that rung when
#    the next does not fit — full size is the top only when it fits too.
#    Measured 2026-10-30: at full size one look-ahead reading of six frames
#    took 27 minutes and a turn taught one lesson; at 1/2 the same turn
#    taught dozens.
#  User intention (Andrew, 2026-10-29 22:35): "why they're not running at
#    full size ... shouldn't be the criteria that you should base things
#    around of. The reason why they trained at lesser size is so they could
#    be trained at all in a manner that we could actually get some data
#    from. We need to work with what we have here. Everything is running
#    like shit because it's so small. It's going to run like shit until we
#    get to a certain size. So we have to deal with what we have until we
#    can fit it in. But all of this will be lessons learned for the next
#    times we learn anything else at all."
# ============================================================================
"""The rung the machine can train at — the ladder's top for now."""
from __future__ import annotations

from statistics import median


class SizeThatFits:
    """Intention: which rungs fit this machine, by the lessons' own measured cost."""

    def __init__(self, turn_seconds: float, lessons_needed: int) -> None:
        """Intention: how long a turn teaches, and how many lessons the pass bar wants to see in it."""
        self.turn_seconds = float(turn_seconds)
        self.lessons_needed = max(1, int(lessons_needed))

    @staticmethod
    def cost_at(results: list, rung: int):
        """Intention: the middle cost of one lesson at this rung, in seconds, from the kept rows (every part of a
        lesson's `seconds` summed) — None when no lesson at this rung has been measured."""
        costs = []
        for row in results or []:
            if int(row.get("rung", -1)) != int(rung) or row.get("why") != "lesson":
                continue
            parts = row.get("seconds")
            if isinstance(parts, dict) and parts:
                costs.append(sum(float(v) for v in parts.values() if isinstance(v, (int, float))))
        return median(costs) if costs else None

    def fits(self, results: list, rung: int, read_seconds: float = 0.0) -> bool:
        """Intention: a rung fits when the pass bar's lessons, at their measured cost here, plus the turn's readings at
        this rung, fit one turn; a rung not yet measured fits."""
        cost = self.cost_at(results, rung)
        if cost is None or self.turn_seconds <= 0.0:
            # Intention: nothing measured, or a turn with no set teaching time (a test's one lesson a turn): no
            # ground to say it does not fit.
            return True
        return float(read_seconds) + cost * self.lessons_needed <= self.turn_seconds

    def rung_for(self, results: list, saved_rung: int, top_rung: int, read_seconds: float = 0.0) -> int:
        """Intention: the rung to work at — the saved rung, lowered to the highest rung that fits (rung 0 always)."""
        rung = min(int(saved_rung), int(top_rung))
        while rung > 0 and not self.fits(results, rung, read_seconds):
            rung -= 1
        return rung

    def is_top(self, results: list, rung: int, top_rung: int, read_seconds: float = 0.0) -> bool:
        """Intention: this rung is the ladder's top for now — the last rung, or the next one does not fit here."""
        return int(rung) >= int(top_rung) or not self.fits(results, int(rung) + 1, read_seconds)
