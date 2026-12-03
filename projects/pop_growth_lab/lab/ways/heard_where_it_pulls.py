# WARP3/projects/pop_growth_lab/lab/ways/heard_where_it_pulls.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/ways/heard_where_it_pulls.py
#  Used by   : lab/ways/__init__ (found by itself), lab/rules/the_rules.py (GrowWhenStalledHeardWhereItPulls).
#  Uses      : lab/ways/born_reading_and_heard.py; behemoth_eye/pairs/useful_growth.py (best_level).
#  Description:
#    BORN READING AND HEARD, ON THE LEVEL THE LOSS PULLS HARDEST. The ladder showed why this is needed: on the
#    band a node added on the next level, above the one node there is, changed nothing (0.734 right with one node
#    and with three), while the Eye's own choice of level reached 0.979. A node above one node can only read that
#    one node; what the band lacks is a second line beside it. So this way keeps the lab's best start and lets
#    the level be measured, not fixed: beside the others when that is where the pull is, above when it is there.
#  User intention (Andrew, 2026-11-27 14:21): "find the best path that we can get go from one node to the least
#    amount needed".
# ============================================================================
"""The lab's best start, on the level where the loss pulls hardest."""
from __future__ import annotations

from behemoth_eye.pairs.useful_growth import best_level

from .born_reading_and_heard import BornReadingAndHeard


class HeardWhereItPulls(BornReadingAndHeard):
    """Intention: born reading and heard; the level is the one the loss pulls on hardest."""

    name = "heard_where_it_pulls"

    def level(self, model, entries: list) -> int:
        """Intention: where the loss pulls hardest (the Eye's own measure of it)."""
        return best_level(model, entries)[0]
