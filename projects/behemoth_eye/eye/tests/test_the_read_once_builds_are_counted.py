# WARP3/projects/behemoth_eye/eye/tests/test_the_read_once_builds_are_counted.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_the_read_once_builds_are_counted.py
#  Used by   : pytest, CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/eye/sides_read_once.py (SidesOnce, tally, ReadOnceTally);
#              warp2/work/side/dehydrated_lessons.py (teach_while_the_turn_lasts).
#  Description: BUILD_LOG 2725 - every SidesOnce adds to one process tally (built, handed, not kept, let go, for
#    whole sides, made rows and first reads), and a dehydrated-lessons turn says its own share as `read_once`, so a
#    lesson's seconds can be read beside how often its pieces were built (Muse 3228).
#  User intention (Andrew, 2026-10-02): "one would be enough" - and proof that it is.
# ============================================================================
"""That the work a SidesOnce saves is counted and a dehydrated-lessons turn says it."""
from __future__ import annotations

import numpy as np

from projects.behemoth_eye.eye import sides_read_once as once
from warp2.work.side.dehydrated_lessons import teach_while_the_turn_lasts


class Piece:
    """Intention: a stand-in piece; its id names it."""


def test_first_reads_built_once_and_handed_after_are_counted():
    """Intention: one piece read six times inside a span - one built, five handed - in the tally's difference."""
    before = once.tally()
    piece = Piece()
    with once.SidesOnce(room_bytes=10 ** 6):
        for _ in range(6):
            once.first_once(piece, lambda p: {"rows": np.zeros(4)})
    seen = once.ReadOnceTally.since(before, once.tally())
    assert seen["first"]["built"] == 1 and seen["first"]["handed"] == 5


def test_whole_sides_that_make_way_and_do_not_fit_are_counted():
    """Intention: a whole side filling the room is let go for a first read, and a side too big is not kept."""
    before = once.tally()
    a, b, c = Piece(), Piece(), Piece()
    with once.SidesOnce(room_bytes=1000):
        once.sides_once(a, False, "", lambda t, al, pr: {"s": np.zeros(100)})  # 800 bytes, kept
        once.first_once(b, lambda p: {"r": np.zeros(50)})  # 400 bytes: the side makes way
        once.sides_once(c, False, "", lambda t, al, pr: {"s": np.zeros(1000)})  # too big
    seen = once.ReadOnceTally.since(before, once.tally())
    assert seen["sides"] == {"built": 2, "handed": 0, "not_kept": 1, "let_go": 1}
    assert seen["first"]["built"] == 1


def test_a_dehydrated_turn_says_its_builds(monkeypatch):
    """Intention: the turn's receipt carries `read_once` with this turn's counts only (old code: no such key).
    Each lesson scores one held piece three times inside a span, as growth trials do."""
    from warp2.tags.structure import lessons
    piece = Piece()

    def teach(warp, rows, seconds=0.0, limit=1):
        """Intention: a stand-in lesson that reads the held piece's first read three times a lesson."""
        with once.open_here():
            for _ in range(3 * len(rows)):
                once.first_once(piece, lambda p: {"r": np.zeros(2)})
        return {"taught": len(rows), "right_before": 0.5, "right_after": 0.5}
    monkeypatch.setattr(lessons, "teach", teach)
    rows = [{"kind": "k", "last": at, "part": at, "way": "plain", "chances": [1.0]} for at in range(2)]
    said = teach_while_the_turn_lasts(object(), rows, 0.0)
    assert said["taught"] == 2
    assert said["read_once"]["first"]["built"] == 1
    assert said["read_once"]["first"]["handed"] == 5
