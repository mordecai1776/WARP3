# WARP2/projects/behemoth_eye/eye/errors/tests/test_lesson_well.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/errors/tests/test_lesson_well.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/errors/lesson_well.py; numpy.
#  Description:
#    The well goes in order — kind, then size (own resolution first, then
#    smaller), then strength (faintest first, both ways) — and moves on only
#    when a step passed; every passed step is checked again; a lesson's
#    truth is always the frame at its own resolution while what is shown is
#    smaller by the step's size.
#  User intention (Andrew, 2026-10-26): "You could mine from that well." "In
#    order." "make adaptive enough to see the resolution of things below
#    that." BUILD_LOG 684.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from behemoth_eye.eye.errors.lesson_well import LessonWell, Place, Steps  # noqa: E402


def test_the_steps_go_strongest_first_both_ways_then_smaller_then_the_next_kind():
    """Intention: strength by strength, strongest first (barrel then pincushion; BUILD_LOG 723), then the next size, then the next kind."""
    steps = Steps(kinds=("lens bending", "next kind"), shown_at=(1, 2), strengths=(0.02, 0.1))
    place, seen = Place(), []
    while place is not None:
        seen.append(steps.at(place))
        place = steps.after(place)
    assert seen[:5] == [("lens bending", 1, -0.1), ("lens bending", 1, 0.1), ("lens bending", 1, -0.02),
                        ("lens bending", 1, 0.02), ("lens bending", 2, -0.1)]
    assert seen[8] == ("next kind", 1, -0.1) and len(seen) == 16


def test_the_well_covers_every_kind_each_with_its_own_strengths():
    """Intention (Andrew: "we need to cover all error types"; BUILD_LOG 714): all the kinds (thirty-three with the ways of
    scaling resolution, BUILD_LOG 821, of corruption, BUILD_LOG 822, and the light halo, BUILD_LOG 893), lens first, each
    its own strengths faintest first."""
    from behemoth_eye.eye.errors.makers import MAKERS
    steps = Steps()
    assert steps.kinds == tuple(m.name for m in MAKERS) and len(steps.kinds) == 33
    assert steps.at(Place()) == ("lens bending", 1, -0.35)
    assert steps.at(Place(kind=25)) == ("compression", 1, 95.0)
    for kind in steps.kinds:
        sizes = [abs(s) for s in steps.by_kind[kind]]
        assert sizes == sorted(sizes, reverse=True), (kind, "strongest first (BUILD_LOG 723)")
    truth = np.random.default_rng(1).random((3, 32, 48))
    for k in range(15):
        lesson = LessonWell(steps).lesson(Place(kind=k), truth, "f")
        assert lesson.kind == steps.kinds[k] and lesson.error.shape == (3, 32, 48)


def test_a_lesson_can_draw_its_strength_anywhere_between_the_steps():
    """Intention (Andrew: "Then lets correct it"; BUILD_LOG 783): between this step and the next fainter one of the same
    sign (nought after the faintest); the same frame draws the same; different frames differ; without it, the step's own."""
    steps, truth = Steps(), np.random.default_rng(2).random((3, 24, 32))
    well = LessonWell(steps)
    drawn = [well.lesson(Place(), truth, f"f{i}", between=True).strength for i in range(30)]
    assert all(-0.35 <= s <= -0.2 for s in drawn) and len(set(drawn)) > 20
    assert well.lesson(Place(), truth, "f3", between=True).strength == drawn[3]
    faintest = [well.lesson(Place(strength=9), truth, f"g{i}", between=True).strength for i in range(10)]
    assert all(0.0 <= s <= 0.02 for s in faintest)
    assert well.lesson(Place(), truth, "f3").strength == -0.35


def test_every_passed_step_is_checked_again():
    """Intention: after three passes, those three steps come back to be checked."""
    steps, well = Steps(), LessonWell()
    place = Place()
    for _ in range(3):
        place = steps.after(place)
    assert [(p.kind, p.size, p.strength) for p in well.recheck(place)] == [(0, 0, 0), (0, 0, 1), (0, 0, 2)]


def test_the_truth_is_the_frame_at_its_own_resolution_and_what_is_shown_is_smaller():
    """Intention: shown four times smaller; the truth is still the full frame, and the error is the bend at full size."""
    truth = np.random.default_rng(0).random((3, 64, 96))
    steps = Steps(shown_at=(1, 4))
    place = Place(size=1, strength=3)
    lesson = LessonWell(steps).lesson(place, truth, "frame a")
    assert lesson.shown.shape == (3, 16, 24) and lesson.truth.shape == (3, 64, 96)
    assert np.allclose(lesson.truth, truth) and lesson.error.shape == (3, 64, 96)
    # (BUILD_LOG 714: the error is what was shown, at the truth's size, minus the truth — every kind the same way.)
    from behemoth_eye.eye.errors.lesson_well import to_size
    assert np.allclose(lesson.error, to_size(lesson.shown, 64, 96) - truth)
    assert lesson.smaller_by == 4 and lesson.strength == steps.strengths[3] and lesson.kind == "lens bending"
