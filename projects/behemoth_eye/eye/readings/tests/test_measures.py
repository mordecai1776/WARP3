# WARP3/projects/behemoth_eye/eye/readings/tests/test_measures.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/readings/tests/test_measures.py
#  Used by   : CHECK_FIXES.bat, pytest.
#  Uses      : eye/readings/measures.py, eye/picture_head/ (PictureHead);
#              numpy.
#  Description:
#    The measured readings (BUILD_LOG 883): edges tell straight level lines
#    from noise; the video signs find interlacing, a video size, black bars
#    and 16-pixel blocks, and say little for a plain photograph; the head
#    puts edges, "taken as" and each taught kind's firing on the shelf, and
#    a kind is never given its own firing.
#  User intention (Andrew, 2026-10-28 19:28): "like edges or different
#    alterations that can happen, different signs that was taken as a
#    picture or as a video". These fail on the old code (no measures).
# ============================================================================
"""Tests for the measured readings: edges and signs of a video frame."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from behemoth_eye.eye.picture_head import PictureHead  # noqa: E402
from behemoth_eye.eye.picture_head.head_readings import FIRES, KIND  # noqa: E402
from behemoth_eye.eye.readings.measures import EdgeMeasure, TakenAs  # noqa: E402
from behemoth_eye.eye.readings.plumb_line import PlumbLine  # noqa: E402


def _value(said, name):
    """Intention: a measured number's value."""
    assert said[name]["known"] is True
    return said[name]["value"]


def test_edges_tell_straight_level_lines_from_noise():
    """Intention: level bars are straight and level; noise is edgy but not straight."""
    bars = np.zeros((3, 64, 64))
    bars[:, 10:20], bars[:, 40:50] = 1.0, 1.0
    noise = np.random.default_rng(0).random((3, 64, 64))
    lines, grain = EdgeMeasure().read(bars), EdgeMeasure().read(noise)
    assert _value(lines, "straight") > 0.8 and _value(lines, "level or upright") > 0.9
    assert _value(grain, "straight") < _value(lines, "straight") - 0.4
    assert _value(grain, "edge share") > _value(lines, "edge share")
    assert EdgeMeasure().read(np.full((3, 16, 16), 0.5))["straight"]["known"] is False


def _photo(high, wide, seed=1):
    """Intention: a smooth stand-in photograph (a soft gradient with fine grain)."""
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:high, 0:wide]
    g = 0.3 + 0.4 * np.sin(y / 9.0) * np.cos(x / 13.0) + rng.normal(0, 0.01, (high, wide))
    return np.clip(np.stack([g, g * 0.9, g * 0.8]), 0, 1)


def test_the_video_signs_find_interlacing_size_bars_and_blocks():
    """Intention: each sign is high where it is and low on a plain photograph."""
    photo = _photo(96, 128)
    plain = TakenAs().read(photo)
    woven = photo.copy()
    woven[:, 1::2] = np.roll(photo, 6, axis=2)[:, 1::2]          # every other row from a moment later
    assert _value(TakenAs().read(woven), "interlaced") > _value(plain, "interlaced") + 0.3
    assert _value(TakenAs().read(np.zeros((3, 720, 1280)) + 0.5), "video size") == 1.0 and _value(plain, "video size") == -1.0
    boxed = photo.copy()
    boxed[:, :12], boxed[:, -12:] = 0.0, 0.0
    assert _value(TakenAs().read(boxed), "black bars") > _value(plain, "black bars") + 0.3
    blocky = photo.copy()
    for c in range(0, 128, 16):
        blocky[:, :, c:c + 16] += (c % 32 == 0) * 0.08
    for r in range(0, 96, 16):
        blocky[:, r:r + 16] += (r % 32 == 0) * 0.08
    assert _value(TakenAs().read(np.clip(blocky, 0, 1)), "16-pixel blocks") > _value(plain, "16-pixel blocks") + 0.3


def test_the_head_puts_edges_video_signs_and_firing_on_the_shelf():
    """Intention: edges, "taken as" and each taught kind's firing are on the shelf; a kind is not given its own."""
    head = PictureHead()
    head.join("lens bending").lessons = 1
    head.join("channel mixup").lessons = 1
    head.readings.offer_all()
    on = set(head.readings.shelf.producers)
    assert {"edges", "taken as", FIRES + "lens bending", FIRES + "channel mixup"} <= on
    others = head.readings.others("lens bending")
    assert FIRES + "lens bending" not in others and KIND + "lens bending" not in others and FIRES + "channel mixup" in others
    record = head.readings.record(_photo(48, 64))
    assert record["edges"]["edge share"]["known"] and record[FIRES + "lens bending"]["fires"]["why"] == "never taught"


def test_the_straight_line_reading_is_back_as_a_shared_reading():
    """Intention (BUILD_LOG 886): the straight-line reading set aside in 876 is on the shelf; on a bent grid of lines it
    is known and reads the bend's way, on a plain picture it says unknown."""
    from behemoth_eye.eye.errors.makers import BY_NAME
    grid = np.full((3, 96, 128), 0.8)
    grid[:, ::12], grid[:, :, ::12] = 0.1, 0.1
    bent = BY_NAME["lens bending"].make(grid, -0.3)
    said = PlumbLine().read(bent)
    assert all(one["known"] for one in said.values())
    assert said["best bend"]["value"] != 0.0
    assert PlumbLine().read(np.full((3, 48, 64), 0.5))["lines up"]["known"] is False
    head = PictureHead()
    head.readings.offer_all()
    assert "straight lines" in head.readings.shelf.producers
