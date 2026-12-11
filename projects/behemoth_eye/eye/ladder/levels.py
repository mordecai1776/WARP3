# WARP3/projects/behemoth_eye/eye/ladder/levels.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/ladder/levels.py
#  Used by   : ladder/glimpse.py, eye/eye.py, ladder/tests.
#  Uses      : numpy.
#  Description:
#    The same data seen from further and further away. Level 0 is the data
#    itself (its coarse rung). Each next level is the one before, smoothed
#    with a [1, 2, 1] weighting and halved along every axis still longer than
#    one point. Levels keep coming until every axis is one point, so a
#    bigger piece of data simply has more levels — nothing sets how many.
#  User intention (Andrew, 2026-09-19):
#    "Everything is done at a gradient that can be weighted" — the Eye moves
#    between levels smoothly (glimpse.py blends two levels by how far between
#    them it is looking), never by jumping from one chunk size to another.
# ============================================================================
"""Coarse-to-fine levels of an array, as many as its size gives."""
from __future__ import annotations

import numpy as np


def _halve(array: np.ndarray, axis: int) -> np.ndarray:
    """Smooth along one axis with [1, 2, 1] / 4, then keep every other point.

    Intention: the smoothing is what makes a coarser level an honest average
    of what it covers, rather than every other point picked out.
    Intention (BUILD_LOG 2872): only the kept points are smoothed, and the end
    points stand in for the points past the ends, so no padded copy and no
    three full-size shifted copies are made. A big picture (3 x 2460 x 3693)
    broke learn_pictures with MemoryError here; the values are the same as
    before, to the last bit (same sums in the same order).
    """
    n = array.shape[axis]
    kept = np.arange(0, n, 2)
    smooth = np.take(array, np.maximum(kept - 1, 0), axis=axis) + 2.0 * np.take(array, kept, axis=axis)
    smooth += np.take(array, np.minimum(kept + 1, n - 1), axis=axis)
    smooth /= 4.0
    return smooth


class Levels:
    """Every level of one array of (channels, *axes), and how far apart each level's points are.

    Intention: `steps[level][axis]` is how many level-0 points one step at
    that level spans, so a place in the data is the same place at every level.
    """

    def __init__(self, coarse: np.ndarray) -> None:
        """Intention: halve every axis still longer than one point, until none is."""
        array = np.asarray(coarse, dtype=np.float64)
        self.arrays = [array]
        self.steps = [tuple(1.0 for _ in array.shape[1:])]
        while any(n > 1 for n in array.shape[1:]):
            steps = list(self.steps[-1])
            for axis, n in enumerate(array.shape[1:]):
                if n > 1:
                    array = _halve(array, axis + 1)
                    steps[axis] *= 2.0
            self.arrays.append(array)
            self.steps.append(tuple(steps))

    def __len__(self) -> int:
        """Intention: how many levels this data has — set by its size alone."""
        return len(self.arrays)
