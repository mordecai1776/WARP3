# WARP2/projects/behemoth_eye/eye/errors/tests/test_new_errors.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/errors/tests/test_new_errors.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/errors/new_errors.py, error_concept.py, lesson_well.py,
#              unexplained.py; numpy.
#  Description:
#    A suspect gets its own pair that learns what a known pair leaves; a
#    real photo through the pairs gives leftovers without a truth (pairs
#    apart, halves against the photo); a group that is two errors is split
#    in two, and one that is one error is not.
#  User intention (Andrew, 2026-10-26): "Now is there a system to determine
#    new kinds of error yet?"; "yes but keep them out until we get the
#    system a bit more trained". BUILD_LOG 728.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from behemoth_eye.eye.errors.error_concept import ErrorConcept  # noqa: E402
from behemoth_eye.eye.errors.lesson_well import LessonWell, Place  # noqa: E402
from behemoth_eye.eye.errors.new_errors import RealityCheck, SplittingSuspects, SuspectConcept  # noqa: E402
from behemoth_eye.eye.errors.unexplained import SEEN, Suspects  # noqa: E402


def _picture(high=24, wide=32, seed=0):
    """Intention: rings and ramps, a little different for each seed."""
    yy, xx = np.mgrid[0:high, 0:wide] / np.array([high, wide])[:, None, None]
    rings = 0.5 + 0.4 * np.sin((14.0 + seed) * np.hypot(yy - 0.5, xx - 0.5))
    return np.stack([rings, 0.2 + 0.6 * yy, 0.2 + 0.6 * xx])


def test_a_suspect_gets_its_own_pair_that_learns_what_a_known_pair_leaves():
    """Intention: its lesson's shown is the known pair's corrected picture; its own pair, named for it, is taught and kept."""
    known = ErrorConcept(device="cpu")
    lesson = LessonWell().lesson(Place(strength=3), _picture(), "f0")
    suspect = SuspectConcept(1, "lens bending", device="cpu")
    made = suspect.lesson_from(known, lesson)
    corrected = known.correct(lesson.shown, 24, 32)
    assert np.allclose(made.shown, corrected) and np.allclose(made.error, corrected - lesson.truth)
    assert suspect.concept.pair.name == "error:suspect 1" and made.kind == "suspect 1"
    said = suspect.teach(known, lesson, most=256)
    assert said["lessons"] == 1
    again = SuspectConcept.restore(suspect.kept(), device="cpu")
    assert again.name == "suspect 1" and again.known_kind == "lens bending" and again.concept.lessons == 1


def test_a_real_photo_gives_leftovers_without_a_truth():
    """Intention: two pairs born answering nought agree (nothing apart); once one is taught they come apart; leftovers reach the suspects."""
    first, second = ErrorConcept("lens bending", device="cpu"), ErrorConcept("vignetting", device="cpu")
    photo = _picture(seed=3)
    check = RealityCheck({"lens bending": first, "vignetting": second})
    assert check.look(photo)["positives_apart"] < 1e-6
    well = LessonWell()
    for i in range(5):
        first.teach(well.lesson(Place(strength=3), _picture(seed=i), f"f{i}"), most=512, seed=i)
    seen = check.look(photo)
    assert seen["positives_apart"] > 0 and set(seen["halves"]) == {"lens bending", "vignetting"}
    suspects = Suspects()
    check.offer(suspects, photo, "photo 1")
    assert sum(g["seen"] for g in suspects.groups) == 3, "pairs apart, and each pair's halves"


def test_a_group_that_is_two_errors_is_split_and_one_that_is_one_is_not():
    """Intention: two kinds of leftover alike enough to join one group (cosine 0.93) split in two; one kind with a little noise stays one."""
    rng = np.random.default_rng(0)
    a = np.array([1.0, 0.0, 0, 0, 0, 0, 0, 0, 0])
    b = np.array([0.93, 0.3676, 0, 0, 0, 0, 0, 0, 0])
    two = SplittingSuspects()
    for i in range(SEEN + 10):
        two.offer({"size": 0.01, "signature": list(a)}, "lens bending", f"a{i}")
        two.offer({"size": 0.02, "signature": list(b)}, "lens bending", f"b{i}")
    assert len(two.groups) == 1
    assert two.split() == 1 and len(two.groups) == 2 and sorted(g["seen"] for g in two.groups) == [SEEN + 10, SEEN + 10]
    one = SplittingSuspects()
    for i in range(2 * SEEN):
        one.offer({"size": 0.01, "signature": list(a + rng.normal(0, 0.003, 9))}, "lens bending", f"n{i}")
    assert one.split() == 0 and len(one.groups) == 1
