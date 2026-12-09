# WARP3/projects/behemoth_eye/eye/heads/tests/test_a_video_and_a_volume_come_in_as_their_changes.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/heads/tests/test_a_video_and_a_volume_come_in_as_their_changes.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : eye/heads (Heads, Metadata), eye/heads/array_changes_reader.py, eye/made_of/{video,array}_changes.py.
#  Description:
#    THE GATE FOR THE VIDEO AND VOLUME DOORS: each comes in by its own head as its changes in its own shape, and from
#    only what the Eye is given - the changes and the record read back from its own bytes - the video comes back to
#    the very byte and the volume to the very number.
#  User intention (Andrew, 2026-12-08 23:46): "WE ARE GOING FOR EXACTLY RECREATION TO GO TO THE EYE".
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from behemoth_eye.eye.heads.array_changes_reader import VIDEO_CHANGES, VOLUME_CHANGES  # noqa: E402
from behemoth_eye.eye.heads.metadata import Metadata  # noqa: E402
from behemoth_eye.eye.heads.registry import Heads  # noqa: E402
from behemoth_eye.eye.made_of import array_changes, video_changes  # noqa: E402


def _given(modality: str, form: bytes):
    """Intention: what the Eye is given - the head's data, and its record read back from its bytes."""
    heads = Heads()
    data, meta = heads.readers[modality].read(form)
    taken = heads.take(modality, data, meta)
    return taken.data, Metadata.from_array(taken.metadata.as_array())


def test_a_video_comes_back_exactly_from_what_the_eye_is_given():
    """Intention: a moving gradient's changes, in its own shape, put back to the very byte."""
    y, x = np.mgrid[0:24, 0:32]
    video = np.stack([np.stack([(x * 4 + y + 3 * t) % 256, (y * 3) % 256, (x + t) % 256]) for t in range(4)],
                     axis=-1).astype(np.uint8)
    data, record = _given(VIDEO_CHANGES, video_changes.dehydrated(video))
    assert data.shape == video.shape
    assert np.array_equal(video_changes.VideoChangeMap.video(data, record.extra), video)


def test_a_volume_comes_back_exactly_from_what_the_eye_is_given():
    """Intention: a smooth ball's changes, in its own shape, put back to the very byte."""
    z, y, x = np.mgrid[0:16, 0:16, 0:16]
    ball = (255 * np.exp(-((x - 8) ** 2 + (y - 7) ** 2 + (z - 9) ** 2) / 40)).astype(np.uint8)[None]
    data, record = _given(VOLUME_CHANGES, array_changes.dehydrated(ball))
    assert data.shape == ball.shape
    assert np.array_equal(array_changes.ArrayChangeMap.array(data, record.extra), ball)
