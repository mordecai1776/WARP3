# WARP3/projects/behemoth_eye/eye/depth_painter.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/depth_painter.py
#  Used by   : eye/warp_eye.py (WarpEye.depth, saved as depth_action.pt; the
#              Eye's "depth" action), warp2/work/side/depth_lessons.py,
#              eye/tests/test_depth_action.py.
#  Uses      : eye/painter.py (Painter: coarse to fine by looks, its lessons
#              and drawing), pairs/pop_pair.py, pairs/fronts.py, eye/space.py,
#              ladder (glimpse.place, place_width), eye/concept_cycle.py
#              (sides_of); numpy, torch; (stdlib) math, dataclasses.
#  Description:
#    The depth map as an action pair of the Eye. It is the painter's way of
#    drawing — the whole picture first, then every look split into halves
#    down to single pixels — with one channel, depth, and its own pair
#    ("action:depth": two pop networks, one taught the values, one their
#    inverse). At each look it reads what the Eye sees in the photo there
#    (the Eye's own reading of every colour channel of the full-size
#    picture at that look), where the look is, and the depth drawn so far
#    there; it answers that look's depth values. It is taught by matching
#    values: at every look, the exact depth there.
#    Depth is kept 0..1 on a log scale from NEAREST to FARTHEST metres, so a
#    step of distance near the eye counts as much as a bigger one far away.
#  Correction (BUILD_LOG 666): `correct_depth` draws first, then teaches
#    every pixel toward the exact depth, weighted by its error.
#  User intention (Andrew, 2026-10-25): "per pixel correction weighted to
#    error"; "we need to have a exact depth map
#    dataset that we train on with the eye and learn it at full color and
#    resolution and have the depth map as a action network pair"; "it should
#    be just a matter of matching values"; "It should not be tacked on it
#    should be grown out of the eye with the simplest first". BUILD_LOG 659.
# ============================================================================
"""The depth map, drawn by an action pair of the Eye from what it sees."""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import torch

from ..pairs.fronts import VECTOR
from ..pairs.pop_pair import PopPair
from .concept_cycle import sides_of
from .ladder.glimpse import place, place_width, sample
from .ladder.levels import Levels
from .painter import PICTURE, Painter, looks_by_level
from .space import SPACE_WIDTH

# Intention: how many looks are read at once while drawing, so a full-size level never holds all its rows together.
CHUNK = 8192
# Intention: the metres depth is kept between (indoor and outdoor scenes); outside them it is held at the end.
NEAREST, FARTHEST = 0.25, 64.0
PHOTO_CHANNELS = 3


def depth_to_unit(metres: np.ndarray) -> np.ndarray:
    """Intention: metres to 0..1 on a log scale (NEAREST is 0, FARTHEST is 1)."""
    m = np.clip(np.asarray(metres, dtype=np.float64), NEAREST, FARTHEST)
    return np.log(m / NEAREST) / math.log(FARTHEST / NEAREST)


def unit_to_depth(unit: np.ndarray) -> np.ndarray:
    """Intention: 0..1 back to metres."""
    return NEAREST * np.exp(np.clip(np.asarray(unit, dtype=np.float64), 0.0, 1.0) * math.log(FARTHEST / NEAREST))


class PhotoSeen:
    """Intention: a photo as the Eye sees it, so each look of a depth drawing can read the Eye there."""

    # Intention: the Eye that reads and the photo in its sides, read once, with its size kept for each look.
    def __init__(self, eye, taken) -> None:
        self.eye = eye
        self.sides = sides_of(taken)
        self.size = tuple(self.sides["data"].size)

    def at(self, looks: list) -> torch.Tensor:
        """Intention: the Eye's reading of every colour channel at each look, side by side (one row per look)."""
        channels = int(self.sides["data"].channels)
        on_photo = [replace(look, side="data", channel=ch) for look in looks for ch in range(channels)]
        with torch.no_grad():
            adapted, _ = self.eye.concept_cycle.read_looks(self.sides, on_photo)
        adapted = adapted.detach().float().cpu().reshape(len(looks), channels, -1)
        if channels < PHOTO_CHANNELS:  # a grey photo reads its one channel in every colour's place
            adapted = adapted[:, :1].expand(len(looks), PHOTO_CHANNELS, adapted.shape[-1])
        return adapted[:, :PHOTO_CHANNELS].reshape(len(looks), -1)


