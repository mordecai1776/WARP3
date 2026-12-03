# WARP3/projects/behemoth_eye/eye/ladder/flower_attention.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/ladder/flower_attention.py
#  Used by   : eye/ladder/tests/test_flower_attention.py (first; the Eye's
#              reading and drawing next).
#  Uses      : eye/ladder/flower_areas.py (FlowerLattice, CircleAverages,
#              ANGLES), pairs/pop_pair.py, pairs/fronts.py; numpy, torch;
#              (stdlib) math.
#  Description:
#    The attention that folds the flower-of-life views into the picture.
#    Every pixel is seen by every circle that covers it: eight angles times
#    each circle size, each circle's centre a point of view with the average
#    of its circle. A tiny PopUp pair (the attention, "flower attention")
#    reads what each view is — its average, how far its centre is from the
#    pixel, its size, its angle, and how far it stands from the pixel's other
#    views — and answers how much it should count. The pixel is the views
#    weighted by those answers. It never sees the true pixel when it
#    answers. It is taught by matching values against the full-resolution
#    picture itself: each view should have counted by how near its average
#    came to the true pixel (exp(-off / SHARPNESS)), so the views that were
#    right are the ones it learns to trust. Pictures are taught at random
#    pixels, a set number a lesson, so every size costs the same.
#  User intention (Andrew, 2026-10-26): "this is where the intention
#    mechanism should kick in place. We need to make a training system to let
#    it learn what the actual picture of the highest resolution looks like
#    from this system that has the power of this point in its place." "The
#    center of each circle should act as a different point of view."
#    BUILD_LOG 680.
# ============================================================================
"""The flower attention: each circle centre a point of view, weighted by a learned attention, taught by the full-resolution picture."""
from __future__ import annotations

import math

import numpy as np
import torch

from ...pairs.fronts import VECTOR
from ...pairs.pop_pair import PopPair
from .flower_areas import ANGLES, CircleAverages, FlowerLattice

# Intention: the circle sizes every pixel is seen at, small to large (each double the one before).
RADII = (2.0, 4.0, 8.0, 16.0)
# Intention: how quickly a view's taught weight falls with how far its average is from the true pixel (0..1 colour units).
SHARPNESS = 0.05
# Intention: pixels taught per picture in one lesson.
PIXELS_A_LESSON = 2048


class PixelViews:
    """Intention: for given pixels, every circle that covers each one — its average and what kind of view it is."""

    def __init__(self, picture: np.ndarray, radii=RADII, angles=ANGLES) -> None:
        """Intention: the circle averages worked out once per size for the whole picture."""
        self.picture = np.asarray(picture, dtype=np.float64)
        self.radii, self.angles = tuple(radii), tuple(angles)
        self.averages = [CircleAverages(r).everywhere(self.picture) for r in self.radii]

    @property
    def width(self) -> int:
        """Intention: how many numbers describe one view."""
        return 2 * self.picture.shape[0] + 1 + len(self.radii) + len(self.angles)

    def at(self, pixels: np.ndarray) -> tuple:
        """Intention: (rows, owner, values) — one row per view, which pixel it belongs to, and its circle average."""
        pixels = np.asarray(pixels, dtype=np.int64)
        high, wide = self.picture.shape[1:]
        owners, values, kinds = [], [], []
        for s, r in enumerate(self.radii):
            for a, angle in enumerate(self.angles):
                owner, centre, near = _covering(pixels, r, angle, high, wide)
                owners.append(owner)
                values.append(self.averages[s][:, centre[:, 0], centre[:, 1]].T)
                kind = np.zeros((len(owner), 1 + len(self.radii) + len(self.angles)))
                kind[:, 0] = near
                kind[:, 1 + s] = 1.0
                kind[:, 1 + len(self.radii) + a] = 1.0
                kinds.append(kind)
        owner, values, kinds = np.concatenate(owners), np.concatenate(values), np.concatenate(kinds)
        mean = _per_owner_mean(values, owner, len(pixels))
        rows = np.concatenate([values, values - mean[owner], kinds], axis=1)
        return rows, owner, values


