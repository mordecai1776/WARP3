# WARP3/projects/behemoth_eye/eye/made_of/tests/test_a_sound_is_kept_smaller_as_its_changes.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/made_of/tests/test_a_sound_is_kept_smaller_as_its_changes.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : eye/made_of/sound_changes.py; eye/made_of/size_check.py (NotSmallerThanRaw); numpy.
#  Description:
#    A whole-number sound comes back to the very sample from its change form - 16-bit stereo, 8-bit, signed and
#    not - and a smooth sound's form is far smaller than its raw bytes. A sound of fractions is refused by name; a
#    sound that is all noise is refused as not smaller, never handed on as a dehydrated form.
#  User intention (Andrew, 2026-12-08 23:47): "We need to set dehydration as a universal input".
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from behemoth_eye.eye.made_of.size_check import NotSmallerThanRaw  # noqa: E402
from behemoth_eye.eye.made_of.sound_changes import SoundForm, dehydrated  # noqa: E402


def _tone(kind, channels: int) -> np.ndarray:
    """Intention: a smooth tone in each channel at the given number type."""
    t = np.arange(8000)
    top = np.iinfo(kind).max // 2
    waves = [np.sin(2 * np.pi * (200 + 50 * c) * t / 16000) * top for c in range(channels)]
    if np.iinfo(kind).min == 0:
        waves = [w + top for w in waves]
    return np.stack(waves).round().astype(kind)


def test_every_whole_number_sound_comes_back_exactly():
    """Intention: 16-bit stereo, 16-bit mono, 8-bit unsigned, 32-bit - every sample back."""
    for kind, channels in ((np.int16, 2), (np.int16, 1), (np.uint8, 1), (np.int32, 1)):
        sound = _tone(kind, channels)
        back = SoundForm.read(SoundForm.write(sound))
        assert back.dtype == sound.dtype and np.array_equal(back, sound)


def test_a_smooth_sound_is_kept_far_smaller():
    """Intention: a smooth 16-bit tone's form is well under half its raw bytes."""
    sound = _tone(np.int16, 2)
    assert len(dehydrated(sound)) < sound.nbytes / 2


def test_fractions_and_noise_are_refused():
    """Intention: a sound of fractions is not taken; pure noise is not smaller, so not a dehydrated form."""
    with pytest.raises(ValueError):
        SoundForm.write(np.zeros((1, 100), dtype=np.float32))
    noise = np.random.default_rng(1).integers(-32768, 32767, (1, 8000)).astype(np.int16)
    with pytest.raises(NotSmallerThanRaw):
        dehydrated(noise)
