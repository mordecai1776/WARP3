# WARP3/projects/pop_growth_lab/lab/ways/as_now_where_it_picks.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/ways/as_now_where_it_picks.py
#  Used by   : lab/ways/__init__ (found by itself).
#  Uses      : lab/ways/as_now.py, behemoth_eye/pairs/useful_growth.py (best_level).
#  Description:
#    TODAY'S WAY WITH TODAY'S OWN CHOICE OF LEVEL. Every other way in the lab adds its node on the next level; this
#    one lets the Eye pick the level as it does now (where the loss pulls hardest), so the table also shows what
#    the Eye would have done by itself from the same network.
#  User intention (Andrew, 2026-11-27 00:50): "test as many ideas as we can".
# ============================================================================
"""What the Eye does today, level and all."""
from __future__ import annotations

from behemoth_eye.pairs.useful_growth import best_level

from .as_now import AsNow


class AsNowWhereItPicks(AsNow):
    """Intention: today's start, on the level today's rule picks."""

    name = "as_now_where_it_picks"

    def level(self, model, entries: list) -> int:
        """Intention: where the loss pulls hardest, as pop_net chooses now."""
        return best_level(model, entries)[0]