class DepthPainter(Painter):
    """The depth action pair: the painter's coarse-to-fine drawing, one depth channel, reading the Eye's view of the photo."""

    def __init__(self, device: str = "", pair=None) -> None:
        """Intention: one channel; its row is the Eye's reading of the photo, where the look is, and the depth drawn there."""
        self.channels = 1
        self.points = int(np.prod(PICTURE.retina))
        width = PHOTO_CHANNELS * SPACE_WIDTH + place_width(PICTURE) + self.channels * self.points
        self.pair = pair if pair is not None else PopPair(
            "action:depth", [f"depth {i}" for i in range(self.points)], VECTOR, device, width=width)

    def _rows(self, subject: str, levels, looks: list, size: tuple, conditioning=None) -> torch.Tensor:
        """Intention: for each look, what the Eye sees in the photo there, where the look is, and the depth drawn there."""
        seen = conditioning.at(looks)
        rest = [np.concatenate([place(look, PICTURE, size, 1), sample(levels, look, PICTURE, 0, flower=True)])
                for look in looks]
        return torch.cat([seen, torch.from_numpy(np.stack(rest)).float()], dim=1)

    def learn_depth(self, eye, taken, metres: np.ndarray, most: int = 0, passes: int = 0, seed=None) -> dict:
        """Intention: one photo and its exact depth taught — at every look, the depth there (matching values)."""
        photo = PhotoSeen(eye, taken)
        unit = depth_to_unit(metres)
        if tuple(unit.shape) != photo.size:
            raise ValueError(f"depth {unit.shape} is not the photo's size {photo.size}")
        return self.learn("depth", unit[None], conditioning=photo, most=most, passes=passes, seed=seed)

    def correct_depth(self, eye, taken, metres: np.ndarray, most: int = 0, chunk: int = CHUNK) -> dict:
        """Intention: one photo — the Eye draws its depth, then every pixel is corrected toward the exact depth, weighted by how wrong it was.

        Intention (Andrew, 2026-10-25: "per pixel correction weighted to
        error but let's have it continue to go through the set normally";
        BUILD_LOG 666): the depth is drawn on the Eye's own canvas, coarse to
        fine, exactly as `draw_depth` draws it (without the last sharpening
        pass). At every look each pixel's answer is compared with the exact
        depth there; each look is then taught the exact values from the
        canvas it really had, each pixel weighted by its error (scaled to
        average one over the photo), so pixels already right count for
        almost nothing. Where a level has more than `most` looks, the `most`
        with the largest error are taught. Once per photo — the set is gone
        through in order. The drawing comes before the lesson, so how far off
        it was ("off_m") is the depth of a photo it had not learned yet.
        """
        photo = PhotoSeen(eye, taken)
        exact = depth_to_unit(metres)
        if tuple(exact.shape) != photo.size:
            raise ValueError(f"depth {exact.shape} is not the photo's size {photo.size}")
        truth = Levels(exact[None] * 2.0 - 1.0)
        size = photo.size
        canvas = np.random.default_rng(0).normal(0.0, 0.1, size=(1,) + tuple(size))
        lessons = []
        for looks in looks_by_level(size):
            answers, picked, drawn_so_far = [], None, Levels(canvas)
            for start in range(0, len(looks), int(chunk)):
                part = looks[start:start + int(chunk)]
                rows = self._rows("depth", drawn_so_far, part, size, conditioning=photo)
                with torch.no_grad():
                    said = self.pair.read_values(rows).float()
                wanted = torch.from_numpy(np.stack([sample(truth, look, PICTURE, 0, flower=True) for look in part])).float()
                error = (said - wanted).abs()
                answers.append(said.numpy())
                picked = _worst(picked, (rows, wanted, error), most)
            lessons.append(picked)
            canvas = self._laid(canvas, looks, np.concatenate(answers))
        drawn = unit_to_depth(np.clip((canvas[0] + 1.0) / 2.0, 0.0, 1.0))
        mean_error = float(np.mean([float(e.mean()) for _, _, e in lessons])) or 1.0
        said = {}
        for rows, wanted, error in lessons:
            said = self.pair.learn_values(rows, wanted, value_shape=(1, *PICTURE.retina),
                                          pixel_weights=error / max(mean_error, 1e-6))
        return {"off_m": round(float(np.abs(drawn - np.asarray(metres)).mean()), 4),
                "taught_looks": int(sum(int(r.shape[0]) for r, _, _ in lessons)),
                "loss": float((said.get("normal") or {}).get("loss", 0.0))}

    def draw_depth(self, eye, taken, seed: int = 0) -> np.ndarray:
        """Intention: the depth map the Eye draws for a photo, in metres, at the photo's full size."""
        photo = PhotoSeen(eye, taken)
        unit = self.paint("depth", photo.size[0], photo.size[1], seed=seed, conditioning=photo)[..., 0]
        return unit_to_depth(unit)


def _worst(kept, new: tuple, most: int):
    """Intention: of the looks kept so far and these, the `most` with the largest error (all of them when `most` is 0)."""
    rows, wanted, error = new
    if kept is not None:
        rows, wanted, error = (torch.cat([a, b]) for a, b in zip(kept, new))
    if most and rows.shape[0] > int(most):
        top = torch.topk(error.sum(dim=1), int(most)).indices
        rows, wanted, error = rows[top], wanted[top], error[top]
    return rows, wanted, error
