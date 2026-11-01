# WARP2/projects/behemoth_eye/eye/readings/plumb_line.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/readings/plumb_line.py
#  Used by   : eye/picture_head/head_readings.py (on the shared shelf as
#              "straight lines"), readings/tests/test_measures.py.
#  Uses      : numpy.
#  Description:
#    The straight-line reading (plumb-line, Hough entropy): a lens turns a
#    straight edge's pixels to many slightly different angles; undone with the
#    right bend they line up again. The picture's strongest edges are taken,
#    each edge's direction is carried through every candidate bend, and how
#    spread the directions are (their entropy) is measured; the bend where they
#    spread least is the reading. Said as numbers for the reading pair: that
#    bend, how much it lines the edges up, how sharp the best is, which way a
#    faint bend leans, how much edge there is, and how spread they were.
#    A picture with few edges or no straight ones gives a small drop — it is
#    unsure, and it says unknown.
#    Tried in build 876 inside the lens pair's reading and measured no gain
#    there, so it was set aside (archive/2026-10-28_faint_bend/
#    tried_not_wired/); back as a shared reading (BUILD_LOG 886), where each
#    network's activation layer finds whether it helps it.
#  User intention (Andrew, 2026-10-28): "then lets do all of them" — the
#    straight-line cue (design/research/FAINT_LENS_BEND.md); "make sure we
#    didnt throw out any babies in the bathwater"; "overkill is fine though";
#    "it also needs to be able to run".
# ============================================================================
"""The straight-line reading: which bend lines a picture's edges up."""
from __future__ import annotations

import math

import numpy as np

# Intention: the bends tried (the lens model's k1), from strong barrel to strong pincushion, and the second terms tried
# with each (k2 — real lenses have one; with k1 alone, a real lens's edges never lined up, measured on a bent grid).
BENDS = np.linspace(-0.4, 0.4, 41)
SECONDS = np.linspace(-0.3, 0.3, 7)
# Intention: how many of the strongest edge pixels are read, and the direction bins (over half a turn).
EDGES, BINS = 3000, 72
# Intention: how many numbers it gives.
WIDTH = 7
# Intention: a drop (share of the spread taken away by the best bend) under this is unsure.
SURE_DROP = 0.01


class PlumbLine:
    """Intention: the bend that lines a picture's edges up, and how sure that is."""

    def spread(self, picture: np.ndarray) -> tuple:
        """Intention: (BENDS, entropy at each — at its best second term, the best second term for each, how many edges
        were read) — the edges' direction spread for every bend."""
        p = np.clip(np.asarray(picture, dtype=np.float64), 0.0, 1.0)
        grey = p.mean(axis=0) if p.ndim == 3 else p
        high, wide = grey.shape
        gy, gx = np.gradient(grey)
        strength = np.hypot(gx, gy)
        strength[[0, -1], :] = 0.0
        strength[:, [0, -1]] = 0.0
        count = int(min(EDGES, max(0, int((strength > 1e-3).sum()))))
        if count < 20:
            return BENDS, np.full(len(BENDS), math.log(BINS)), np.zeros(len(BENDS)), count
        flat = np.argpartition(strength.ravel(), -count)[-count:]
        rows, cols = np.unravel_index(flat, strength.shape)
        half = 0.5 * math.hypot(high - 1, wide - 1)
        y = (rows - (high - 1) / 2.0) / half
        x = (cols - (wide - 1) / 2.0) / half
        weight = strength[rows, cols]
        # Intention: the edge runs across its gradient.
        tx, ty = -gy[rows, cols], gx[rows, cols]
        r2 = x * x + y * y
        dot = x * tx + y * ty
        out, seconds = [], []
        for k in BENDS:
            best, best_k2 = None, 0.0
            for k2 in SECONDS:
                # Intention: a bent picture's pixel at p came from p (1 + k r^2 + k2 r^4); a direction t there is
                # carried by that map's Jacobian: f t + f' (p . t) p, f = 1 + k r^2 + k2 r^4, f' = 2k + 4 k2 r^2.
                f = 1.0 + k * r2 + k2 * r2 * r2
                fd = 2.0 * k + 4.0 * k2 * r2
                ux, uy = f * tx + fd * dot * x, f * ty + fd * dot * y
                angle = np.mod(np.arctan2(uy, ux), math.pi)
                hist = np.bincount(np.minimum((angle / math.pi * BINS).astype(int), BINS - 1), weights=weight,
                                   minlength=BINS)
                share = hist / max(hist.sum(), 1e-12)
                share = share[share > 0]
                h = float(-(share * np.log(share)).sum())
                if best is None or h < best or (h == best and abs(k2) < abs(best_k2)):
                    best, best_k2 = h, float(k2)
            out.append(best)
            seconds.append(best_k2)
        return BENDS, np.array(out), np.array(seconds), count

    def of(self, picture: np.ndarray) -> np.ndarray:
        """Intention: (WIDTH,) near -1..1 — the best bend and its second term (over the largest tried), how much it lines the edges up,
        how sharp the best is, which way the spread leans at nought, how much edge there is, how spread it was."""
        return self._numbers(*self.spread(picture))

    @staticmethod
    def _numbers(bends, entropy, seconds, count) -> np.ndarray:
        """Intention: the WIDTH numbers from one spread (see `of`)."""
        at_nought = float(entropy[len(bends) // 2])
        best = int(np.argmin(entropy))
        drop = (at_nought - float(entropy[best])) / max(at_nought, 1e-9)
        around = entropy[max(0, best - 2): best + 3]
        sharp = (float(around.mean()) - float(entropy[best])) / max(at_nought, 1e-9)
        step = len(bends) // 20 or 1
        lean = (float(entropy[len(bends) // 2 + step]) - float(entropy[len(bends) // 2 - step])) / max(at_nought, 1e-9)
        return np.array([float(bends[best]) / float(np.abs(bends).max()), float(seconds[best]) / float(np.abs(SECONDS).max()),
                         math.tanh(drop * 20.0), math.tanh(sharp * 200.0),
                         math.tanh(lean * 200.0), math.tanh(count / EDGES * 2.0), at_nought / math.log(BINS) * 2.0 - 1.0])

    # Intention (BUILD_LOG 886): the names of its numbers on the shared shelf.
    numbers = ("best bend", "best second", "lines up", "sharp", "lean", "edge amount", "spread")

    def read(self, picture, told=None) -> dict:
        """Intention (BUILD_LOG 886): its numbers as a shared reading — known only when it is sure (the edges are
        worked out once)."""
        bends, entropy, seconds, count = self.spread(picture)
        at_nought = float(entropy[len(bends) // 2])
        sure = count >= 20 and (at_nought - float(entropy.min())) / max(at_nought, 1e-9) > SURE_DROP
        if not sure:
            return {n: {"known": False, "sure": 0.0, "why": "too few straight edges to line up"} for n in self.numbers}
        values = self._numbers(bends, entropy, seconds, count)
        return {n: {"known": True, "sure": 1.0, "value": round(float(np.clip(v, -1.0, 1.0)), 4)}
                for n, v in zip(self.numbers, values)}

    def sure(self, picture: np.ndarray) -> bool:
        """Intention: whether the straight-line reading is sure — enough edges, and the best bend lines them up by
        more than SURE_DROP of their spread."""
        bends, entropy, _, count = self.spread(picture)
        at_nought = float(entropy[len(bends) // 2])
        return count >= 20 and (at_nought - float(entropy.min())) / max(at_nought, 1e-9) > SURE_DROP
