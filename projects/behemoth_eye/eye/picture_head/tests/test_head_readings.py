# WARP3/projects/behemoth_eye/eye/picture_head/tests/test_head_readings.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/picture_head/tests/test_head_readings.py
#  Used by   : CHECK_FIXES.bat, pytest.
#  Uses      : eye/picture_head/ (PictureHead, head_readings.py), eye/errors/
#              lesson_well.py (Lesson), eye/errors/makers.py; numpy.
#  Description:
#    The picture head's readings on the shared shelf (BUILD_LOG 882): a
#    taught kind's numbers, "real", "temperature" and "depth" are on it and
#    in what the head reads; each lesson teaches the kind's aid and its
#    layer, never giving a kind its own reading; the kind's pair takes the
#    help only while it helps; all of it is kept with the head.
#  User intention (Andrew, 2026-10-28): "a general data system where all the
#    networks can feed off of it". These fail on the old code (no readings).
# ============================================================================
"""Tests for the head's shared readings and its kinds' use of them."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from behemoth_eye.eye.errors.lesson_well import Lesson  # noqa: E402
from behemoth_eye.eye.errors.makers import BY_NAME  # noqa: E402
from behemoth_eye.eye.picture_head import PictureHead  # noqa: E402
from behemoth_eye.eye.picture_head.head_readings import KIND  # noqa: E402


def _lesson(seed, kind="lens bending", strength=0.3):
    """Intention: one small lesson of a kind (the shown picture is the true one with the kind done to it)."""
    rng = np.random.default_rng(seed)
    truth = np.clip(rng.random((3, 1, 1)) * 0.6 + 0.2 + rng.normal(0, 0.08, (3, 32, 40)), 0, 1)
    shown = np.clip(np.asarray(BY_NAME[kind].make(truth, strength)), 0, 1)
    return Lesson(shown=shown, truth=truth, error=shown - truth, kind=kind, strength=strength, smaller_by=1, frame="div2k 1.png")


def test_the_heads_readings_are_on_the_shelf_and_in_what_it_reads():
    """Intention: a taught kind's numbers, real, temperature and depth are on the shelf; what the head reads of a picture
    carries them (depth only where the Eye is given), each known or unknown."""
    head = PictureHead()
    part = head.join("lens bending")
    part.lessons = 1
    head.readings.offer_all()
    assert {KIND + "lens bending", "real", "temperature", "depth"} <= set(head.readings.shelf.producers)
    record = head.readings.record(_lesson(0).truth)
    assert KIND + "lens bending" in record and "real" in record and "temperature" in record and "depth" not in record
    assert record["real"]["real"]["known"] is False and record["temperature"]["middle"]["why"].startswith("never taught")


def test_a_lesson_teaches_the_kinds_aid_and_never_gives_a_kind_its_own_reading():
    """Intention: each lesson the kind's aid is taught and its layer told what helped, from the others' readings only."""
    head = PictureHead()
    head.join("lens bending").lessons = 1
    head.join("channel mixup").lessons = 1
    said = head.teach(_lesson(1))["readings"]
    assert said["tried"] and KIND + "lens bending" not in said["tried"]
    assert head.readings.aids["lens bending"].lessons == 1
    assert KIND + "lens bending" not in head.readings.others("lens bending")


def test_the_pair_takes_the_help_only_while_it_helps():
    """Intention: the kind's numbers are its pair's own until its aid helps and its layer gives a reading; then the
    aid's addition is on them (and `plain` still gives the pair's own)."""
    head = PictureHead()
    part = head.join("lens bending")
    part.lessons = 1
    big = _lesson(2).shown
    own = part.read_numbers(big, plain=True)
    assert np.allclose(part.read_numbers(big), own)
    aid = head.readings.aid("lens bending", part.numbers)
    aid.lessons, aid.off_without, aid.off_with = 100, 0.5, 0.1
    assert np.allclose(part.read_numbers(big), own)          # its layer gives nothing yet
    head.readings.use.given = lambda user, state, names: ["real"]
    aid.adds = lambda row: np.full(len(part.numbers), 0.25)
    assert np.allclose(part.read_numbers(big), np.clip(own + 0.25, -1, 1))
    assert np.allclose(part.read_numbers(big, plain=True), own)


def test_the_readings_are_kept_with_the_head():
    """Intention: the shelf's places, the layers and the aids come back with the head, and the pair's help with them."""
    head = PictureHead()
    head.join("lens bending").lessons = 1
    head.teach(_lesson(3))
    back = PictureHead.restore(head.kept())
    assert back.readings.shelf.places == head.readings.shelf.places
    assert back.readings.aid("lens bending", head.parts["lens bending"].numbers).lessons == 1
    assert back.readings.use.tally == head.readings.use.tally
    assert callable(getattr(back.parts["lens bending"], "helper", None))


def test_a_picture_too_small_to_read_goes_on_as_it_is():
    """Intention (BUILD_LOG 891): a picture under three pixels a side is given back as it is, not read (reading it
    raised and stopped the Eye's look)."""
    from types import SimpleNamespace
    head = PictureHead()
    head.join("lens bending").lessons = 1
    head.passed = {"lens bending"}
    taken = SimpleNamespace(modality="picture", data=np.full((3, 1, 4), 0.5), metadata=SimpleNamespace(extra={}))
    assert head.through(None, taken, reality=True) is taken
