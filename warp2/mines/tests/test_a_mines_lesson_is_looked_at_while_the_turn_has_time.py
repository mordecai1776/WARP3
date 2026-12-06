# WARP3/warp2/mines/tests/test_a_mines_lesson_is_looked_at_while_the_turn_has_time.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/mines/tests/test_a_mines_lesson_is_looked_at_while_the_turn_has_time.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/mines/lessons.py (teach, where_it_got_to, lesson_fits, NAME, WON, LOST);
#              warp2/mines/compression/home.py (READINGS, mine_home); projects/behemoth_eye/eye/warp_eye.py (EyeBook).
#  Description:
#    A mines lesson is the Eye's own looks: each reading looked at with whether it won on it, so "won" and "lost" are
#    concepts of the Eye under the whole. A turn looks at readings while it has time - always the first - and only
#    those are marked taught; what it got through is what the next lesson is offered. A real fault in a look is
#    never hidden. (Replaces test_a_mines_lesson_that_does_not_fit_is_halved.py: there is no map to run out of time
#    any more, so nothing is halved.)
#  User intention (Andrew, 2026-11-29 15:19): "get a part of the eye learning on both of them to internalize their
#    results to the eye". (2026-12-05): "The eye works of of fucking concepts not god dam classes". BUILD_LOG 2707.
# ============================================================================
"""A mines lesson is looked at while the turn has time."""
import json
from pathlib import Path

import pytest

from warp2.mines import lessons
from warp2.mines.compression.home import READINGS, mine_home


def _readings(tmp_path: Path, count: int) -> tuple:
    """Intention: the compression mine's readings, alternately won and lost, as the mine writes them."""
    root, state = tmp_path, tmp_path / "state"
    (state / "control").mkdir(parents=True)
    with (mine_home(state) / READINGS).open("a", encoding="utf-8") as out:
        for at in range(count):
            out.write(json.dumps({"kind": "won" if at % 2 else "lost", "knob": "chunk_bytes", "best": 65536,
                                  "value": 1000 + at, "on": "a@1"}) + "\n")
    return root, state


def _warp(state: Path):
    """Intention: the Eye as it is set up."""
    from projects.behemoth_eye.eye.warp_eye import EyeBook
    return EyeBook(state, device="cpu").warp


def test_each_outcome_is_a_concept_of_the_eye_under_the_whole(tmp_path):
    """Intention: "won" and "lost" are the Eye's concepts; the whole is made once with what it is."""
    root, state = _readings(tmp_path, 2)
    warp = _warp(state)
    said = lessons.teach(warp, root, state, seconds=30.0)
    eye = warp.eye
    assert said["taught"] == 2 and said["won"] == 1 and said["lost"] == 1 and said["waiting"] == 0
    assert eye.concepts.pairs[eye.named(lessons.NAME)].definition == lessons.WHAT_IT_IS
    for outcome in (lessons.WON, lessons.LOST):
        assert eye.named(f"{lessons.NAME}: {outcome}") in eye.concepts.pairs
    assert said["right_before"] is not None and said["right_after"] is not None and isinstance(said["grew"], list)


def test_out_of_time_the_first_reading_is_taught_and_the_rest_wait(tmp_path):
    """Intention: a turn always teaches one; only what was looked at is marked taught; that is what is offered next."""
    root, state = _readings(tmp_path, 6)
    said = lessons.teach(_warp(state), root, state, seconds=1e-6)
    assert said["taught"] == 1 and said["waiting"] == 5
    assert lessons.where_it_got_to(state)["compression"] == 1 and lessons.lesson_fits(state) == 1


def test_a_lesson_got_through_whole_offers_twice_as_many_next(tmp_path):
    """Intention: what fits grows by measuring, never by a set number; the room (`most`) still caps it."""
    root, state = _readings(tmp_path, 6)
    warp = _warp(state)
    lessons.teach(warp, root, state, seconds=60.0, most=2)
    assert lessons.lesson_fits(state) == 4
    said = lessons.teach(warp, root, state, seconds=60.0, most=3)
    assert said["offered"] == 3


def test_a_real_fault_in_a_look_goes_on_up(tmp_path):
    """Intention: nothing is hidden - a fault in the Eye's look is raised and nothing is marked taught."""
    root, state = _readings(tmp_path, 2)
    warp = _warp(state)

    def broken(*_args, **_kw):
        """Intention: a look that fails for real."""
        raise ValueError("broken")
    warp.eye.see = broken
    with pytest.raises(ValueError):
        lessons.teach(warp, root, state, seconds=60.0)
    assert lessons.where_it_got_to(state)["compression"] == 0
