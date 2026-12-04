# WARP3/warp2/app/parts/eye_learning.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/app/parts/eye_learning.py
#  Used by   : warp2/app/pages/eye_tree.py (the top of the Eye tab).
#  Uses      : warp2/app/parts/cards.py (Panel, KeyValue), warp2/app/parts/eye_learning_reads.py (rows).
#  Description:
#    The panel at the top of the Eye tab: what the Eye is being given and taught, in a few plain lines
#    (eye_learning_reads.py). It reads a handful of small files and writes its lines again only when they differ.
#  User intention (Andrew, 2026-12-03 19:38): "just have what a person would want to see on each tab".
# ============================================================================
"""The Eye tab's first panel: what the Eye is being given and taught."""
from __future__ import annotations

from warp2.app.parts.cards import KeyValue, Panel
from warp2.app.parts.eye_learning_reads import rows


class EyeLearning(Panel):
    """Intention: what the Eye is learning now, before anything about how its concepts group."""

    def __init__(self, state, parent=None) -> None:
        """Intention: the lines read once at the start; `refresh` reads them again."""
        super().__init__("What the Eye is learning", parent)
        self.state = state
        self.shown: list = []
        self.lines = KeyValue()
        self.add(self.lines)
        self.refresh()

    def refresh(self) -> None:
        """Intention: the lines read again and written only when they changed (nothing is redrawn for nothing)."""
        now = rows(self.state) or [("Nothing kept yet", "the Eye has not written its counts")]
        if now != self.shown:
            self.shown = now
            self.lines.set(now)
