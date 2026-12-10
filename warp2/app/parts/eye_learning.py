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

from warp2.app import theme
from warp2.app.parts.cards import KeyValue, Panel, StatCard
from warp2.app.parts.eye_learning_reads import cards, rows
from warp2.app.parts.tiles import TileGrid

_TONES = {"good": theme.GOOD, "warn": theme.WARN, "accent": theme.ACCENT, "quiet": theme.QUIET}


class EyeLearning(Panel):
    """Intention (BUILD_LOG 2848): what the Eye is learning now — glanceable color-coded cards first, then
    concise detail lines, updated only when changed."""

    def __init__(self, state, parent=None) -> None:
        """Intention: the summary cards and detail lines read once at the start; `refresh` reads them again."""
        super().__init__("What the Eye is learning", parent)
        self.state = state
        self.shown: list = []
        self.shown_cards: list = []
        self.card_grid = TileGrid(tile_width=190)
        self.add(self.card_grid)
        self.lines = KeyValue()
        self.add(self.lines)
        self.refresh()

    def refresh(self) -> None:
        """Intention: the cards and lines read again and written only when they changed."""
        now_cards = cards(self.state)
        if now_cards != self.shown_cards:
            self.shown_cards = now_cards
            self.card_grid.setVisible(bool(now_cards))
            self.card_grid.fill([
                StatCard(c["title"], c["value"], c["caption"], _TONES.get(c["tone"], theme.ACCENT))
                for c in now_cards
            ])
        now = rows(self.state) or [("Nothing kept yet", "the Eye has not written its counts")]
        if now != self.shown:
            self.shown = now
            self.lines.set(now)