class FlowerAttention:
    """Intention: the attention pair — how much each point of view counts — and the pixels folded from it."""

    def __init__(self, width: int, device: str = "") -> None:
        """Intention: a PopUp pair, born small like every pair, answering one weight per view (and its opposite, as a pair needs two)."""
        self.pair = PopPair("flower attention", ["counts", "does not"], VECTOR, device, width=int(width))

    def weights(self, rows: np.ndarray) -> np.ndarray:
        """Intention: each view's weight, 0..1, read from what kind of view it is."""
        with torch.no_grad():
            said = self.pair.read_values(torch.from_numpy(rows).float())[:, 0].numpy()
        return np.clip((said + 1.0) / 2.0, 1e-6, 1.0)

    def folded(self, rows: np.ndarray, owner: np.ndarray, values: np.ndarray, count: int) -> np.ndarray:
        """Intention: each pixel as its views weighted by the attention (channels last)."""
        w = self.weights(rows)
        total = np.zeros((count, values.shape[1]))
        np.add.at(total, owner, values * w[:, None])
        weight = np.zeros(count)
        np.add.at(weight, owner, w)
        return total / np.maximum(weight, 1e-12)[:, None]

    def learn(self, views: PixelViews, pixels: np.ndarray, passes: int = 2) -> dict:
        """Intention: one lesson — each view taught the weight it should have had, from how near its average came to the true pixel."""
        rows, owner, values = views.at(pixels)
        truth = views.picture[:, pixels[:, 0], pixels[:, 1]].T
        off = np.abs(values - truth[owner]).mean(axis=1)
        should = np.exp(-off / SHARPNESS)
        wanted = torch.from_numpy(np.stack([2.0 * should - 1.0, 1.0 - 2.0 * should], axis=1)).float()
        inputs = torch.from_numpy(rows).float()
        said = {}
        for _ in range(int(passes)):
            said = self.pair.learn_values(inputs, wanted)
        return {"views": int(len(rows)), "loss": float((said.get("normal") or {}).get("loss", 0.0))}


class FoldedPicture:
    """Intention: a whole picture folded back, a band of rows at a time, so a full-size picture never holds all its views at once."""

    def __init__(self, attention: FlowerAttention, band: int = 16) -> None:
        self.attention, self.band = attention, int(band)

    def made(self, views: PixelViews) -> np.ndarray:
        """Intention: every pixel folded from its views (channels first)."""
        channels, high, wide = views.picture.shape
        out = np.zeros((channels, high, wide))
        cols = np.arange(wide)
        for top in range(0, high, self.band):
            rows_here = np.arange(top, min(top + self.band, high))
            pixels = np.stack(np.meshgrid(rows_here, cols, indexing="ij"), axis=-1).reshape(-1, 2)
            rows, owner, values = views.at(pixels)
            folded = self.attention.folded(rows, owner, values, len(pixels))
            out[:, rows_here[0]:rows_here[-1] + 1, :] = folded.T.reshape(channels, len(rows_here), wide)
        return out


def _covering(pixels: np.ndarray, r: float, angle: float, high: int, wide: int) -> tuple:
    """Intention: for each pixel, the lattice centres (on pixels, inside the picture) whose circle covers it — (owner, centre, nearness 0..1)."""
    lattice = FlowerLattice(r, angle)
    c, s = math.cos(angle), math.sin(angle)
    py = pixels[:, 0] - (high - 1) / 2.0
    px = pixels[:, 1] - (wide - 1) / 2.0
    x = px * c + py * s
    y = -px * s + py * c
    b0 = np.floor(y / (r * math.sqrt(3.0) / 2.0)).astype(np.int64)
    owners, centres, nears = [], [], []
    for db in range(-2, 3):
        b = b0 + db
        a0 = np.floor(x / r - 0.5 * b).astype(np.int64)
        for da in range(-2, 3):
            a = a0 + da
            lx = r * (a + 0.5 * b)
            ly = r * (math.sqrt(3.0) / 2.0) * b
            row = np.rint((high - 1) / 2.0 + (lx * s + ly * c)).astype(np.int64)
            col = np.rint((wide - 1) / 2.0 + (lx * c - ly * s)).astype(np.int64)
            d = np.hypot(row - pixels[:, 0], col - pixels[:, 1])
            keep = (d <= r) & (row >= 0) & (row < high) & (col >= 0) & (col < wide)
            idx = np.nonzero(keep)[0]
            owners.append(idx)
            centres.append(np.stack([row[idx], col[idx]], axis=1))
            nears.append(1.0 - d[idx] / r)
    del lattice
    return np.concatenate(owners), np.concatenate(centres), np.concatenate(nears)


def _per_owner_mean(values: np.ndarray, owner: np.ndarray, count: int) -> np.ndarray:
    """Intention: each pixel's plain mean of its views (what each view is compared with)."""
    total = np.zeros((count, values.shape[1]))
    np.add.at(total, owner, values)
    n = np.bincount(owner, minlength=count).astype(np.float64)
    return total / np.maximum(n, 1.0)[:, None]
