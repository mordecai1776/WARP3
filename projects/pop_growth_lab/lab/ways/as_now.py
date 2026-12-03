# WARP3/projects/pop_growth_lab/lab/ways/as_now.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/ways/as_now.py
#  Used by   : lab/ways/__init__ (found by itself), lab/run.py.
#  Uses      : lab/ways/base.py, behemoth_eye/pairs/useful_growth.py (start_useful, gradient_map).
#  Description:
#    THE WAY THE EYE GROWS A NODE TODAY, the measure every idea is set against: nothing coming in, the gate open,
#    outgoing weights along the loss's strongest pull.
#  User intention (Andrew, 2026-11-27 00:39): "could we find a better way to add a new node to the next level?"
# ============================================================================
"""Today's way: blind coming in, outgoing along the strongest pull."""
from __future__ import annotations

from behemoth_eye.pairs.useful_growth import gradient_map, start_useful

from .base import Way


class AsNow(Way):
    """Intention: exactly what pop_net does now, so the table has the line to beat."""

    name = "as_now"

    def start(self, model, level: int, index: int, entries: list) -> None:
        """Intention: the Eye's own start."""
        start_useful(model, level, index, gradient_map(model, entries, level))
