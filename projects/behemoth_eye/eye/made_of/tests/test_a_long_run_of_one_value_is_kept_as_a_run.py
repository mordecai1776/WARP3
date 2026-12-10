# WARP3/projects/behemoth_eye/eye/made_of/tests/test_a_long_run_of_one_value_is_kept_as_a_run.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/made_of/tests/test_a_long_run_of_one_value_is_kept_as_a_run.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : eye/made_of/runs.py (packed, unpacked, Runs); eye/made_of/{sound_changes,array_changes,
#              picture_changes}.py (dehydrated, the forms read back); numpy, zlib.
#  Description:
#    The changes are written each way - each change, or each run - and the smaller kept. A long quiet stretch costs a
#    few bytes, not a bit a sample; changes with no runs cost one byte more than before, no more. A mostly silent
#    sound, a flat picture and a still volume each read back to the very byte, and the silent sound is now smaller
#    than zip makes it.
#  User intention (Andrew, 2026-12-06 17:25): "Anything that repeats we need to do the same for other modalities
#    while keeping their structures". (2026-12-09 14:44): "continue".
# ============================================================================
from __future__ import annotations

import sys
import zlib
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from behemoth_eye.eye.made_of import array_changes, picture_changes, sound_changes  # noqa: E402
from behemoth_eye.eye.made_of.runs import AS_RUNS, EACH, Runs, packed, unpacked  # noqa: E402


def test_runs_read_back_exactly():
    """Intention: any row - empty, one long run, runs and changes mixed - comes back the same."""
    rng = np.random.default_rng(2)
    for row in (np.zeros(0, int), np.zeros(5000, int), np.repeat(rng.integers(0, 9, 40), rng.integers(1, 90, 40)),
                rng.integers(0, 300, 700)):
        assert np.array_equal(unpacked(packed(row)), row)
        values, less_one = Runs.of(row)
        assert np.array_equal(Runs.back(values, less_one), row)


def test_the_smaller_way_is_kept():
    """Intention: a long run is kept as runs and costs a few bytes; changes with no runs are kept each, one byte
    more than the plain coding."""
    from warp2.tags.dehydrated.ratio_set import kept
    quiet = packed(np.zeros(100000, int))
    assert quiet[0] == AS_RUNS and len(quiet) < 100
    busy = np.random.default_rng(4).integers(0, 40, 4000)
    kept_busy = packed(busy)
    assert kept_busy[0] == EACH and len(kept_busy) == len(kept(busy.tolist())) + 1


def _mostly_silent() -> np.ndarray:
    """Intention: two seconds of silence with a short burst of quiet hiss in the middle, 16-bit stereo. (A pure
    tone is left out on purpose: zip finds its exact period, which the change form does not look for.)"""
    sound = np.zeros((2, 32000), dtype=np.int16)
    sound[:, 15000:16600] = np.random.default_rng(6).integers(-60, 60, (2, 1600))
    return sound


def test_a_mostly_silent_sound_is_smaller_than_zip_and_comes_back():
    """Intention: the quiet stretches are runs - the form is smaller than zip's and reads back to the very sample."""
    sound = _mostly_silent()
    form = sound_changes.dehydrated(sound)
    assert len(form) < len(zlib.compress(sound.tobytes(), 9))
    assert np.array_equal(sound_changes.SoundForm.read(form), sound)
    changes, kept_ = sound_changes.SoundChangeMap.of(form)
    assert np.array_equal(sound_changes.SoundChangeMap.sound(changes, kept_), sound)


def test_a_flat_picture_and_a_still_volume_come_back():
    """Intention: a picture of one colour with a small mark, and a volume that is all one value but a corner, are
    kept far smaller and read back exactly."""
    picture = np.full((60, 80, 3), 120, dtype=np.uint8)
    picture[20:24, 30:34] = (250, 10, 40)
    form = picture_changes.dehydrated(picture)
    assert len(form) < picture.nbytes // 20
    assert np.array_equal(picture_changes.PictureForm.read(form), picture)
    volume = np.zeros((1, 20, 20, 20), dtype=np.uint8)
    volume[0, :3, :3, :3] = 7
    kept_volume = array_changes.dehydrated(volume)
    assert len(kept_volume) < volume.nbytes // 20
    assert np.array_equal(array_changes.ArrayForm.read(kept_volume), volume)
