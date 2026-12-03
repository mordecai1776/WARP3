# WARP3/projects/pop_growth_lab/lab/ways/nothing_added.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/ways/nothing_added.py
#  Used by   : lab/ways/__init__ (found by itself), lab/run.py (a way with adds = False grows nothing).
#  Uses      : lab/ways/base.py.
#  Description:
#    NO NODE AT ALL. The same network taught the same batches with nothing added. Seen in the first run on the
#    Eye's own pairs: the loss on held-out rows fell from 3.0 to 0.28 for almost every way, and the new node
#    carried none of the answer - the teaching did it, not the node. Every way's loss cut is read against this.
#  User intention (Andrew, 2026-11-27 13:11): "all of it" (better measures).
# ============================================================================
"""The line to beat: the same teaching, no new node."""
from __future__ import annotations

from .base import Way


class NothingAdded(Way):
    """Intention: grows nothing; its row in the table is what the teaching alone does."""

    name = "nothing_added"
    adds = False

    def start(self, model, level: int, index: int, entries: list) -> None:
        """Intention: nothing to start."""
