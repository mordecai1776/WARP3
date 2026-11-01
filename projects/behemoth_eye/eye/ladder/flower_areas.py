# WARP2/projects/behemoth_eye/eye/ladder/flower_areas.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/ladder/flower_areas.py
#  Used by   : eye/ladder/tests/test_flower_areas.py (first; the Eye's reading
#              and drawing next, once Andrew has seen what it makes).
#  Uses      : numpy; (stdlib) math.
#  Description:
#    A picture divided by flower-of-life areas, not by halves and quarters.
#    A flower-of-life lattice of circles of radius r is laid over the
#    picture: every circle's centre is on a pixel, and each circle passes
#    through its six neighbours' centres (centres r apart, on a triangular
#    lattice). Each centre's value is the average of the pixels inside its
#    circle. It is done at eight angles: three lattices turned 0, 20 and 40
#    degrees (a third of the flower's own 60-degree turn) and five turned
#    6, 18, 30, 42 and 54 degrees (a fifth apart, set off the three), so
#    every place is seen from eight different sets of centres — about 29
#    circles over each pixel. The picture is then made back from the circle
#    averages: each pixel takes the circles that cover it, from all eight
#    angles, each counting by how near its centre is.
#    Everything here is worked out from the picture; nothing is learned yet.
#  User intention (Andrew, 2026-10-26): "start from a flower of life. Take an
#    average from every pixel that is the center of that flower of life and
#    get from 3 angles. Then produce the picture from there." "we're adding
#    the 3 angles plus the 5 angles." "instead of a
#    separation, a standard separation of halves and quarters ... A
#    separation by areas. In fact, you can make it areas of averages."
#    BUILD_LOG 679.
# ============================================================================
"""Flower-of-life areas: circle averages from eight angles (3 + 5), and the picture made back from them."""
from __future__ import annotations

import math

import numpy as np

# Intention (Andrew, 2026-10-26): three angles a third of the flower's 60-degree turn apart (0, 20, 40 degrees,
# as in ladder/flower.py's three flowers), and five more a fifth apart, set 6 degrees off (6, 18, 30, 42, 54) so
# none lands on the three; all eight sit on one 2-degree step, so they fit together.
THREE_ANGLES = tuple(math.radians(a) for a in (0, 20, 40))
FIVE_ANGLES = tuple(math.radians(a) for a in (6, 18, 30, 42, 54))
ANGLES = THREE_ANGLES + FIVE_ANGLES


class FlowerLattice:
    """Intention: the circle centres of one flower-of-life lattice over a picture, at one radius and one angle."""

    def __init__(self, radius: float, angle: float) -> None:
        self.radius = float(radius)
        self.angle = float(angle)

    def centres(self, high: int, wide: int) -> np.ndarray:
        """Intention: every centre (row, column) on a pixel inside the picture, turned about the picture's middle."""
        r = self.radius
        reach = int(math.ceil(math.hypot(high, wide) / r)) + 2
        a, b = np.meshgrid(np.arange(-reach, reach + 1), np.arange(-reach, reach + 1), indexing="ij")
        x = r * (a + 0.5 * b)
        y = r * (math.sqrt(3.0) / 2.0) * b
        c, s = math.cos(self.angle), math.sin(self.angle)
        rows = (high - 1) / 2.0 + (x * s + y * c)
        cols = (wide - 1) / 2.0 + (x * c - y * s)
        points = np.stack([np.rint(rows).ravel(), np.rint(cols).ravel()], axis=1).astype(int)
        inside = (points[:, 0] >= 0) & (points[:, 0] < high) & (points[:, 1] >= 0) & (points[:, 1] < wide)
        return np.unique(points[inside], axis=0)


class CircleAverages:
    """Intention: the average of the pixels inside a circle of radius r, at every pixel (so at every centre)."""

    def __init__(self, radius: float) -> None:
        self.radius = float(radius)

    def disk(self) -> np.ndarray:
        """Intention: the circle as a mask, one where a pixel's centre is inside it."""
        k = int(math.floor(self.radius))
        yy, xx = np.mgrid[-k:k + 1, -k:k + 1]
        return (yy * yy + xx * xx <= self.radius * self.radius + 1e-9).astype(np.float64)

    def everywhere(self, picture: np.ndarray) -> np.ndarray:
        """Intention: each pixel's circle average (channels first), counting only pixels inside the picture."""
        mask = self.disk()
        values = np.asarray(picture, dtype=np.float64)
        ones = np.ones(values.shape[1:])
        total = np.stack([_spread(channel, mask) for channel in values])
        count = _spread(ones, mask)
        return total / np.maximum(count, 1e-12)[None]


class FlowerPicture:
    """Intention: a picture as flower-of-life circle averages from eight angles (3 + 5), and the picture made back from them."""

    def __init__(self, radius: float, angles=ANGLES) -> None:
        self.radius = float(radius)
        self.lattices = [FlowerLattice(radius, angle) for angle in angles]

    def read(self, picture: np.ndarray) -> list:
        """Intention: for each angle, its centres and each centre's circle average — (centres, values channels-last)."""
        values = np.asarray(picture, dtype=np.float64)
        averages = CircleAverages(self.radius).everywhere(values)
        out = []
        for lattice in self.lattices:
            centres = lattice.centres(*values.shape[1:])
            out.append((centres, averages[:, centres[:, 0], centres[:, 1]].T))
        return out

    def made(self, read: list, high: int, wide: int) -> np.ndarray:
        """Intention: the picture back — each pixel the circle averages that cover it, from all eight angles, each by how near its centre is."""
        channels = read[0][1].shape[1]
        total = np.zeros((channels, high, wide))
        weight = np.zeros((high, wide))
        r = self.radius
        k = int(math.ceil(r))
        yy, xx = np.mgrid[-k:k + 1, -k:k + 1]
        near = np.clip(1.0 - np.sqrt(yy * yy + xx * xx) / r, 0.0, None)
        for centres, values in read:
            for (cy, cx), value in zip(centres, values):
                y0, y1, x0, x1 = cy - k, cy + k + 1, cx - k, cx + k + 1
                sy0, sx0 = max(0, -y0), max(0, -x0)
                y0, x0, y1, x1 = max(y0, 0), max(x0, 0), min(y1, high), min(x1, wide)
                w = near[sy0:sy0 + (y1 - y0), sx0:sx0 + (x1 - x0)]
                total[:, y0:y1, x0:x1] += w[None] * value[:, None, None]
                weight[y0:y1, x0:x1] += w
        return total / np.maximum(weight, 1e-12)[None]

    def circles(self, high: int, wide: int) -> int:
        """Intention: how many circles cover the picture at this radius, over all eight angles."""
        return int(sum(len(lattice.centres(high, wide)) for lattice in self.lattices))


def _spread(plane: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """Intention: the sum of a plane under the mask centred on every pixel (an FFT convolution, same size)."""
    high, wide = plane.shape
    mh, mw = mask.shape
    size = (high + mh - 1, wide + mw - 1)
    full = np.fft.irfft2(np.fft.rfft2(plane, size) * np.fft.rfft2(mask, size), size)
    top, left = mh // 2, mw // 2
    return np.maximum(full[top:top + high, left:left + wide], 0.0)
