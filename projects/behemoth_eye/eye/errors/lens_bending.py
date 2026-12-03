# WARP3/projects/behemoth_eye/eye/errors/lens_bending.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/errors/lens_bending.py
#  Used by   : eye/errors/tests/test_lens_bending.py, eye/errors/lesson_well.py,
#              eye/errors/error_concept.py (the lens-bending error concept;
#              read_planes for every per-pixel read), eye/errors/origin_step.py,
#              eye/errors/makers.py, eye/errors/tests/test_lesson_speed.py.
#  Uses      : numpy.
#  Description:
#    The first error, made exactly: lens bending (radial distortion). A
#    true picture (reality: a rendered frame with no lens) is bent by a known
#    strength k. Each pixel of the bent picture shows the true picture from
#    the place r^2 * k further out (k > 0: pincushion, k < 0: barrel), with
#    places measured from the middle in units of the half-diagonal, so the
#    same k bends a picture the same way at any size — the error does not
#    depend on a set resolution. What comes out of each bending is the pair
#    the error concept learns from, and its origin: the bent picture, the
#    true picture (the positive — the same for every error), and the bend
#    itself, how far and which way every pixel was moved (the negative's
#    point of origin, the error's own pattern).
#  User intention (Andrew, 2026-10-26): "start with image to image through
#    distortion as training ... treat it as a problem, an error"; "each one
#    of those areas of error is a concept ... the positive should be the
#    correct image, perfect, and the other one, negative, should be a point
#    of origin"; "we don't even have a clear point of resolution of reality
#    we just need to be able to adapt"; "Just break them into concepts and
#    fight it from two fronts reality vs known concepts". BUILD_LOG 680.
# ============================================================================
"""Lens bending made exactly: the bent picture, the true picture, and the bend."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass
class BentPair:
    """Intention: one exact lesson — the bent picture, the true picture, the bend (rows, columns moved per pixel), and its strength."""

    bent: np.ndarray
    true: np.ndarray
    bend: np.ndarray
    strength: float


class LensBend:
    """Intention: where each pixel of a bent picture looks in the true picture, for a strength k, at any size."""

    def __init__(self, strength: float) -> None:
        self.strength = float(strength)

    def bend(self, high: int, wide: int) -> np.ndarray:
        """Intention: for every pixel, how far (rows, columns) it looks away from itself into the true picture."""
        half = 0.5 * float(np.hypot(high - 1, wide - 1))
        yy, xx = np.mgrid[0:high, 0:wide].astype(np.float64)
        y = (yy - (high - 1) / 2.0) / half
        x = (xx - (wide - 1) / 2.0) / half
        scale = self.strength * (x * x + y * y)
        return np.stack([y * scale * half, x * scale * half])


class Bender:
    """Intention: a true picture bent by a lens, exactly — each pixel read from where the bend says, between pixels by straight-line blending."""

    def bent(self, true: np.ndarray, strength: float) -> BentPair:
        """Intention: the exact lesson for one picture (channels first, values 0..1) at one strength."""
        true = np.asarray(true, dtype=np.float64)
        channels, high, wide = true.shape
        bend = LensBend(strength).bend(high, wide)
        yy, xx = np.mgrid[0:high, 0:wide].astype(np.float64)
        rows, cols = yy + bend[0], xx + bend[1]
        bent = read_planes(true, rows, cols)
        return BentPair(bent=bent, true=true, bend=bend, strength=float(strength))


def _read(plane: np.ndarray, rows: np.ndarray, cols: np.ndarray) -> np.ndarray:
    """Intention: a plane read at places between pixels (straight-line blending); outside the picture reads as its nearest edge."""
    return read_planes(np.asarray(plane)[None], rows, cols)[0]


def read_planes(planes: np.ndarray, rows: np.ndarray, cols: np.ndarray) -> np.ndarray:
    """Intention: every plane of a (channels, high, wide) picture read at the same places between pixels, at once.

    Intention (BUILD_LOG 1000): the places are the same for every channel, so where each lands between pixels — the
    clipping, the whole part, the fraction — is worked out once and used for all of them, instead of once per
    channel. Measured: a lesson's reads were the biggest part of its time (0.99 s of 1.75 s at half size), and the
    same index work was done three times over. The answer is exactly what `_read` gave plane by plane.
    """
    planes = np.asarray(planes)
    high, wide = planes.shape[-2:]
    flat = planes.reshape(planes.shape[0], -1)
    r = np.clip(rows, 0.0, high - 1.0)
    c = np.clip(cols, 0.0, wide - 1.0)
    # Intention: the whole part — the places are never below nought after the clip, so the cast is the floor.
    r0, c0 = r.astype(np.intp), c.astype(np.intp)
    r1, c1 = np.minimum(r0 + 1, high - 1), np.minimum(c0 + 1, wide - 1)
    fr, fc = r - r0, c - c0
    # Intention: the four corners taken from the planes laid flat, by one index each — measured 2-3x quicker than
    # indexing rows and columns separately, and the same numbers.
    top = np.take(flat, r0 * wide + c0, axis=1) * (1 - fc) + np.take(flat, r0 * wide + c1, axis=1) * fc
    bottom = np.take(flat, r1 * wide + c0, axis=1) * (1 - fc) + np.take(flat, r1 * wide + c1, axis=1) * fc
    return top * (1 - fr) + bottom * fr
