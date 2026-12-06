# WARP3/warp2/tags/structure/tests/test_the_dehydrated_lessons_fit_their_turn.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/structure/tests/test_the_dehydrated_lessons_fit_their_turn.py
#  Used by   : CHECK_FIXES.bat; run_tests.py.
#  Uses      : warp2/work/side/dehydrated_lessons.py (teach_while_the_turn_lasts, evenly_first, TaughtSoFar);
#              warp2/tags/structure/lessons.py (its `teach`, stood in for by a slow one - BUILD_LOG 2728).
#  Description:
#    That one turn of the dehydrated lessons stays inside its turn: taught in chunks sized by what a lesson was
#    measured to cost, starting at one lesson, and no chunk begun once the time is gone - and that whatever part
#    of the lessons a cut-short turn reaches is spread evenly across the segment.
#    Seen 2026-12-03: a turn of 436 s ran 63 minutes and held 17.7 GB, handed a whole segment's lessons at once.
#  User intention (Andrew, 2026-12-01 04:37): "have the eye training on the dehydrated form" - and his rule that
#    work sizes itself to the room and time it has (BUILD_LOG 2301), no number chosen for it. BUILD_LOG 2567.
# ============================================================================
"""That the dehydrated lessons are taught in chunks that fit the turn."""
from __future__ import annotations

import time

import pytest

from warp2.tags.structure import lessons
from warp2.work.side.dehydrated_lessons import TaughtSoFar, evenly_first, teach_while_the_turn_lasts


class SlowEye:
    """Intention: an Eye whose every lesson costs a measured slice of time, as the real one's pieces do."""

    class Concepts:
        """Intention: the parts the Eye knows of."""

        def __init__(self) -> None:
            """Intention: none known yet."""
            self.pairs: dict = {}

        def define(self, name, what_it_is, where_from) -> None:
            """Intention: a part made."""
            self.pairs[f"warp:{name}"] = (what_it_is, where_from)

    def __init__(self, each: float) -> None:
        """Intention: `each` seconds a lesson; every chunk it was handed is kept."""
        self.concepts, self.each, self.sets = self.Concepts(), float(each), []

    def named(self, name) -> str:
        """Intention: the Eye's own name for a part."""
        return f"warp:{name}"

    def taught(self, rows) -> dict:
        """Intention: the chunk taken, at its cost in time."""
        self.sets.append(list(rows))
        time.sleep(self.each * len(rows))
        return {"taught": len(rows), "right_before": 0.5 + len(self.sets) / 100.0,
                "right_after": 0.6 + len(self.sets) / 100.0}


class SlowWarp:
    """Intention: the warp's door to a slow Eye."""

    def __init__(self, each: float) -> None:
        """Intention: a slow Eye and nothing else."""
        self.eye = SlowEye(each)

    def piece(self, array, modality):
        """Intention: the piece as it came."""
        return (modality, array)


@pytest.fixture(autouse=True)
def slow_teaching(monkeypatch):
    """Intention (BUILD_LOG 2728): what is checked here is how the turn cuts its lessons into chunks, so
    lessons.teach - since 2697 whole looks by the real Eye's heads - is stood in for by the slow Eye's own
    measured cost a lesson. The turn calls it as `lessons.teach`, so the stand-in is what it reaches."""
    monkeypatch.setattr(lessons, "teach", lambda warp, rows, seconds=0.0, limit=1: warp.eye.taught(rows))


def rows(count: int) -> list:
    """Intention: `count` lessons, each saying where in the segment it stood."""
    return [{"kind": "k", "last": at, "part": at, "way": "plain", "chances": [1.0]} for at in range(count)]


def test_a_turn_does_not_take_every_lesson_at_once_and_stops_with_its_time():
    """Intention: 400 lessons at 10 ms each is 4 s; a turn of 0.5 s teaches some, starts with one lesson, and
    ends near its time - not after all 400, which is what handing them all to the Eye at once did."""
    warp = SlowWarp(0.01)
    began = time.monotonic()
    said = teach_while_the_turn_lasts(warp, rows(400), 0.5)
    spent = time.monotonic() - began
    assert len(warp.eye.sets[0]) == 1
    assert 1 <= said["taught"] < 400
    assert spent < 1.5
    assert said["offered"] == 400 and said["chunks"] == len(warp.eye.sets)
    assert said["right_before"] == 0.51 and said["right_after"] == 0.6 + len(warp.eye.sets) / 100.0


def test_with_time_enough_every_lesson_is_taught():
    """Intention: nothing is capped by a number - a turn with time for them all teaches them all."""
    warp = SlowWarp(0.0)
    said = teach_while_the_turn_lasts(warp, rows(50), 30.0)
    assert said["taught"] == 50
    assert sum(len(each) for each in warp.eye.sets) == 50


def test_a_cut_short_turn_still_reaches_across_the_whole_segment():
    """Intention: any beginning of the order is an even spread, so a turn cut short is not the cold start."""
    order = evenly_first(list(range(16)))
    assert sorted(order) == list(range(16))
    assert order[:4] == [0, 8, 4, 12]
    assert max(order[:2]) >= 8


def test_the_next_chunk_is_what_the_room_holds_when_a_lesson_took_memory():
    """Intention: the room bounds a chunk as the time does, by a lesson's measured cost."""
    so_far = TaughtSoFar()
    assert so_far.how_many_fit(100.0, 10 ** 9) == 1
    so_far.add({"taught": 2}, 2, 0.2, 2000)
    assert so_far.how_many_fit(100.0, None) == 1000
    assert so_far.how_many_fit(100.0, 10_000) == 10
