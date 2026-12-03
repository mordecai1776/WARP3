# WARP3/projects/behemoth_eye/eye/readings/edge_bend.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/readings/edge_bend.py
#  Used by   : eye/picture_head/head_readings.py (on the shared shelf as
#              "edge bend"), readings/tests/test_edge_bend.py.
#  Uses      : numpy, eye/errors/lens_bending.py (_read — bilinear reads).
#  Description:
#    Edges in the lower form, with the sub-equation. A lens's bend is
#    invisible over a few pixels (about 0.05 px over 9) but plain over a
#    long reach (about 6 px over 100), so each edge is followed a long way:
#    from strong edge pixels spread over the whole picture, step along the
#    edge, at each step find the edge again across it (to a part of a
#    pixel), until it fades. A straight line in the world, bent by the lens,
#    is a curve q = p (1 + k1 r^2 + k2 r^4) + the tilt terms (p1, p2) — so
#    how each followed edge leaves its own straight line is linear in
#    (k1, k2, p1, p2). Each edge's own line is taken out (its offset and
#    slope are its own), and what is left of every edge on the whole
#    surface is solved together for the lens's four numbers (least squares:
#    the sub-equation; with exact edges it gives the lens back). Said as
#    numbers on the lens's own scale, known only when enough long edges
#    were followed and the fit explains enough of how they bend.
#  User intention (Andrew, 2026-10-28 18:01-18:02): "set up a concept network
#    for that part of the system itself ... some sort of sub-equation that we
#    can use with the current structure ... an estimate that we can learn from
#    and get an average from the flower of method pattern ... it practically
#    covers the entire surface"; "edges might need to be brought in to the
#    lower form as well"; (20:41) "just get it all in there". BUILD_LOG 892.
# ============================================================================
"""The lens read from long followed edges, by one sub-equation over the whole surface."""
from __future__ import annotations

import math

import numpy as np

from ..errors.lens_bending import _read

# Intention: the longest side it reads at (bigger pictures are read smaller; a bend is a share of the picture).
LONGEST = 768
# Intention: how many edges it starts following, and the steepness (brightness step) an edge needs.
SEEDS, STEEP = 400, 0.08
# Intention: how far each edge is followed each way, as a share of the half-diagonal (the long reach).
REACH = 0.35
# Intention: an edge followed fewer points than this is too short to show a bend.
SHORTEST = 24
# Intention: and it must reach this share of the half-diagonal (a short edge between crossings wobbles more than it bends).
SHORTEST_SHARE = 0.12
# Intention: the most an edge may be off its own straight line (pixels, root mean square) to be read.
WOBBLE = 1.2
# Intention: how many edges, and how much of their bending explained, it needs to say it knows.
FEWEST_EDGES, EXPLAINED = 12, 0.15
# Intention: the lens's numbers on the lens maker's own scale (errors/makers.py LENS_SCALES: k1, k2, p1, p2).
SCALES = (0.35, 0.7, 0.0525, 0.0525)


