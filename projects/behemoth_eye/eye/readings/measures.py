# WARP3/projects/behemoth_eye/eye/readings/measures.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/readings/measures.py
#  Used by   : eye/picture_head/head_readings.py (put on the shared shelf),
#              readings/tests/test_measures.py.
#  Uses      : numpy.
#  Description:
#    Readings measured straight from the picture, so they are always known:
#      * Edges: how much of the picture is edge, how strong, how straight
#        (each edge's direction agreeing with its neighbours'), and how much
#        of it lies level or upright.
#      * Taken as: signs a picture was a video frame and not a photograph —
#        interlacing (every other row from another moment), a video size
#        (1920 x 1080 and the rest), black bars (letterbox), and the 16-pixel
#        blocks video coding leaves (stronger than JPEG's 8).
#    Each number is -1..1, as every shared reading is.
#  User intention (Andrew, 2026-10-28 19:28): "it needs to be able to sit
#    there and run like previous ones of that in there, like edges or
#    different alterations that can happen, different signs that was taken as
#    a picture or as a video, then work from there." BUILD_LOG 883.
# ============================================================================
"""Readings measured from the picture itself: its edges, and signs it was a video frame."""
from __future__ import annotations

import math

import numpy as np

# Intention: a step in brightness (0..1) at least this big is an edge.
EDGE_STEP = 0.1
# Intention: how near level or upright (degrees) an edge must be to count as either.
LEVEL_WITHIN = 10.0
# Intention: the sizes video comes in (high, wide).
VIDEO_SIZES = ((2160, 3840), (1440, 2560), (1080, 1920), (720, 1280), (576, 720), (480, 720), (480, 640),
               (360, 640), (240, 320))
# Intention: a row or column this dark and this even is part of a black bar.
BAR_DARK, BAR_EVEN = 0.06, 0.02


def known(value: float) -> dict:
    """Intention: one measured number, always known."""
    return {"known": True, "sure": 1.0, "value": round(float(np.clip(value, -1.0, 1.0)), 4)}


def _grey(picture) -> np.ndarray:
    """Intention: the picture's brightness, 0..1."""
    p = np.clip(np.asarray(picture, dtype=np.float64), 0.0, 1.0)
    return p.mean(axis=0) if p.ndim == 3 else p


class EdgeMeasure:
    """Intention: the picture's edges as four numbers."""

    numbers = ("edge share", "edge strength", "straight", "level or upright")

    def read(self, picture, told=None) -> dict:
        """Intention: how much is edge, how strong, how straight, how level — each -1..1."""
        g = _grey(picture)
        if min(g.shape) < 3:
            return {n: {"known": False, "sure": 0.0, "why": "too small to have edges"} for n in self.numbers}
        gy, gx = np.gradient(g)
        size = np.hypot(gx, gy)
        on = size > EDGE_STEP / 2.0
        share = float(on.mean())
        out = {"edge share": known(math.tanh(share * 5.0) * 2.0 - 1.0),
               "edge strength": known(math.tanh(float(size[on].mean()) * 5.0) * 2.0 - 1.0 if on.any() else -1.0)}
        if not on.any():
            out["straight"] = {"known": False, "sure": 0.0, "why": "no edges"}
            out["level or upright"] = {"known": False, "sure": 0.0, "why": "no edges"}
            return out
        # Intention: straightness as the edges' direction agreeing in 3 x 3 neighbourhoods (the structure tensor's
        # coherence), weighed by edge strength.
        xx, yy, xy = _box(gx * gx), _box(gy * gy), _box(gx * gy)
        coherence = np.sqrt((xx - yy) ** 2 + 4.0 * xy ** 2) / (xx + yy + 1e-12)
        out["straight"] = known(float((coherence * size)[on].sum() / size[on].sum()) * 2.0 - 1.0)
        angle = np.degrees(np.arctan2(gy[on], gx[on])) % 90.0
        level = (angle <= LEVEL_WITHIN) | (angle >= 90.0 - LEVEL_WITHIN)
        out["level or upright"] = known(float(level.mean()) * 2.0 - 1.0)
        return out


class TakenAs:
    """Intention: signs a picture was a video frame — four numbers, high for video."""

    numbers = ("interlaced", "video size", "black bars", "16-pixel blocks")

    def read(self, picture, told=None) -> dict:
        """Intention: each sign, -1 (none) .. 1 (strong)."""
        g = _grey(picture)
        high, wide = g.shape
        return {"interlaced": known(self._interlaced(g)), "video size": known(1.0 if (high, wide) in VIDEO_SIZES else -1.0),
                "black bars": known(self._bars(g) * 2.0 - 1.0), "16-pixel blocks": known(self._blocks(g))}

    @staticmethod
    def _interlaced(g: np.ndarray) -> float:
        """Intention: every other row from another moment — rows differ from the two around them far more than columns
        do from theirs (log of the ratio, squashed)."""
        if min(g.shape) < 4:
            return 0.0
        rows = np.abs(g[1:-1] - (g[:-2] + g[2:]) / 2.0).mean()
        cols = np.abs(g[:, 1:-1] - (g[:, :-2] + g[:, 2:]) / 2.0).mean()
        return math.tanh(math.log((rows + 1e-6) / (cols + 1e-6)))

    @staticmethod
    def _bars(g: np.ndarray) -> float:
        """Intention: the share of the picture in dark, even bars along its top and bottom, or its sides."""
        def run(lines) -> int:
            n = 0
            for line in lines:
                if line.mean() > BAR_DARK or line.std() > BAR_EVEN:
                    break
                n += 1
            return n
        high, wide = g.shape
        across = (run(g) + run(g[::-1])) / float(high)
        down = (run(g.T) + run(g.T[::-1])) / float(wide)
        return float(min(1.0, max(across, down)))

    @staticmethod
    def _blocks(g: np.ndarray) -> float:
        """Intention: steps at every 16th column and row, against steps at the 8th ones between them (JPEG's grid)."""
        dx, dy = np.abs(np.diff(g, axis=1)), np.abs(np.diff(g, axis=0))
        def at(step: int, skip: int = 0) -> float:
            cols = [c for c in range(step - 1, dx.shape[1], step) if not skip or (c + 1) % skip]
            rows = [r for r in range(step - 1, dy.shape[0], step) if not skip or (r + 1) % skip]
            got = [dx[:, cols].mean()] if cols else []
            got += [dy[rows].mean()] if rows else []
            return float(np.mean(got)) if got else 0.0
        sixteen, eight = at(16), at(8, skip=16)
        everywhere = float((dx.mean() + dy.mean()) / 2.0)
        return math.tanh(math.log((sixteen + 1e-6) / (max(eight, everywhere) + 1e-6)) * 2.0)


def _box(a: np.ndarray) -> np.ndarray:
    """Intention: each value's 3 x 3 neighbourhood mean (edges repeated)."""
    p = np.pad(a, 1, mode="edge")
    return sum(p[i:i + a.shape[0], j:j + a.shape[1]] for i in range(3) for j in range(3)) / 9.0
