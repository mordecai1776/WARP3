# WARP3/warp2/app/tests/test_a_graph_is_made_when_it_is_seen.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/app/tests/test_a_graph_is_made_when_it_is_seen.py
#  Used by   : pytest (RUN_TESTS.bat, CHECK_FIXES.bat).
#  Uses      : warp2/app/parts/seen_chart.py (with PySide6 drawing off screen).
#  Description:
#    A graph's place makes no graph until it is painted, makes it once when it is, hands it what was kept for
#    it, and draws it again only when its numbers changed.
#  User intention (Andrew, 2026-12-15 12:57): "the did it improve tab is now to slow to even load properly".
# ============================================================================
from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")


class Drawn:
    """Intention: a stand-in graph that counts how often it was made and what it was handed."""

    made = 0

    def __new__(cls):
        """Intention: a plain widget that remembers every `set`."""
        from PySide6.QtWidgets import QWidget
        Drawn.made += 1
        widget = QWidget()
        widget.sets = []
        widget.set = widget.sets.append
        return widget


@pytest.fixture(scope="module")
def app():
    """Intention: one Qt application for these tests."""
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def test_no_graph_is_made_until_its_place_is_seen(app):
    """Intention: handed numbers while out of sight, the place keeps them and makes nothing."""
    from warp2.app.parts.seen_chart import SeenChart
    Drawn.made = 0
    place = SeenChart(Drawn, 50)
    place.set([1, 2])
    app.processEvents()
    assert place.chart is None and Drawn.made == 0 and place.held == [1, 2]


def test_a_seen_place_makes_its_graph_once_and_draws_only_a_change(app):
    """Intention: painted (twice, as a window does), the graph is made once with the kept numbers; the same numbers
    again draw nothing; new numbers draw."""
    from warp2.app.parts.seen_chart import SeenChart
    Drawn.made = 0
    place = SeenChart(Drawn, 50)
    place.set([1, 2])
    from PySide6.QtGui import QPaintEvent
    place.paintEvent(QPaintEvent(place.rect()))
    place.paintEvent(QPaintEvent(place.rect()))
    app.processEvents()
    assert Drawn.made == 1 and place.chart.sets == [[1, 2]]
    place.set([1, 2])
    place.paintEvent(QPaintEvent(place.rect()))
    app.processEvents()
    assert Drawn.made == 1 and place.chart.sets == [[1, 2]]
    place.set([1, 2, 3])
    assert place.chart.sets == [[1, 2], [1, 2, 3]]