class EdgeBend:
    """Intention: the lens's four numbers from the picture's long edges."""

    numbers = ("main bend", "second bend", "tilt down", "tilt across", "edges", "explained")

    def read(self, picture, told=None) -> dict:
        """Intention: each number -1..1, known only when enough long edges were followed and the fit explains them."""
        grey = _grey_small(picture)
        lines = self.follow(grey)
        got = self.solve(lines, grey.shape)
        if got is None or got["edges"] < FEWEST_EDGES or got["explained"] < EXPLAINED:
            why = "too few long edges to follow" if got is None or got["edges"] < FEWEST_EDGES else "the edges' bending is not a lens's"
            return {n: {"known": False, "sure": 0.0, "why": why} for n in self.numbers}
        values = [v / s for v, s in zip(got["lens"], SCALES)]
        values += [math.tanh(got["edges"] / 100.0), got["explained"] * 2.0 - 1.0]
        sure = float(min(1.0, got["explained"]))
        return {n: {"known": True, "sure": round(sure, 4), "value": round(float(np.clip(v, -1.0, 1.0)), 4)}
                for n, v in zip(self.numbers, values)}

    def follow(self, grey: np.ndarray) -> list:
        """Intention: (n, 2) row, column points of each edge followed both ways from its seed (to a part of a pixel)."""
        high, wide = grey.shape
        gy, gx = np.gradient(grey)
        size = np.hypot(gx, gy)
        size[[0, -1], :] = 0.0
        size[:, [0, -1]] = 0.0
        strong = np.argwhere(size > STEEP)
        if len(strong) == 0:
            return []
        pick = strong[np.random.default_rng(0).choice(len(strong), min(SEEDS, len(strong)), replace=False)]
        reach = int(REACH * 0.5 * math.hypot(high - 1, wide - 1))
        lines = []
        for way in (1.0, -1.0):
            lines.append(self._walk(pick.astype(np.float64), gx, gy, size, reach, way))
        out = []
        for i in range(len(pick)):
            back, ahead = lines[1][i], lines[0][i]
            points = np.concatenate([back[::-1], ahead[1:]]) if len(back) and len(ahead) else (back if len(back) else ahead)
            if len(points) >= max(SHORTEST, SHORTEST_SHARE * 0.5 * math.hypot(high - 1, wide - 1)):
                out.append(points)
        return out

    @staticmethod
    def _walk(start: np.ndarray, gx, gy, size, reach: int, way: float) -> list:
        """Intention: every seed's edge followed one way, one pixel a step, found again across itself each step."""
        high, wide = size.shape
        at = start.copy()
        normal = np.stack([_read(gy, at[:, :1], at[:, 1:])[:, 0], _read(gx, at[:, :1], at[:, 1:])[:, 0]], axis=1)
        normal /= np.linalg.norm(normal, axis=1, keepdims=True) + 1e-12
        along = np.stack([-normal[:, 1], normal[:, 0]], axis=1) * way
        alive = np.ones(len(at), dtype=bool)
        trail = [[p.copy()] for p in at]
        for _ in range(reach):
            ahead = at + along
            offsets = np.arange(-2.0, 3.0)
            places = ahead[:, None, :] + offsets[None, :, None] * normal[:, None, :]
            across = _read(size, places[..., 0], places[..., 1])
            best = np.argmax(across, axis=1)
            mid = np.clip(best, 1, 3)
            left, centre, right = (across[np.arange(len(at)), mid + d] for d in (-1, 0, 1))
            shift = np.clip(0.5 * (left - right) / (left - 2.0 * centre + right - 1e-12), -0.5, 0.5)
            found = ahead + ((mid - 2) + shift)[:, None] * normal
            inside = (found[:, 0] > 1) & (found[:, 0] < high - 2) & (found[:, 1] > 1) & (found[:, 1] < wide - 2)
            alive &= inside & (across[np.arange(len(at)), mid] > STEEP * 0.6) & (np.abs(mid - best) == 0)
            if not alive.any():
                break
            new_normal = np.stack([_read(gy, found[:, :1], found[:, 1:])[:, 0], _read(gx, found[:, :1], found[:, 1:])[:, 0]], axis=1)
            new_normal /= np.linalg.norm(new_normal, axis=1, keepdims=True) + 1e-12
            new_normal *= np.sign((new_normal * normal).sum(axis=1, keepdims=True) + 1e-12)
            turned = np.abs((new_normal * normal).sum(axis=1)) < 0.9
            alive &= ~turned
            for i in np.flatnonzero(alive):
                trail[i].append(found[i].copy())
            at = np.where(alive[:, None], found, at)
            normal = np.where(alive[:, None], new_normal, normal)
            along = np.stack([-normal[:, 1], normal[:, 0]], axis=1) * way
            along *= np.sign((along * (found - at + along)).sum(axis=1, keepdims=True) + 1e-12)
        return [np.array(t) for t in trail]

    @staticmethod
    def solve(lines: list, shape: tuple):
        """Intention: the sub-equation — how every edge leaves its own straight line, solved for (k1, k2, p1, p2)."""
        if not lines:
            return None
        high, wide = shape
        half = 0.5 * math.hypot(high - 1, wide - 1)
        rows, wanted = [], []
        for points in lines:
            y = (points[:, 0] - (high - 1) / 2.0) / half
            x = (points[:, 1] - (wide - 1) / 2.0) / half
            centre = np.array([y.mean(), x.mean()])
            spread = np.stack([y, x], axis=1) - centre
            _, _, vt = np.linalg.svd(spread, full_matrices=False)
            tangent, n = vt[0], vt[1]
            s = spread @ tangent
            e = spread @ n
            # Intention: an edge more than WOBBLE pixels off its own line (spread, at the size read) is not a straight
            # world edge bent a little by a lens — it is a curve, or the follow wandered; it is left out.
            if float(np.sqrt(np.mean(e * e))) * half > WOBBLE:
                continue
            r2 = x * x + y * y
            # Intention: q = p + k1 p r^2 + k2 p r^4 + p1 (2xy, r^2 + 2y^2)[as (dx, dy)] + p2 (r^2 + 2x^2, 2xy)
            # along the edge's normal (n is (down, across)); the truth's edge is straight, so e + this = a line.
            a1 = n[0] * y * r2 + n[1] * x * r2
            a2 = n[0] * y * r2 * r2 + n[1] * x * r2 * r2
            a3 = n[0] * (r2 + 2 * y * y) + n[1] * (2 * x * y)
            a4 = n[0] * (2 * x * y) + n[1] * (r2 + 2 * x * x)
            basis = np.stack([np.ones_like(s), s, s * s * 0.0], axis=1)[:, :2]
            project = np.eye(len(s)) - basis @ np.linalg.pinv(basis)
            rows.append(np.stack([project @ a for a in (a1, a2, a3, a4)], axis=1))
            wanted.append(-(project @ e))
        if len(rows) < 3:
            return {"lens": [0.0, 0.0, 0.0, 0.0], "edges": len(rows), "explained": 0.0}
        # Intention: a world edge that is itself curved (an arch, a cable, a face) bends any way; each edge's own main
        # bend is read alone, and only the edges that agree with the weighted middle of them all (within the middle
        # half's spread) go into the sub-equation — the surface's average, not its loudest curve.
        own = np.array([float(r[:, 0] @ w) / max(float(r[:, 0] @ r[:, 0]), 1e-18) for r, w in zip(rows, wanted)])
        weight = np.array([float(r[:, 0] @ r[:, 0]) for r in rows])
        middle = _weighted_median(own, weight)
        q1, q3 = _weighted_median(own, weight, 0.25), _weighted_median(own, weight, 0.75)
        keep = np.abs(own - middle) <= max(q3 - q1, 1e-6)
        if keep.sum() < 3:
            return {"lens": [middle, 0.0, 0.0, 0.0], "edges": int(keep.sum()), "explained": 0.0}
        a = np.concatenate([r for r, k in zip(rows, keep) if k])
        b = np.concatenate([w for w, k in zip(wanted, keep) if k])
        lens, *_ = np.linalg.lstsq(a, b, rcond=None)
        left = b - a @ lens
        explained = 1.0 - float((left ** 2).sum()) / max(float((b ** 2).sum()), 1e-18)
        return {"lens": [float(v) for v in lens], "edges": int(keep.sum()), "explained": max(0.0, explained)}


def _weighted_median(values: np.ndarray, weights: np.ndarray, at: float = 0.5) -> float:
    """Intention: the value at share `at` of the total weight, values in order."""
    order = np.argsort(values)
    cumulative = np.cumsum(weights[order])
    return float(values[order][np.searchsorted(cumulative, at * cumulative[-1])]) if len(values) else 0.0


def _grey_small(picture) -> np.ndarray:
    """Intention: the picture's brightness, read at LONGEST at most (by averaging blocks)."""
    p = np.clip(np.asarray(picture, dtype=np.float64), 0.0, 1.0)
    g = p.mean(axis=0) if p.ndim == 3 else p
    step = int(math.ceil(max(g.shape) / float(LONGEST)))
    if step > 1:
        h, w = (g.shape[0] // step) * step, (g.shape[1] // step) * step
        g = g[:h, :w].reshape(h // step, step, w // step, step).mean(axis=(1, 3))
    return g
