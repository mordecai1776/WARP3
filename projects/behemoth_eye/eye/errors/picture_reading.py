# WARP3/projects/behemoth_eye/eye/errors/picture_reading.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/errors/picture_reading.py
#  Used by   : eye/errors/error_concept.py (each error's reading pair reads
#              it), eye/errors/tests/test_picture_reading.py.
#  Uses      : eye/errors/unexplained.py (_blurred); numpy.
#  Description:
#    What a reading pair sees of a whole picture: a fixed set of numbers,
#    worked out from the picture itself at any size.
#      * ring by ring from the middle out (RINGS): fine detail, edge
#        strength, and how much the edges point outward (radial) — each
#        against the middle ring, so a bend shows as change toward the edges;
#      * quarter by quarter: the same three against the whole picture, so an
#        off-centre middle or a tilt shows as one side differing;
#      * the picture's own level of detail and edge strength;
#      * the room kept for metadata (METADATA numbers and a "there is
#        metadata" flag) — empty until the metadata reader fills it, so
#        adding it later does not change the width.
#  User intention (Andrew, 2026-10-27): "We should have an option to read
#    metadata for all of this"; "it should be able to ... tell the lense the
#    camera the compression and any error and trace that back to reality".
#    BUILD_LOG 803.
# ============================================================================
"""The whole picture as numbers a reading pair can learn an error's numbers from, at any size."""
from __future__ import annotations

import math

import numpy as np
import torch

from .unexplained import _blurred

# Intention: the rings read from the middle out, in half-diagonals.
RINGS = ((0.0, 0.3), (0.3, 0.5), (0.5, 0.65), (0.65, 0.8), (0.8, 9.0))
# Intention: how many metadata numbers are kept room for (filled by the metadata reader when a file has metadata).
METADATA = 12
# Intention: how many numbers in all: rings 5 x 3, quarters 4 x 3, the picture's own two levels, metadata and its flag.
WIDTH = len(RINGS) * 3 + 4 * 3 + 2 + METADATA + 1


# Intention (BUILD_LOG 1000): how many pictures' readings are remembered — a lesson reads the same picture three times
# (its numbers, its replay row, its correction), and a 2K picture's reading took 0.4 s each time; the last few are
# enough for a lesson and its rechecks, and a bound keeps this from growing with the run.
REMEMBERED = 8


class PictureWide:
    """Intention: a picture (and its metadata, when there is any) as WIDTH numbers near -1..1."""

    _remembered: dict = {}

    def of(self, picture: np.ndarray, metadata=None) -> torch.Tensor:
        """Intention: (WIDTH,) — the rings, the quarters, the picture's levels, and the metadata room.
        Intention (BUILD_LOG 1000): the picture's own numbers are worked out once and remembered by what the picture
        is (its shape, its sum and a thin sample of its pixels), so reading the same picture again costs nothing;
        the metadata room is filled afresh each time."""
        p = np.clip(np.asarray(picture, dtype=np.float64), 0.0, 1.0)
        key = _key_of(p)
        own = PictureWide._remembered.get(key)
        if own is None:
            own = self._own(p)
            if len(PictureWide._remembered) >= REMEMBERED:
                PictureWide._remembered.pop(next(iter(PictureWide._remembered)))
            PictureWide._remembered[key] = own
        room = list(metadata or [])[:METADATA]
        out = list(own) + [float(v) for v in room] + [0.0] * (METADATA - len(room)) + [1.0 if metadata else 0.0]
        return torch.tensor(out, dtype=torch.float32)

    def _own(self, p: np.ndarray) -> list:
        """Intention: the picture's own numbers — the rings, the quarters and its levels (everything but the metadata room)."""
        grey = p.mean(axis=0)
        high, wide = grey.shape
        cy, cx = (high - 1) / 2.0, (wide - 1) / 2.0
        half = 0.5 * math.hypot(high - 1, wide - 1)
        yy, xx = np.mgrid[0:high, 0:wide]
        dy, dx = yy - cy, xx - cx
        r = np.hypot(dy, dx) / half
        gy, gx = np.gradient(grey)
        edge = np.hypot(gy, gx)
        outward = np.abs(gy * dy + gx * dx) / (np.hypot(dy, dx) + 1e-6) / (edge + 1e-6)
        fine = np.abs(grey - _blurred(grey, max(1, int(half / 200))))
        bands = (fine, edge, outward)
        middle = [float(b[r < RINGS[0][1]].mean()) for b in bands]
        out = []
        for a, b in RINGS:
            m = (r >= a) & (r < b)
            for band, mid in zip(bands, middle):
                out.append(_ratio(float(band[m].mean()) if m.any() else mid, mid))
        whole = [float(b.mean()) for b in bands]
        for m in ((dy < 0) & (dx < 0), (dy < 0) & (dx >= 0), (dy >= 0) & (dx < 0), (dy >= 0) & (dx >= 0)):
            for band, all_of in zip(bands, whole):
                out.append(_ratio(float(band[m].mean()) if m.any() else all_of, all_of))
        out += [float(np.tanh(whole[0] * 30.0)), float(np.tanh(whole[1] * 20.0))]
        return out


def _key_of(p: np.ndarray) -> tuple:
    """Intention: what tells one picture from another cheaply — its shape, its sum, and every 97th row and 89th column."""
    return (p.shape, float(p.sum()), p[:, ::97, ::89].tobytes())


def _ratio(value: float, against: float) -> float:
    """Intention: how a value differs from what it is set against, as a share, squashed to -1..1."""
    return float(np.tanh(3.0 * (value / (against + 1e-6) - 1.0)))
