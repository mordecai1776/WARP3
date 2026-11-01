# WARP/projects/SINGLE_POINT_OF_TRUTH/_retired_code/noise_line_families.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/_retired_code/
#              noise_line_families.py
#  Used by   : nothing. Retired 2026-07-26.
#  Uses      : numpy (as it did when live).
#  Description:
#    THE VOID FAMILIES THAT DRAW LINES, kept whole rather than deleted.
#
#    `stripes` and `cellular` were in the void mixture for a good reason at the
#    time: the void had to be the COMPLETE negative, so that "has orientation"
#    and "has hard edges" could not by themselves say "this is not the truth".
#    With a photographed object as the target that was the right call.
#
#    The target is now the OUTLINE OF A PLATONIC SOLID, and Andrew's
#    specification for the field it sits in is explicit — random in every way
#    "that includes no lines". A void that draws oriented bands and straight
#    Voronoi boundaries is putting the target's own primitive into the
#    background, at an amount nobody chose. The pattern zone now carries the
#    line structure instead, where its frequency is a declared parameter.
#
#    `phase_scramble` went with them for a different reason: it needed a real
#    photograph as its amplitude source, and there are no photographs in this
#    experiment any more. Without a source it silently fell back to pink, so it
#    was a family in name only.
#
#  User intention (Andrew 2026-07-26):
#    "the background that should be random in every way that includes no lines
#    and the colors should be even in there randomness."
# ============================================================================
from __future__ import annotations

import numpy as np


def _norm(a):
    a = a.astype(np.float32)
    lo, hi = float(a.min()), float(a.max())
    if hi - lo < 1e-9:
        return np.zeros_like(a, dtype=np.float32)
    return (2.0 * (a - lo) / (hi - lo) - 1.0).astype(np.float32)


def _stripes(rng, c, h, w):
    """Oriented bands at a random angle/frequency/phase."""
    ang = float(rng.uniform(0, np.pi))
    freq = float(rng.uniform(2.0, 24.0))
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
    proj = (xs * np.cos(ang) + ys * np.sin(ang)) / max(h, w)
    out = np.empty((c, h, w), np.float32)
    for i in range(c):
        out[i] = np.sin(2 * np.pi * freq * proj + float(rng.uniform(0, 2 * np.pi)))
    return out


def _cellular(rng, c, h, w, sites=24):
    """Piecewise-constant Voronoi regions: real edges, flat interiors."""
    py = rng.integers(0, h, size=sites)
    px = rng.integers(0, w, size=sites)
    vals = rng.uniform(-1.0, 1.0, size=(c, sites)).astype(np.float32)
    ys, xs = np.mgrid[0:h, 0:w]
    d = (ys[None] - py[:, None, None]) ** 2 + (xs[None] - px[:, None, None]) ** 2
    idx = np.argmin(d, axis=0)
    return np.stack([vals[i][idx] for i in range(c)]).astype(np.float32)


def _phase_scramble(rng, c, h, w, source=None):
    """A real image with randomised Fourier phase. Needs a photograph; there
    are none left in the experiment, so this always fell through to pink."""
    if source is None:
        return None
    src = source
    if src.shape[1] != h or src.shape[2] != w:
        yi = np.linspace(0, src.shape[1] - 1, h).astype(int)
        xi = np.linspace(0, src.shape[2] - 1, w).astype(int)
        src = src[:, yi][:, :, xi]
    out = np.empty((c, h, w), np.float32)
    for i in range(c):
        sp = np.fft.fft2(src[i % src.shape[0]])
        ph = rng.uniform(0, 2 * np.pi, size=(h, w))
        out[i] = _norm(np.real(np.fft.ifft2(np.abs(sp) * np.exp(1j * ph))))
    return out
