# WARP3/projects/behemoth_eye/eye/errors/tests/test_error_concept.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/errors/tests/test_error_concept.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/errors/error_concept.py, eye/errors/lens_bending.py,
#              eye/errors/lesson_well.py, eye/ladder/flower.py; numpy.
#  Description:
#    The lens-bending error concept: the exact origin makes the true picture
#    back from the bent one; the concept, taught lessons from the well, ends
#    nearer the truth than what it was shown (its positive); it reads through
#    the flower of life, not a grid; it comes back as it was when kept; a
#    lesson shown smaller is still made back at the truth's own size.
#  User intention (Andrew, 2026-10-26): "each one of those areas of error is a
#    concept ... the positive should be the correct image, perfect, and the
#    other one, negative, should be a point of origin". BUILD_LOG 708.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from behemoth_eye.eye.errors.error_concept import ErrorConcept, FlowerReader, Origin, made_back  # noqa: E402
from behemoth_eye.eye.errors.lens_bending import Bender  # noqa: E402
from behemoth_eye.eye.errors.lesson_well import LessonWell, Place  # noqa: E402
from behemoth_eye.eye.ladder.flower import offsets  # noqa: E402

# Intention: lessons for the point of origin to move clearly (measured: it moves slowly while the pair is one node).
LESSONS_TO_MOVE = 150


def _picture(high, wide, turn=0):
    """Intention: a smooth picture with rings, so a bend shows; `turn` makes another frame."""
    yy, xx = np.mgrid[0:high, 0:wide] / np.array([high, wide])[:, None, None]
    rings = 0.5 + 0.5 * np.sin((14.0 + turn) * np.hypot(yy - 0.5, xx - 0.5))
    return np.stack([rings, yy, xx])


def test_the_exact_origin_makes_the_true_picture_back_both_ways():
    """Intention: for barrel and pincushion, reading the bent picture at the exact origin gives the truth back, far nearer than the bent one.

    Measured inside the border: a barrel bend pulls the truth's outer ring out
    of the picture altogether, so nothing can bring that ring back.
    """
    true = _picture(48, 64)
    for k in (-0.2, 0.2):
        bent = Bender().bent(true, k).bent
        back = made_back(bent, Origin(k).field(48, 64))
        inside = (slice(None), slice(8, -8), slice(8, -8))
        assert np.abs(back - true)[inside].mean() < 0.1 * np.abs(bent - true)[inside].mean()


def test_taught_from_the_well_it_ends_nearer_the_truth_than_what_it_was_shown():
    """Intention: the positive — after lessons, its corrected picture of a frame is nearer the truth than the bent picture it was shown.

    (BUILD_LOG 714: the positive now learns the picture from the picture,
    born at one node; it beats the shown picture once it has grown, near 600
    lessons, so it gets 900 — the check itself is the same.)
    """
    # (BUILD_LOG 723: strongest first now, so lens bending 0.2 is place 3 — the same lesson as before.)
    concept, well, place = ErrorConcept(device="cpu"), LessonWell(), Place(strength=3)
    first = None
    for i in range(900):
        said = concept.teach(well.lesson(place, _picture(48, 64, i % 5), f"f{i % 5}"), most=2048, seed=i)
        first = first or said
    last = concept.teach(well.lesson(place, _picture(48, 64, 2), "f2"), most=2048, seed=99)
    assert last["off_corrected"] < last["off_shown"] and last["off_corrected"] < first["off_corrected"]
    assert concept.lessons == 901 and concept.pair.normal.batches == 901 and concept.pair.inverse.batches == 901


def test_the_positive_learns_the_true_picture_and_the_negative_the_error():
    """Intention (Andrew: "the positive should be the correct image ... the other one, negative, should be a point of origin"; BUILD_LOG 714).

    After lessons on several kinds, the negative is nearer the true error
    than it was, and positive + negative stays nearer what was shown than
    the shown picture is to the truth. (BUILD_LOG 715: both are born
    answering nought, so positive + negative starts exactly at what was
    shown; it can only be held near it, not brought nearer.)
    """
    from behemoth_eye.eye.errors.lesson_well import Steps
    well = LessonWell(Steps(kinds=("vignetting",)))
    concept = ErrorConcept("vignetting", device="cpu")
    first = concept.teach(well.lesson(Place(strength=1), _picture(32, 40, 0), "f0"), most=1024, seed=0)
    for i in range(1, 60):
        last = concept.teach(well.lesson(Place(strength=1), _picture(32, 40, i % 5), f"f{i % 5}"), most=1024, seed=i)
    assert last["off_error"] < first["off_error"] and first["off_split"] == 0.0 and last["off_split"] < last["off_shown"]
    assert {"off_shown", "off_corrected", "off_error", "off_split", "leftover"} <= set(last)


def test_each_kind_has_its_own_pair_and_an_older_design_is_told_apart():
    """Intention: the pair is named for its kind; a concept kept the old way (the origin field) is not read as this one."""
    assert ErrorConcept("compression", device="cpu").pair.name == "error:compression"
    assert ErrorConcept.same_design(ErrorConcept(device="cpu").kept())
    assert not ErrorConcept.same_design({"kind": "lens bending", "lessons": 3, "pair": {}})


