# WARP3/warp2/app/parts/seen_chart.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/app/parts/seen_chart.py
#  Used by   : warp2/app/pages/improving.py (one for each model's graded answers);
#              warp2/app/tests/test_a_graph_is_made_when_it_is_seen.py.
#  Uses      : PySide6 (QWidget, QVBoxLayout, QTimer).
#  Description:
#    A GRAPH IS MADE WHEN IT IS FIRST ON THE SCREEN, AND DRAWN AGAIN ONLY WHEN ITS NUMBERS CHANGED. The place of
#    the graph is held at the graph's own height from the start, so the page is as long as it will be; the
#    graph itself is made the first time its place is painted - Qt paints only what is in view - and what it was
#    last handed is kept, so a graph further down the page costs nothing until someone scrolls to it.
#  Seen (2026-12-15 12:55, state/diagnostics/ui_stalls.jsonl): opening "Is it improving?" with one graph a model
#    (32 of them, BUILD_LOG 2977) froze the window for 4.2 s in five stalls, and 1.8 s more when it was sized.
#  User intention (Andrew, 2026-12-15 12:57): "the did it improve tab is now to slow to even load properly";
#    (Andrew): the window never freezes the thing it watches.
# ============================================================================
"""A place on a page whose graph is made when it is first seen."""
from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QVBoxLayout, QWidget


class SeenChart(QWidget):
    """The place of one graph: empty until it is in view, then the graph, kept up to date."""

    def __init__(self, make, height: int, parent=None) -> None:
        """Intention: `make()` gives the graph when it is wanted; `height` is the room it will take, held now."""
        super().__init__(parent)
        self.make = make
        self.chart = None
        self.held = None
        self.drawn = None
        self.asked = False
        self.setMinimumHeight(height)
        self.inside = QVBoxLayout(self)
        self.inside.setContentsMargins(0, 0, 0, 0)

    def set(self, numbers) -> None:
        """Intention: the newest numbers kept; drawn now only when the graph is made and they are not what it shows."""
        self.held = numbers
        self._show()

    def paintEvent(self, event) -> None:
        """Intention: the first time this place is painted it is in view - the graph is asked for once, after the
        painting is over (a widget is not added while its parent paints)."""
        super().paintEvent(event)
        if self.chart is None and not self.asked:
            self.asked = True
            QTimer.singleShot(0, self._made)

    def _made(self) -> None:
        """Intention: the graph made, put in its place, and handed what was kept for it."""
        self.chart = self.make()
        self.inside.addWidget(self.chart)
        self._show()

    def _show(self) -> None:
        """Intention: the graph drawn from the kept numbers, unless it shows them already."""
        if self.chart is not None and self.held is not None and self.held != self.drawn:
            self.chart.set(self.held)
            self.drawn = self.held
