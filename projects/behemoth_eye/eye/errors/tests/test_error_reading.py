# WARP3/projects/behemoth_eye/eye/errors/tests/test_error_reading.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/errors/tests/test_error_reading.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/errors/error_concept.py, eye/errors/makers.py,
#              eye/errors/lesson_well.py; numpy, torch.
#  Description:
#    Each error concept has a reading pair that tells the error's own numbers
#    (for a lens: main bend, second bend, middle, tilt) from the whole picture;
#    it is taught each lesson's exact numbers and learns them; the origin pair
#    reads where the pixel is plus those numbers; each maker gives its exact
#    numbers; a concept of the older design keeps its colour pair.
#  User intention (Andrew, 2026-10-27): "it should be able to ... tell the
#    lense the camera the compression and any error and trace that back to
#    reality and have that fed into the concept pairs." BUILD_LOG 803.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from behemoth_eye.eye.errors.error_concept import CARRIES_FROM, ErrorConcept  # noqa: E402
from behemoth_eye.eye.errors.lesson_well import LessonWell, Place  # noqa: E402
from behemoth_eye.eye.errors.makers import BY_NAME, LensBending  # noqa: E402
from behemoth_eye.eye.errors.picture_reading import WIDTH  # noqa: E402


def _blobs(high, wide, turn):
    """Intention: soft coloured blobs at random places, a new picture each turn."""
    rng = np.random.default_rng(turn)
    yy, xx = np.mgrid[0:high, 0:wide].astype(np.float64)
    out = np.zeros((3, high, wide))
    for _ in range(40):
        cy, cx, size = rng.uniform(0, high), rng.uniform(0, wide), rng.uniform(1.5, 4)
        out += rng.uniform(-0.4, 0.4, 3)[:, None, None] * np.exp(-((yy - cy) ** 2 + (xx - cx) ** 2) / (2 * size * size))
    return np.clip(0.5 + out, 0.0, 1.0)


def test_every_maker_gives_its_exact_numbers_near_minus_one_to_one():
    """Intention: each kind's maker names its numbers and gives them for any strength, each within -1..1."""
    for name, maker in BY_NAME.items():
        for strength in maker.strengths:
            numbers = maker.parameters(strength)
            assert len(numbers) == len(maker.readings) >= 2, name
            assert all(-1.0 <= float(v) <= 1.0 for v in numbers), (name, strength, numbers)
    lens = LensBending()
    assert lens.readings[0] == "main bend" and len(lens.readings) == 6
    assert lens.parameters(-0.35)[0] < 0 < lens.parameters(0.35)[0]


def test_the_lens_is_made_from_the_same_numbers_it_reads_back():
    """Intention: the bend made at a strength is the bend of its own numbers, so the reading is the truth of how it was made."""
    lens = LensBending()
    k1, k2, cy, cx, p1, p2 = lens.lens(0.2)
    assert abs(k1 - 0.2) < 1e-9
    scaled = lens.parameters(0.2)
    assert np.allclose(np.array(scaled) * np.array([0.35, 0.7, 0.04, 0.04, 0.0525, 0.0525]), [k1, k2, cy, cx, p1, p2], atol=1e-6)


def test_each_concept_has_a_reading_pair_and_the_origin_reads_it_too():
    """Intention: the reading pair reads the whole picture and names the kind's numbers; the origin pair reads place plus those."""
    concept = ErrorConcept(device="cpu")
    assert concept.reading.name == "error:lens bending:reading"
    assert list(concept.reading.classes) == list(LensBending.readings)
    assert concept.reading.normal.width == WIDTH
    assert concept.origin.normal.width == 3 + len(LensBending.readings)
    assert concept.read_numbers(np.zeros((3, 32, 40))).shape == (6,)


def test_the_reading_pair_learns_to_tell_barrel_from_pincushion():
    """Intention: taught strong barrel and pincushion lessons, it reads the main bend's sign right on new pictures, and its
    reading is nearer the exact numbers than when it was born.
    Intention (Andrew, 2026-10-28: "strenghten it"; BUILD_LOG 888): measured on many pictures, not one — the last ten
    lessons' reading well under the first ten's, and on eight new pictures every one of its readings nearer the exact
    numbers than a newborn pair's (one lesson against one lesson rose and fell with the picture)."""
    concept, newborn, well = ErrorConcept(device="cpu"), ErrorConcept(device="cpu"), LessonWell()
    barrel, pincushion = Place(strength=0), Place(strength=1)
    offs = []
    for i in range(60):
        said = concept.teach(well.lesson(barrel if i % 2 else pincushion, _blobs(40, 48, i), f"f{i}"), most=256, seed=i)
        offs.append(said["reading_off"])
    assert np.mean(offs[-10:]) < 0.6 * np.mean(offs[:10])
    right, nearer = 0, 0
    for i, place in enumerate([barrel, pincushion] * 4):
        lesson = well.lesson(place, _blobs(40, 48, 500 + i), f"t{i}")
        exact = np.asarray(LensBending().parameters(lesson.strength))
        read = concept.read_numbers(lesson.shown)
        right += int(np.sign(read[0]) == np.sign(exact[0]))
        nearer += int(np.abs(read - exact).mean() < np.abs(newborn.read_numbers(lesson.shown) - exact).mean())
    assert right >= 7
    assert nearer == 8


def test_an_older_concept_keeps_its_colour_pair_and_starts_its_reading_new():
    """Intention: nothing learned is thrown away — a concept of the older design carries its colour pair on."""
    older = ErrorConcept(device="cpu")
    older.lessons = 37
    kept = older.kept()
    kept["design"] = CARRIES_FROM[0]
    kept.pop("reading")
    assert not ErrorConcept.same_design(kept)
    carried = ErrorConcept.carried_from(kept, device="cpu")
    assert carried.lessons == 37 and carried.pair.name == "error:lens bending"
    assert carried.reading.name == "error:lens bending:reading"
    assert carried.origin.normal.width == 3 + len(LensBending.readings)
    assert ErrorConcept.same_design(carried.kept())


def test_what_corruption_destroyed_is_left_unknown_never_guessed():
    """Intention (Andrew, 2026-10-27: "we need to leave some parts unknown so we dont have it feed weird answers";
    BUILD_LOG 822): a cut-off file's lost part is measured as lost and left out of what is measured; taught there, the
    pair is told to leave it as shown, so after lessons it does not paint the lost part."""
    from behemoth_eye.eye.errors.lesson_well import Steps
    steps = Steps(kinds=("cut-off file",))
    well = LessonWell(steps)
    concept = ErrorConcept("cut-off file", device="cpu")
    for i in range(40):
        said = concept.teach(well.lesson(Place(strength=0), _blobs(40, 48, i), f"f{i}"), most=512, seed=i)
    assert said["lost"] > 0.4, "half the picture lost at the strongest cut"
    lesson = well.lesson(Place(strength=0), _blobs(40, 48, 777), "t")
    fixed = concept.correct(lesson.shown, 40, 48)
    lost = BY_NAME["cut-off file"].lost(lesson.truth, lesson.strength)
    assert np.abs(fixed[:, lost] - 0.5).mean() < 0.05, "the lost part left grey, as shown — not a guessed picture"
    assert BY_NAME["lens bending"].lost(lesson.truth, 0.2) is None
