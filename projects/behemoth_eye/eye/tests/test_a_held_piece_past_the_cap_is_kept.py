# WARP3/projects/behemoth_eye/eye/tests/test_a_held_piece_past_the_cap_is_kept.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_held_piece_past_the_cap_is_kept.py
#  Used by   : run_tests.py, CHECK_FIXES.bat.
#  Uses      : eye/eye.py (Eye.hold, HELD_PIECES), eye/held_retired.py, eye/heads (Taken, Shape, Metadata); numpy.
#  Description:
#    A concept's held set measures on its newest HELD_PIECES pieces. On the old code the piece pushed out by the
#    33rd was dropped - never trained on, never measured, never stored. Now it is kept: moved to the Eye's
#    retired_held, written compressed to held_retired.book at the save, and read back the same. The held set still
#    holds only the newest HELD_PIECES, so the measure is unchanged.
#  User intention (Andrew, muse-503/510): "Everything should be kept." "A compact version is fine."
# ============================================================================
"""A held piece pushed past the cap is kept, not dropped."""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import numpy as np

from projects.behemoth_eye.eye.eye import HELD_PIECES, Eye
from projects.behemoth_eye.eye.heads import Metadata, Shape, Taken


def _eye():
    """Intention: just what Eye.hold reads - the held set and the name lookup - without building a whole Eye."""
    return SimpleNamespace(held={}, named=lambda name: name)


def _piece(i: int) -> Taken:
    """Intention: a small held piece whose data tells which one it is."""
    return Taken("web", Shape(1, False, ()), np.full(4, float(i), dtype=np.float32), Metadata("web"))


def _hold_past_the_cap(eye, extra: int) -> None:
    """Intention: hold the cap's worth of pieces and `extra` more on one concept, through the Eye's own hold."""
    for i in range(HELD_PIECES + extra):
        Eye.hold(eye, "c", _piece(i), i % 2 == 0)


def test_the_oldest_piece_is_kept_in_memory_not_dropped():
    """Intention: the 33rd held piece moves the oldest into retired_held; the held set keeps the newest 32."""
    eye = _eye()
    _hold_past_the_cap(eye, 3)
    assert len(eye.held["c"]) == HELD_PIECES
    kept = getattr(eye, "retired_held", {}).get("c", [])
    assert [float(t.data[0]) for t, _ in kept] == [0.0, 1.0, 2.0]
    assert float(eye.held["c"][0][0].data[0]) == 3.0


def test_the_kept_pieces_are_written_and_read_back(tmp_path: Path):
    """Intention: the save writes the kept pieces to the book, lets go of them in memory, and reads them back the same."""
    from projects.behemoth_eye.eye.held_retired import HeldRetired
    eye = _eye()
    _hold_past_the_cap(eye, 3)
    book = HeldRetired(tmp_path)
    assert book.keep(eye) == 3
    assert eye.retired_held == {}
    back = list(book.read())
    assert [(name, float(t.data[0]), is_it) for name, (t, is_it) in back] == [("c", 0.0, True), ("c", 1.0, False),
                                                                             ("c", 2.0, True)]
    assert book.counts() == {"c": 3}
    _hold_past_the_cap(eye, 1)
    assert book.keep(eye) == HELD_PIECES + 1
    assert book.counts() == {"c": HELD_PIECES + 4}


def test_a_failed_write_keeps_the_pieces_for_the_next_save(tmp_path: Path):
    """Intention: a write that cannot happen drops nothing: the pieces wait in memory for the next save."""
    from projects.behemoth_eye.eye.held_retired import HeldRetired
    eye = _eye()
    _hold_past_the_cap(eye, 2)
    assert HeldRetired(tmp_path / "missing").keep_safely(eye) == 0
    assert len(eye.retired_held["c"]) == 2
    assert (tmp_path / "missing").exists() is False
