# WARP3/projects/behemoth_eye/eye/tests/test_the_held_pieces_are_kept_apart.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_the_held_pieces_are_kept_apart.py
#  Used by   : CHECK_FIXES.bat; pytest.
#  Uses      : eye/keeping.py (save, load, kept, APART), eye/held_apart.py
#              (HeldMark), eye/eye.py (Eye); numpy.
#  Description:
#    BUILD_LOG 2743: the Eye's held-back pieces (70 of its own file's 93 MB on
#    2026-12-06) are kept in their own small form beside the Eye's own file
#    and written only when they changed. These checks prove: the own file no
#    longer carries the pieces; they come back exactly after a load; a save
#    after a load that changed nothing does not write them again; a piece
#    held after the load is written by the next save and comes back; and a
#    save line names each part it wrote with its own seconds (Muse 3262).
#    On the old code the own file carried the pieces inline and there was no
#    "held" part, so these fail there.
#  User intention (Andrew, 2026-10-16): fix what is slow; a test that fails
#    on the old code and passes on the new. (2026-11-22) nothing thrown away.
# ============================================================================
"""The Eye's held-back pieces are kept apart from its own file and written only when they changed."""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))


def _piece(value: float):
    """Intention: one small held-back piece, made the way the Eye's own file gives one back."""
    from behemoth_eye.eye import keeping
    return keeping._piece_back({"modality": "web", "space": 2, "timed": False, "detail": [],
                                "data": np.full((1, 3, 3), value, dtype=np.float32),
                                "metadata": {"modality": "web", "shape": "2-D", "size": [1, 3, 3],
                                             "dtype": "float32"}})


def _eye_with_held():
    """Intention: a small Eye holding two pieces under one name, saved once, in a fresh folder."""
    from collections import deque
    from behemoth_eye.eye import Eye, keeping
    home = Path(tempfile.mkdtemp()) / "eye"
    home.mkdir()
    eye = Eye(slots=4, device="cpu")
    eye.held = {"pictures: a": deque([(_piece(1.0), True), (_piece(2.0), False)], maxlen=32)}
    keeping.save(eye, home / "eye.pt")
    return keeping, eye, home


def _held_writes(keeping, eye, home) -> int:
    """Intention: how many times a save keeps the held part, counted at the one place a part is kept."""
    seen, old = [], keeping.keep_beside_only

    def counting(target, value):
        """Intention: the held part named when it is kept, then kept as before."""
        if Path(target).name == keeping.APART["held"]:
            seen.append(1)
        return old(target, value)
    keeping.keep_beside_only = counting
    try:
        keeping.save(eye, home / "eye.pt")
    finally:
        keeping.keep_beside_only = old
    return len(seen)


def test_the_own_file_names_the_held_part_instead_of_carrying_it():
    """Intention: the Eye's own file (kept apart) points at the held part; an Eye kept whole still carries it."""
    keeping, eye, _home = _eye_with_held()
    assert keeping.kept(eye, apart=True)["held"] == {"apart_file": keeping.APART["held"]}
    assert len(keeping.kept(eye, apart=False)["held"]["pictures: a"]) == 2


def test_the_held_pieces_come_back_exactly():
    """Intention: nothing is lost - every piece, in order, with its flag and values."""
    keeping, _eye, home = _eye_with_held()
    again = keeping.load(home / "eye.pt", "cpu")
    back = list(again.held["pictures: a"])
    assert [inside for _, inside in back] == [True, False]
    assert [float(np.asarray(t.data).ravel()[0]) for t, _ in back] == [1.0, 2.0]


def test_a_save_after_a_load_that_changed_nothing_does_not_write_them():
    """Intention: a picture child's one save after its load does not rewrite pieces that did not change."""
    keeping, _eye, home = _eye_with_held()
    again = keeping.load(home / "eye.pt", "cpu")
    assert _held_writes(keeping, again, home) == 0


def test_a_piece_held_after_the_load_is_written_and_comes_back():
    """Intention: what changed is written - a new piece is in the next load."""
    keeping, _eye, home = _eye_with_held()
    again = keeping.load(home / "eye.pt", "cpu")
    again.held["pictures: a"].append((_piece(3.0), True))
    assert _held_writes(keeping, again, home) == 1
    third = keeping.load(home / "eye.pt", "cpu")
    assert [float(np.asarray(t.data).ravel()[0]) for t, _ in third.held["pictures: a"]] == [1.0, 2.0, 3.0]


def test_the_save_line_names_each_part_it_wrote():
    """Intention (Muse 3262): a slow part can be named - the held part's own write and read-back seconds."""
    keeping, eye, home = _eye_with_held()
    eye.held["pictures: a"].append((_piece(4.0), False))
    keeping.save(eye, home / "eye.pt")
    parts = eye.save_inside_last["apart_parts"]["held"]
    assert {"write", "read_back", "bytes"} <= set(parts)
