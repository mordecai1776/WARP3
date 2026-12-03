# WARP3/warp2/app/tests/test_a_table_filled_again_touches_only_what_changed.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/app/tests/test_a_table_filled_again_touches_only_what_changed.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/app/parts/table.py (Table); PySide6 (off screen).
#  Description:
#    A table filled with the reading it already shows makes no cell; one changed cell changes one cell and
#    keeps the others as they were; rows coming or going still show the right words; the picked row stays
#    picked. Before BUILD_LOG 2553 every fill made every cell again - 313 s of the window's 416 s of freezes.
#  User intention (Andrew, 2026-12-02 22:52): "Let's have the window take first priority".
# ============================================================================
from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(scope="module")
def app():
    """Intention: one Qt application for the tests here."""
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _words(table) -> list:
    """Intention: what the table shows now, row by row."""
    return [[table.item(r, c).text() for c in range(table.columnCount())] for r in range(table.rowCount())]


def test_the_same_reading_makes_no_cell_and_one_change_makes_one(app):
    from warp2.app.parts.table import Table
    table = Table(["when", "what", "how"])
    rows = [("10:00", "index_tree", "ok"), ("10:01", "do_work", "ok"), ("10:02", "train_chat", "ok")]
    table.fill(rows)
    cells = [[table.item(r, c) for c in range(3)] for r in range(3)]
    table.fill(list(rows))
    assert [[table.item(r, c) for c in range(3)] for r in range(3)] == cells      # the very same cells
    changed = [rows[0], ("10:01", "do_work", "failed"), rows[2]]
    table.fill(changed, colours={(1, 2): "#FF0000"})
    assert _words(table) == [list(r) for r in changed]
    assert table.item(1, 2) is cells[1][2] and table.item(0, 0) is cells[0][0]   # written in place, not made again
    assert table.item(1, 2).foreground().color().name().lower() == "#ff0000"


def test_rows_coming_and_going_show_the_right_words_and_the_pick_stays(app):
    from warp2.app.parts.table import Table
    table = Table(["when", "what"])
    table.fill([("a", "one"), ("b", "two"), ("c", "three")])
    table.selectRow(1)
    assert table.picked() == "b"
    table.fill([("z", "new"), ("a", "one"), ("b", "two"), ("c", "three")])
    assert _words(table) == [["z", "new"], ["a", "one"], ["b", "two"], ["c", "three"]] and table.picked() == "b"
    table.fill([("b", "two")])
    assert _words(table) == [["b", "two"]] and table.picked() == "b"
    table.fill([])
    assert table.rowCount() == 0
