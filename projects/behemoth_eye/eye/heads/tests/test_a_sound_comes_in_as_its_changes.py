# WARP3/projects/behemoth_eye/eye/heads/tests/test_a_sound_comes_in_as_its_changes.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/heads/tests/test_a_sound_comes_in_as_its_changes.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : eye/heads (Heads, Metadata), eye/heads/sound_changes_reader.py, eye/made_of/sound_changes.py,
#              eye/made_of/picture_changes.py; numpy.
#  Description:
#    THE GATE FOR THE DEHYDRATED DOORS: from only what the Eye is given - the piece's changes and its record, the
#    record read back from its own bytes as the metadata side carries it - the sound comes back to the very sample
#    and the picture to the very byte. A sound comes in by its own head as its changes, in its own channels and
#    samples, and a sound form that is not smaller is refused at the door.
#  User intention (Andrew, 2026-12-08 23:46): "WE ARE GOING FOR EXACTLY RECREATION TO GO TO THE EYE"; 23:47 "We need
#    to set dehydration as a universal input".
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from behemoth_eye.eye.heads.metadata import Metadata  # noqa: E402
from behemoth_eye.eye.heads.registry import Heads  # noqa: E402
from behemoth_eye.eye.heads.sound_changes_reader import SOUND_CHANGES  # noqa: E402
from behemoth_eye.eye.made_of import picture_changes, sound_changes  # noqa: E402
from behemoth_eye.eye.made_of.size_check import NotSmallerThanRaw  # noqa: E402


def _given(modality: str, form: bytes):
    """Intention: what the Eye is given of a form - the head's data, and its record as read back from its bytes."""
    heads = Heads()
    data, meta = heads.readers[modality].read(form)
    taken = heads.take(modality, data, meta)
    return taken.data, Metadata.from_array(taken.metadata.as_array())


def test_a_sound_comes_back_exactly_from_what_the_eye_is_given():
    """Intention: stereo 16-bit tone - its changes in its own shape, and the sound again from them alone."""
    t = np.arange(6000)
    sound = np.stack([np.sin(2 * np.pi * f * t / 16000) * 12000 for f in (220, 330)]).round().astype(np.int16)
    data, record = _given(SOUND_CHANGES, sound_changes.dehydrated(sound))
    assert data.shape == sound.shape and data.dtype == np.int16
    assert np.array_equal(sound_changes.SoundChangeMap.sound(data, record.extra), sound)


def test_a_picture_comes_back_exactly_from_what_the_eye_is_given():
    """Intention: a picture's changes (channels, rows, columns) put back to the very byte."""
    y, x = np.mgrid[0:40, 0:30]
    picture = np.stack([(x * 3 + y) % 256, (y * 5) % 256, (x + y * 2) % 256], axis=-1).astype(np.uint8)
    data, _record = _given("picture changes", picture_changes.dehydrated(picture))
    channels = data.shape[0]
    joined = sum(data[c].view(np.uint8).astype(np.int64) << (8 * (channels - 1 - c)) for c in range(channels))
    assert np.array_equal(picture_changes.Changes.back(joined, channels), picture)


def test_a_sound_form_not_smaller_is_refused_at_the_door():
    """Intention: noise written in the form is bigger than its samples - the head refuses it."""
    noise = np.random.default_rng(2).integers(-32768, 32767, (1, 4000)).astype(np.int16)
    with pytest.raises(NotSmallerThanRaw):
        Heads().readers[SOUND_CHANGES].read(sound_changes.SoundForm.write(noise))
