# WARP3/projects/behemoth_eye/eye/made_of/tests/test_a_sound_that_repeats_is_kept_by_its_period.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/made_of/tests/test_a_sound_that_repeats_is_kept_by_its_period.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : eye/made_of/sound_changes.py (Lag, SoundForm, SoundChangeMap, dehydrated); numpy, zlib.
#  Description:
#    A channel that repeats is set against itself a whole number of periods back. A tone whose period is not a
#    whole number of samples (220 Hz at 16 kHz: 72.7 samples) repeats exactly only after 11 periods - 800 samples -
#    and that lag is found; the tone is kept smaller than zip and read back to the very sample, by the form and by
#    what the Eye is given. A sound with no repeat keeps the sample before.
#  User intention (Andrew, 2026-12-06 17:25): "Anything that repeats we need to do the same for other modalities
#    while keeping their structures". (2026-12-09 15:01): "Quit leaveing tings not done get it done" (closes 2832.7).
# ============================================================================
from __future__ import annotations

import sys
import zlib
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from behemoth_eye.eye.made_of import sound_changes  # noqa: E402
from behemoth_eye.eye.made_of.sound_changes import Lag, SoundChangeMap, SoundForm, Whole  # noqa: E402


def _tone() -> np.ndarray:
    """Intention: two channels of pure tone, 220 Hz and 330 Hz at 16 kHz, 16-bit."""
    t = np.arange(6000)
    return np.stack([np.sin(2 * np.pi * f * t / 16000) * 12000 for f in (220, 330)]).round().astype(np.int16)


def test_a_lag_goes_back_exactly():
    """Intention: any row set against itself any distance back comes back the same."""
    values = np.random.default_rng(1).integers(0, 65536, 1001)
    for lag in (1, 2, 7, 800, 1000):
        assert np.array_equal(Lag.back(Lag.of(values, lag, 65536), lag, 65536), values)


def test_the_exact_repeat_of_a_tone_is_found():
    """Intention: 800 samples - eleven periods of 220 Hz - is among the lags tried, and is the one chosen."""
    values = Whole.unsigned(_tone())[0]
    assert 800 in Lag.candidates(values, 65536)
    assert Lag.chosen(values, 65536)[0] == 800


def test_a_tone_is_smaller_than_zip_and_comes_back():
    """Intention: kept by its period, the tone is smaller than zip makes it and reads back to the very sample."""
    tone = _tone()
    form = sound_changes.dehydrated(tone)
    assert len(form) < len(zlib.compress(tone.tobytes(), 9))
    assert np.array_equal(SoundForm.read(form), tone)
    changes, kept = SoundChangeMap.of(form)
    assert kept["lags"][0] == 800
    assert np.array_equal(SoundChangeMap.sound(changes, kept), tone)


def test_noise_keeps_the_sample_before():
    """Intention: a channel with no repeat is set against the sample before, as it was."""
    noise = np.random.default_rng(2).integers(-40, 40, (1, 4000)).astype(np.int16)
    assert Lag.chosen(Whole.unsigned(noise)[0], 65536)[0] == 1
