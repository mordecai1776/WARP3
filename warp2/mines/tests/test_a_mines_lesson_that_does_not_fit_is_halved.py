# WARP3/warp2/mines/tests/test_a_mines_lesson_that_does_not_fit_is_halved.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/mines/tests/
#              test_a_mines_lesson_that_does_not_fit_is_halved.py
#  Used by   : pytest (and CHECK_FIXES.bat).
#  Uses      : warp2/mines/lessons.py; warp2/mines/compression/home.py.
#  Description:
#    A MINES LESSON THAT DOES NOT FIT THE TURN IS HALVED, NOT LOST. Measured
#    2026-12-01 11:28 UTC: learn_from_the_mines handed the Eye 64 readings,
#    the turn's time ran out inside the first round's map, and the step ended
#    in an error - in two days it never taught once. Now the time running out
#    teaches nothing and marks nothing taught, the step ends well, and the
#    next lesson holds half as many; a lesson that fits and finishes may hold
#    twice as many next time. Any other fault still goes on up. The Eye is a
#    stand-in (its own training has its own tests and needs torch).
#  User intention (Andrew, 2026-11-29 15:19): "get a part of the eye learning
#    on both of them to internalize their results to the eye". BUILD_LOG 2485.
# ============================================================================
"""A mines lesson that runs out of time is halved and kept waiting, never lost."""
import json
from pathlib import Path

import pytest

from warp2.mines import lessons
from warp2.mines.compression.home import READINGS, mine_home


class TrainingBudgetExpired(TimeoutError):
    """Intention: the Eye's own "time ran out" (tensegrity/trainable.py), said by name as the Eye says it."""


class _Eye:
    """Intention: an Eye whose training runs out of time on any lesson larger than `fits` readings."""

    def __init__(self, fits: int, fault: Exception = None) -> None:
        self.concepts = self
        self.pairs: dict = {}
        self.fits, self.fault = fits, fault
        self.sizes: list = []

    def named(self, name: str) -> str:
        return str(name)

    def define(self, name: str, what: str, by: str) -> None:
        self.pairs[name] = object()

    def train_set(self, name, pieces, limit=0, seconds=0.0, **_):
        self.sizes.append(len(pieces))
        if self.fault is not None:
            raise self.fault
        if len(pieces) > self.fits:
            raise TrainingBudgetExpired("eye training budget exhausted; examples retained")
        return {"right_before": 0.5, "right_after": 0.75}


class _Warp:
    def __init__(self, eye) -> None:
        self.eye = eye

    def piece(self, web, head) -> dict:
        return {"web": web, "head": str(head)}


def _readings(tmp_path: Path, count: int) -> tuple:
    root, state = tmp_path, tmp_path / "state"
    (state / "control").mkdir(parents=True)
    with (mine_home(state) / READINGS).open("a", encoding="utf-8") as out:
        for at in range(count):
            out.write(json.dumps({"kind": "lost", "knob": "chunk_bytes", "best": 65536, "value": 1000 + at,
                                  "on": "a@1"}) + "\n")
    return root, state


def test_a_lesson_that_runs_out_of_time_teaches_nothing_and_ends_well(tmp_path):
    root, state = _readings(tmp_path, 16)
    said = lessons.teach(_Warp(_Eye(fits=3)), root, state, most=16)
    assert said["cut"] is True and said["taught"] == 0 and said["held"] == 16 and said["fits_next"] == 8
    assert lessons.where_it_got_to(state)["compression"] == 0       # nothing marked taught: the readings wait
    assert said["waiting"] == 16


def test_the_next_lessons_halve_until_one_fits_then_it_is_taught(tmp_path):
    root, state = _readings(tmp_path, 16)
    eye = _Eye(fits=3)
    warp = _Warp(eye)
    for _ in range(4):
        said = lessons.teach(warp, root, state, most=16)
        if not said.get("cut"):
            break
    assert eye.sizes == [16, 8, 4, 2]
    assert said["taught"] == 2 and lessons.where_it_got_to(state)["compression"] == 2


def test_a_lesson_that_fits_lets_the_next_hold_twice_as_many_up_to_the_room(tmp_path):
    root, state = _readings(tmp_path, 40)
    eye = _Eye(fits=100)
    warp = _Warp(eye)
    lessons._keep_fits(state, 4)
    lessons.teach(warp, root, state, most=10)
    lessons.teach(warp, root, state, most=10)
    lessons.teach(warp, root, state, most=10)
    assert eye.sizes == [4, 8, 10]                                     # doubled, then held by the room
    assert lessons.where_it_got_to(state)["compression"] == 22


def test_any_other_fault_still_goes_on_up(tmp_path):
    root, state = _readings(tmp_path, 4)
    with pytest.raises(ValueError):
        lessons.teach(_Warp(_Eye(fits=9, fault=ValueError("broken"))), root, state, most=4)
    assert lessons.lesson_fits(state) == 0
