# WARP3/warp2/number_mine/known.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/number_mine/known.py
#  Used by   : warp2/number_mine/mine.py; tests.
#  Uses      : nothing.
#  Description:
#    THE KNOWN STARTER SETS. Every row a run makes is a starter set whose own run is already
#    known: it is the rest of the run it came from. A seed that is found here is not run again;
#    the place it was made is kept instead. Only rows that can come up as a seed (no box below
#    zero or past the seed limit) are held, and only for rules that do not use the row number,
#    since with the row number a row is not the same starter as a seed with the same boxes.
#  User intention (Andrew, 2026-11-17 16:51):
#    "It should then treat all that the generation that was produced as known starter sets and
#    save those results so it doesn't double its work."
# ============================================================================
"""The starter sets already made by an earlier run, so no run is done twice."""
from __future__ import annotations


class Known:
    """Intention: the rows already made that could come up as a seed, each with the seed and row that made it."""

    def __init__(self, limit: int, uses_row: bool):
        """Intention: `limit` is one past the biggest box a seed can have; nothing is held when the rule uses the row number."""
        self._limit, self._holds, self._made = limit, not uses_row, {}

    def where(self, seed: tuple):
        """Intention: (the seed that made it, the row) if this starter set was already made, else None."""
        return self._made.get(tuple(seed))

    def add(self, rows: list) -> None:
        """Intention: hold a run's rows (seed first) that could come up as a seed later."""
        if not self._holds:
            return
        for r, row in enumerate(rows[1:], 1):
            if 0 <= min(row) and max(row) < self._limit:
                self._made.setdefault(row, (rows[0], r))
