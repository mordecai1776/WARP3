# WARP3/projects/behemoth_eye/eye/recreate/leftover.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/recreate/leftover.py
#  Used by   : recreate/recreation.py.
#  Uses      : eye/painter.py (PICTURE, Painter._laid - the Eye's own way of laying a look's values on a canvas),
#              eye/ladder/glimpse.py (sample_many), eye/ladder/levels.py (Levels); numpy.
#  Description:
#    The numbers of recreating: a picture file's grey steps as the -1..1 values the Eye draws in and back; what a
#    level's looks read of the picture and of the canvas (their difference is the leftover, one row for each look
#    and channel); a level's values laid on the canvas; and the exact difference between a picture and a drawing.
#  User intention (Andrew, 2026-11-26 15:31): "training where it recreates a exact image".
# ============================================================================
"""What recreating reads, lays and has left over."""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np

from ..ladder.glimpse import sample_many
from ..ladder.levels import Levels
from ..painter import PICTURE, Painter

# Intention: half of one grey step, in the -1..1 values - a leftover smaller than this cannot be seen in a picture
# file (it rounds away), so there is nothing there to explain. Worked out from what a file holds; not chosen.
UNSEEN = 0.5 / 127.5


def values_of(picture: np.ndarray) -> np.ndarray:
    """Intention: a picture file's grey steps (0..255) as the values the Eye draws in (-1..1)."""
    return np.asarray(picture, dtype=np.float64) / 127.5 - 1.0


def steps_of(canvas: np.ndarray) -> np.ndarray:
    """Intention: a drawing as a picture file's grey steps."""
    return np.clip(np.rint((canvas + 1.0) * 127.5), 0, 255).astype(np.uint8)


def difference(picture: np.ndarray, canvas: np.ndarray) -> np.ndarray:
    """Intention: what must be added to the drawing to have the picture again, exactly - in whole grey steps."""
    return np.asarray(picture, dtype=np.int16) - steps_of(canvas).astype(np.int16)


def put_back(canvas: np.ndarray, kept_difference: np.ndarray) -> np.ndarray:
    """Intention: the drawing and its kept difference - the picture, exactly."""
    return (steps_of(canvas).astype(np.int16) + kept_difference).astype(np.uint8)


def read(array: np.ndarray, looks: list) -> np.ndarray:
    """Intention: what each look reads of an array - (looks, channels, points)."""
    channels = array.shape[0]
    return sample_many(Levels(array), looks, PICTURE, channels, flower=True).reshape(len(looks), channels, -1)


def lay(canvas: np.ndarray, looks: list, values: np.ndarray) -> np.ndarray:
    """Intention: the looks' values laid on the canvas the way the Eye's painter lays them (its own rule, used as
    it is - nothing of the painter's pair is needed for laying)."""
    if not looks:
        return canvas
    return Painter._laid(SimpleNamespace(channels=canvas.shape[0]), canvas, looks,
                         values.reshape(len(looks), -1))