def test_it_reads_through_the_flower_not_a_grid():
    """Intention (muse-477, muse-552): each pixel's points are the three-flower points, not a square of whole steps."""
    reader = FlowerReader()
    # (BUILD_LOG 732: the pixel itself first, then the flower's points.)
    assert np.allclose(reader.points[0], [0.0, 0.0]) and np.allclose(reader.points[1:], offsets((5, 5), 0.0))
    assert not np.allclose(reader.points, np.round(reader.points))


def test_the_negative_learns_where_the_pixels_came_from():
    """Intention (Andrew: "negative, should be a point of origin"; BUILD_LOG 732): taught a strong barrel bend, the
    negative's point of origin moves off nought and the corrected picture comes nearer the truth than what was shown
    (the way each step points is checked in test_origin_step.py); both pairs are kept and come back."""
    concept, well = ErrorConcept(device="cpu"), LessonWell()
    first = None
    for i in range(LESSONS_TO_MOVE):
        said = concept.teach(well.lesson(Place(strength=0), _blobs(48, 64, i % 7), f"f{i % 7}"), most=1024, seed=i)
        first = first or said
    big = np.zeros((3, 48, 64))
    assert np.abs(concept.moved(big, np.array([[12.0, 14.0]]))).max() > 0.05
    assert said["off_corrected"] < said["off_shown"]
    again = ErrorConcept.restore(concept.kept(), device="cpu")
    assert np.allclose(again.moved(big, np.array([[12.0, 14.0]])), concept.moved(big, np.array([[12.0, 14.0]])))
    assert again.origin.name == "error:lens bending:origin" and again.pair.name == "error:lens bending"


def _blobs(high, wide, turn):
    """Intention: soft coloured blobs at random places — nothing repeats, so a moved part is never mistaken for its neighbour."""
    rng = np.random.default_rng(turn)
    yy, xx = np.mgrid[0:high, 0:wide].astype(np.float64)
    out = np.zeros((3, high, wide))
    for _ in range(25):
        cy, cx, size = rng.uniform(0, high), rng.uniform(0, wide), rng.uniform(2, 6)
        out += rng.uniform(-0.3, 0.3, 3)[:, None, None] * np.exp(-((yy - cy) ** 2 + (xx - cx) ** 2) / (2 * size * size))
    return np.clip(0.5 + out, 0.0, 1.0)


def test_kept_it_comes_back_the_same():
    """Intention: kept, never thrown away — restored, it makes the same picture back and keeps its lesson count."""
    concept, well = ErrorConcept(device="cpu"), LessonWell()
    lesson = well.lesson(Place(strength=3), _picture(24, 32), "f0")
    concept.teach(lesson, most=512)
    again = ErrorConcept.restore(concept.kept(), device="cpu")
    assert again.lessons == 1
    assert np.allclose(again.correct(lesson.shown, 24, 32), concept.correct(lesson.shown, 24, 32))


def test_a_lesson_shown_smaller_is_made_back_at_the_truths_own_size():
    """Intention: shown at half size, the corrected picture is the truth's full size."""
    concept, well = ErrorConcept(device="cpu"), LessonWell()
    lesson = well.lesson(Place(size=1), _picture(32, 48), "f0")
    assert lesson.shown.shape[1:] == (16, 24)
    said = concept.teach(lesson, most=256)
    assert said["smaller_by"] == 2 and concept.correct(lesson.shown, 32, 48).shape == (3, 32, 48)


def test_a_newborn_concept_gives_back_what_was_shown_and_says_no_error():
    """Intention (BUILD_LOG 715): before any lesson the positive is exactly what was shown and the negative is nought — never worse than doing nothing."""
    concept = ErrorConcept(device="cpu")
    shown = np.random.default_rng(3).random((3, 24, 32))
    assert np.abs(concept.positive(shown) - shown).max() < 1e-6
    assert np.abs(concept.negative(shown)).max() < 1e-6


def test_a_newborn_concept_still_learns_from_its_first_lessons():
    """Intention (BUILD_LOG 715): answering nought at birth does not stop it learning — a few lessons move the positive's answer."""
    concept = ErrorConcept(device="cpu")
    well, place = LessonWell(), Place()
    truth = np.random.default_rng(4).random((3, 24, 32))
    for frame in range(3):
        concept.teach(well.lesson(place, truth, f"f{frame}"), most=512, seed=frame)
    assert np.abs(concept.negative(truth)).max() > 0.0


def test_a_big_lesson_is_measured_on_an_even_grid_that_agrees_with_the_whole_picture(monkeypatch):
    """Intention (Andrew: "sure do so"; BUILD_LOG 789): a picture bigger than MEASURE pixels is measured on an even grid of at
    most MEASURE pixels, and what it says is close to measuring every pixel; a small picture is measured whole."""
    from behemoth_eye.eye.errors import error_concept
    from behemoth_eye.eye.errors.lesson_well import to_size
    monkeypatch.setattr(error_concept, "MEASURE", 400)
    concept, well = ErrorConcept(device="cpu"), LessonWell()
    lesson = well.lesson(Place(strength=3), _blobs(48, 64, 1), "f0")
    said = concept.teach(lesson, most=256, seed=0)
    whole_shown = float(np.abs(to_size(lesson.shown, 48, 64) - lesson.truth).mean())
    assert said["measured"] <= 400 and abs(said["off_shown"] - whole_shown) < 0.2 * whole_shown
    monkeypatch.setattr(error_concept, "MEASURE", 10 ** 9)
    assert concept.teach(lesson, most=256, seed=1)["measured"] == 48 * 64
