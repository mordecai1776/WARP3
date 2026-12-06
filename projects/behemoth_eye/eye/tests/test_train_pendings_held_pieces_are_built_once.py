# WARP3/projects/behemoth_eye/eye/tests/test_train_pendings_held_pieces_are_built_once.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_train_pendings_held_pieces_are_built_once.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/warp_eye.py (WarpEye.train_pending), eye/sides_read_once.py (sides_once) - a stand-in for the
#              WarpEye's training body, so no Eye, KG or torch work is done.
#  Description:
#    train_eye's turn (2026-12-06 01:00-01:40 UTC, 2,434 s) sat 9 of 16 stack samples in see -> growth trial ->
#    score -> readings -> sides_of, building every held piece's sides again for each trial's score: train_pending
#    looked at its pieces with no SidesOnce open (BUILD_LOG 2706 opened one only in the lesson look). Now the whole
#    training runs inside one, so each held piece is built once. BUILD_LOG 2709.
#  User intention (Andrew, 2026-10-02): "one would be enough"; "long waits for a possible failure are not
#    acceptable".
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from projects.behemoth_eye.eye import sides_read_once  # noqa: E402
from projects.behemoth_eye.eye.warp_eye import WarpEye  # noqa: E402


class _Piece:
    """Intention: a stand-in held piece; only its identity matters."""


class _Training:
    """Intention: a stand-in for train_pending's body - each part's looks score the same held pieces many times."""

    def __init__(self, held: list, scores: int) -> None:
        """Intention: the held pieces, how many scores the training makes, and how many sides were built."""
        self.held, self.scores, self.built, self.asked = held, scores, 0, None

    def _build(self, taken, alongside, prefix):
        """Intention: a piece's sides, counted."""
        self.built += 1
        return {"data": taken}

    def _train_pending(self, made=1, limit=0, seconds=0.0, skip=()):
        """Intention: scores every held piece `scores` times, as growth trials do, and says what it was asked."""
        self.asked = (made, limit, seconds, tuple(skip))
        for _ in range(self.scores):
            for piece in self.held:
                sides_read_once.sides_once(piece, False, "", self._build)
        return ["done"]


def test_training_builds_each_held_piece_once():
    """Intention: 3 held pieces scored 50 times in one training are built 3 times, not 150 (old code: 150)."""
    body = _Training([_Piece() for _ in range(3)], scores=50)
    assert WarpEye.train_pending(body, made=1, limit=1, seconds=2.5) == ["done"]
    assert body.built == 3
    assert body.asked == (1, 1, 2.5, ())


def test_nothing_is_kept_after_the_training():
    """Intention: the span is closed when the training ends, so nothing is held past it."""
    body = _Training([_Piece()], scores=2)
    WarpEye.train_pending(body)
    assert sides_read_once._OPEN == []


def test_an_open_span_is_used_not_replaced():
    """Intention: inside a span already open (a picture lesson), the training uses that one."""
    piece = _Piece()
    body = _Training([piece], scores=4)
    with sides_read_once.SidesOnce(room_bytes=10 ** 9) as outer:
        sides_read_once.sides_once(piece, False, "", body._build)
        WarpEye.train_pending(body)
        assert outer.handed == 4
    assert body.built == 1
