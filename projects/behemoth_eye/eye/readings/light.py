# WARP2/projects/behemoth_eye/eye/readings/light.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/readings/light.py
#  Used by   : eye/picture_head/head_readings.py (on the shared shelf as
#              "light sources" and "halos", real pictures only),
#              readings/tests/test_light.py.
#  Uses      : numpy.
#  Description:
#    Photogrammetry's light, measured from the picture (read at most LONGEST
#    a side):
#      * Light sources: the places bright to clipping — how much of the
#        picture they are, how bright, where their middle is, how spread out
#        they are, and how many separate places hold them.
#      * Halos: round those sources, how the light falls off ring by ring —
#        how far out it still lifts the picture above its surroundings (the
#        halo's width) and by how much at the source's edge (its strength).
#    Each number -1..1; unknown when there is no light source.
#  User intention (Andrew, 2026-10-28 18:27): "We also need to add something
#    from photogrammetry. We need to add light sources and halos, and those
#    need to be trained as well"; "photogrammetry would not provide the
#    trueness of an image if it's not a real image to begin with". (20:41)
#    "just get it all in there". BUILD_LOG 893.
# ============================================================================
"""Light sources and their halos, measured from the picture."""
from __future__ import annotations

import math

import numpy as np

# Intention: the longest side it reads at.
LONGEST = 256
# Intention: a pixel this bright (its brightest colour, 0..1) is part of a light source.
SOURCE = 0.95
# Intention: the grid the sources are counted on (cells across the longest side).
CELLS = 16
# Intention: how many rings out (pixels at the size read) a halo is followed.
RINGS = 24


def _small(picture) -> np.ndarray:
    """Intention: (channels, high, wide) at most LONGEST a side, by averaging blocks."""
    p = np.clip(np.asarray(picture, dtype=np.float64), 0.0, 1.0)
    step = int(math.ceil(max(p.shape[1:]) / float(LONGEST)))
    if step > 1:
        h, w = (p.shape[1] // step) * step, (p.shape[2] // step) * step
        p = p[:, :h, :w].reshape(p.shape[0], h // step, step, w // step, step).mean(axis=(2, 4))
    return p


def _unknown(names, why: str) -> dict:
    """Intention: every number unknown, and why."""
    return {n: {"known": False, "sure": 0.0, "why": why} for n in names}


def _known(names, values) -> dict:
    """Intention: every number known, each -1..1."""
    return {n: {"known": True, "sure": 1.0, "value": round(float(np.clip(v, -1.0, 1.0)), 4)} for n, v in zip(names, values)}


def _grow(mask: np.ndarray) -> np.ndarray:
    """Intention: the mask grown one pixel each way (its 3 x 3 neighbourhood)."""
    p = np.pad(mask, 1)
    return np.any([p[i:i + mask.shape[0], j:j + mask.shape[1]] for i in range(3) for j in range(3)], axis=0)


class LightSources:
    """Intention: where the light sources are, how much, how bright, how many."""

    numbers = ("share", "brightness", "middle down", "middle across", "spread", "places")

    def read(self, picture, told=None) -> dict:
        """Intention: each number -1..1, unknown when nothing is bright enough to be a source."""
        p = _small(picture)
        peak = p.max(axis=0)
        on = peak >= SOURCE
        if not on.any():
            return _unknown(self.numbers, "no light source")
        high, wide = on.shape
        ys, xs = np.nonzero(on)
        cell = max(1, max(high, wide) // CELLS)
        places = len({(int(y) // cell, int(x) // cell) for y, x in zip(ys, xs)})
        half = 0.5 * math.hypot(high - 1, wide - 1)
        spread = math.hypot(float(ys.std()), float(xs.std())) / half
        return _known(self.numbers, [math.tanh(float(on.mean()) * 20.0) * 2.0 - 1.0,
                                     float(p.mean(axis=0)[on].mean()) * 2.0 - 1.0,
                                     (float(ys.mean()) - (high - 1) / 2.0) / ((high - 1) / 2.0 or 1.0),
                                     (float(xs.mean()) - (wide - 1) / 2.0) / ((wide - 1) / 2.0 or 1.0),
                                     spread * 2.0 - 1.0, math.tanh(places / 8.0) * 2.0 - 1.0])


class Halos:
    """Intention: how the light falls off round the sources — the halo's width and strength."""

    numbers = ("width", "strength")

    def read(self, picture, told=None) -> dict:
        """Intention: the width (rings out, as a share of the picture) and the lift at the source's edge, each -1..1."""
        p = _small(picture)
        grey, peak = p.mean(axis=0), p.max(axis=0)
        inside = peak >= SOURCE
        if not inside.any() or inside.all():
            return _unknown(self.numbers, "no light source" if not inside.any() else "all of it is light")
        rings, reached = [], inside.copy()
        for _ in range(RINGS):
            grown = _grow(reached)
            ring = grown & ~reached
            if not ring.any():
                break
            rings.append(float(grey[ring].mean()))
            reached = grown
        outside = ~reached
        if not rings or not outside.any():
            return _unknown(self.numbers, "the light fills the picture")
        background = float(np.median(grey[outside]))
        lift = np.array(rings) - background
        first = float(lift[0])
        if first <= 0.01:
            return _known(self.numbers, [-1.0, -1.0])
        # Intention: the halo's width as the rings its lift would fill at the edge's lift (the light it adds, over the
        # first ring's) — steadier than where it falls to half.
        width = float(np.clip(lift, 0.0, None).sum()) / first
        half = 0.5 * math.hypot(*grey.shape)
        return _known(self.numbers, [math.tanh(width / half * 20.0) * 2.0 - 1.0, math.tanh(first * 4.0) * 2.0 - 1.0])
