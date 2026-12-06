# WARP3/projects/behemoth_eye/eye/tests/test_a_looks_held_pieces_are_built_once.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_looks_held_pieces_are_built_once.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/lesson_look.py (LessonLook.look_at, LessonSet.look), eye/sides_read_once.py (sides_once,
#              open_here) - stand-ins for the Eye, no torch needed.
#  Description:
#    A look's growth trials score the held pieces before and after every change, and each score built every held
#    piece's sides again: a 37-minute picture turn (2026-12-06 00:13-00:50 UTC) sat 13 of 16 stack samples in
#    growth trial -> score -> sides_of -> Levels, teaching one window. A look now opens a SidesOnce (or uses the one
#    already open), so inside a look - and across a lesson's looks - a piece's sides are built once. BUILD_LOG 2706.
#  User intention (Andrew, 2026-10-02): "one would be enough"; "long waits for a possible failure are not
#    acceptable".
# ============================================================================
from __future__ import annotations

import sys
from contextlib import nullcontext
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from projects.behemoth_eye.eye import lesson_look, sides_read_once  # noqa: E402


class _Piece:
    """Intention: a stand-in piece; only its identity matters."""


class _Eye:
    """Intention: a stand-in Eye whose look scores the same held pieces many times, as growth trials do."""

    def __init__(self, held: list, trials: int) -> None:
        """Intention: the held pieces, how many trial scores a look makes, and how many sides were built."""
        self.held, self.trials, self.built = held, trials, 0
        self.concepts = type("C", (), {"pairs": {}})()

    def _build(self, taken, alongside, prefix):
        """Intention: a piece's sides, counted."""
        self.built += 1
        return {"data": taken}

    def named(self, label):
        """Intention: a label's concept name is the label."""
        return str(label)

    def within(self, _seconds):
        """Intention: no turn clock here."""
        return nullcontext()

    def see(self, taken, person_tags=(), quiet=False):
        """Intention: each trial scores every held piece twice (before and after), reading its sides."""
        for _ in range(self.trials):
            for piece in self.held:
                sides_read_once.sides_once(piece, False, "", self._build)
                sides_read_once.sides_once(piece, False, "", self._build)
        return type("Seen", (), {"made": []})()


class _Master:
    """Intention: a stand-in for the master's part of a look."""

    def __init__(self, _warp) -> None:
        """Intention: nothing held."""

    def check_next(self):
        """Intention: every row is a check row, so no label teaching is needed here."""
        return True

    def teach(self, seen, name):
        """Intention: nothing taught."""
        return False


def _warp(eye):
    """Intention: a stand-in WARP whose piece is a fresh piece."""
    return type("W", (), {"eye": eye, "piece": lambda self, *a, **k: _Piece()})()


def test_one_look_builds_each_held_piece_once(monkeypatch):
    """Intention: 3 held pieces scored 2 x 40 times in one look are built 3 times, not 240 (old code: 240)."""
    monkeypatch.setattr(lesson_look, "MasterTaught", _Master)
    eye = _Eye([_Piece() for _ in range(3)], trials=40)
    lesson_look.LessonLook(_warp(eye)).look_at(_Piece(), "cat")
    assert eye.built == 3
    assert sides_read_once._OPEN == []  # closed after the look, nothing kept


def test_a_lessons_looks_share_one_span(monkeypatch):
    """Intention: a lesson of 4 inputs builds the held pieces once for all 4 looks."""
    monkeypatch.setattr(lesson_look, "MasterTaught", _Master)
    monkeypatch.setattr(lesson_look.TurnLeft, "over", staticmethod(lambda: False))
    eye = _Eye([_Piece() for _ in range(3)], trials=5)
    warp = _warp(eye)
    warp.eye.heads = type("H", (), {"readers": {"pictures": object()}})()
    lesson_look.LessonSet(warp).look("pictures", [(1, "pictures")] * 4, "cat")
    assert eye.built == 3


def test_open_here_uses_the_one_already_open():
    """Intention: inside an open SidesOnce, open_here hands that one; with none open, a new one."""
    with sides_read_once.SidesOnce(room_bytes=10 ** 9) as outer:
        with sides_read_once.open_here() as inner:
            assert inner is outer
    with sides_read_once.open_here() as fresh:
        assert isinstance(fresh, sides_read_once.SidesOnce)
