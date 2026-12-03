# WARP3/projects/behemoth_eye/eye/ladder/glimpse.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/ladder/glimpse.py
#  Used by   : eye/adapters.py, eye/concept_cycle.py (glimpse_many for a
#              cycle's looks), eye/painter.py, ladder/tests.
#  Uses      : ladder/levels.py, ladder/values.py, ladder/looks.py,
#              ladder/flower.py (the 2-D retina - a picture's, and each
#              moment of a video's, BUILD_LOG 2211), heads/shapes.py; numpy.
#  Description:
#    What one look sees: its retina's points, each read between the data's
#    points by multilinear weighting, from a level between two of the data's
#    levels (blended by exactly how far between them the look sits), under a
#    soft window whose weight falls off smoothly from the middle. Outside the
#    data there is nothing to see, and how much of the look is on real data
#    is returned with it. Then where the look is, as smooth numbers: its
#    place on each axis at many frequencies, how closely it looks, its rung
#    and its channel. `glimpse_many` reads many looks of one side at once
#    and gives each look exactly what `glimpse` gives it.
#  User intention (Andrew, 2026-09-19):
#    "Smooth. This is where nothing is done in chunks. Everything is done at
#    a gradient that can be weighted or done by exact mathematical principal
#    for the situation."
# ============================================================================
"""What a look sees, and where it is, as numbers for a network."""
from __future__ import annotations

import itertools
import math

from projects.behemoth_eye.eye.picture_observation import loaded_code_sha256

# Identity of this executing module, retained even if its source file changes later.
_LOADED_CODE_SHA256 = loaded_code_sha256()

import numpy as np

from ..heads.shapes import Shape
from .levels import Levels
from .looks import Look, closeness

# Intention: how many frequencies describe a place along one axis. Coarse
# ones say which part of the whole; fine ones tell neighbours apart. It is
# how finely a position is written, never how big the data may be — a look's
# children always sit inside it, so the finest place is reached by looking
# closer, not by a longer number.
PLACE_FREQUENCIES = 8


def place_width(shape: Shape) -> int:
    """Intention: how many numbers `place` gives for this shape."""
    return shape.axes * (2 + 2 * PLACE_FREQUENCIES) + 3


def glimpse_width(shape: Shape) -> int:
    """Intention: how many numbers `glimpse` gives for this shape — its retina's points and the coverage."""
    return int(np.prod(shape.retina)) + 1


def _grid(look: Look, shape: Shape, flower: bool = False) -> tuple:
    """The retina's points in data units, and the soft window over them.

    Intention: the window is a Gaussian over the retina, half its width
    across, so a look's edges fade instead of stopping.
    """
    # Intention (Andrew, muse-477; BUILD_LOG 592): a 2-D PICTURE look sees
    # through a rotated flower of life (ladder/flower.py), the same number of
    # points. Only pictures: a web link grid's cells are separate names that
    # must be read exactly (measured 2026-10-25: with the flower on every 2-D
    # look, the Eye's speaking lesson never settled and the warp's start-up
    # tests hung for 15 minutes).
    # Intention (BUILD_LOG 2211; Andrew 2026-11-23 11:53): a VIDEO look (2-D in time) sees each of its moments
    # through the same flowers - the flower over its two space axes, at each of its points along time.
    if flower and shape.space == 2:
        from .flower import level_of, unit_points
        unit, win = unit_points(shape.retina, shape.timed, level_of(look.step[:2]))
        points = np.asarray(look.center, dtype=np.float64) + unit * np.asarray(look.step, dtype=np.float64)
        return points, win
    axes_points, axes_weights = [], []
    for n, c, s in zip(shape.retina, look.center, look.step):
        offsets = np.arange(n, dtype=np.float64) - (n - 1) / 2.0
        axes_points.append(c + offsets * s)
        axes_weights.append(np.exp(-0.5 * (offsets / (n / 2.0)) ** 2))
    points = np.stack(np.meshgrid(*axes_points, indexing="ij"), axis=-1).reshape(-1, shape.axes)
    window = np.ones(1)
    for w in axes_weights:
        window = np.multiply.outer(window, w)
    return points, window.reshape(-1)


def _interpolate(array: np.ndarray, where: np.ndarray) -> tuple:
    """Values at real-valued places, weighted from the points around them.

    Intention: a place between points is read from its neighbours by how
    near each is (multilinear). Weight that would fall outside the array
    counts for nothing, and `inside` says how much weight was real.
    """
    base = np.floor(where).astype(np.int64)
    frac = where - base
    values = np.zeros(where.shape[0])
    inside = np.zeros(where.shape[0])
    for corner in itertools.product((0, 1), repeat=where.shape[1]):
        index = base + np.array(corner)
        weight = np.prod(np.where(np.array(corner) == 1, frac, 1.0 - frac), axis=1)
        valid = np.all((index >= 0) & (index < np.array(array.shape)), axis=1)
        safe = np.clip(index, 0, np.array(array.shape) - 1)
        got = array[tuple(safe.T)]
        values += np.where(valid, weight * got, 0.0)
        inside += np.where(valid, weight, 0.0)
    return values, inside


def glimpse(levels: Levels, rungs, look: Look, shape: Shape, flower: bool = False) -> np.ndarray:
    """The look's retina, windowed, then how much of it is on real data.

    Intention: rung 0 is read from the levels, between the two whose
    spacing brackets the look's own (blended by log distance, so moving
    closer changes what is seen smoothly). A deeper rung is exact detail of
    single points, so it is read from level 0 of that rung. `rungs(k)` gives
    rung k's array for the whole side.
    """
    points, window = _grid(look, shape, flower)
    if look.rung == 0:
        spread = [math.log2(max(s, 1.0)) for s in look.step]
        level = min(max(sum(spread) / len(spread), 0.0), len(levels) - 1.0)
        low, high = int(math.floor(level)), int(math.ceil(level))
        mix = level - low
        seen, real = np.zeros(len(points)), np.zeros(len(points))
        for which, weight in ((low, 1.0 - mix), (high, mix)):
            if weight <= 0.0:
                continue
            steps = np.array(levels.steps[which])
            v, r = _interpolate(levels.arrays[which][look.channel], points / steps)
            seen += weight * v
            real += weight * r
    else:
        seen, real = _interpolate(rungs(look.rung)[look.channel], points)
    coverage = float((real * window).sum() / window.sum())
    return np.concatenate([seen * window, [coverage]])


# Intention (2026-10-25, BUILD_LOG 619): how many looks `glimpse_many` reads
# at once — enough to share numpy's work, few enough that the points of one
# batch stay small (4096 looks x 64 points x 2 axes is 4 MB).
GLIMPSE_BATCH = 4096


class _FlowerGrids:
    """The flower retina's unit points and window for each level, made once per level.

    Intention: `flower.offsets` and `flower.window` depend only on the
    retina and the look's level, so looks at one level share them; the
    numbers are the very ones `_grid` makes for each look.
    """

    def __init__(self, shape: Shape) -> None:
        """Intention: one store per side's shape, for one call of `glimpse_many`."""
        self.shape, self.made = shape, {}

    def grid(self, look: Look) -> tuple:
        """Intention: the look's points and window, exactly as `_grid(look, shape, True)` gives them - a picture's,
        or a video's flowers at each moment (BUILD_LOG 2211), turned by the level across space."""
        from .flower import level_of, unit_points
        level = level_of(look.step[:2])
        if level not in self.made:
            self.made[level] = unit_points(self.shape.retina, self.shape.timed, level)
        unit, win = self.made[level]
        points = np.asarray(look.center, dtype=np.float64) + unit * np.asarray(look.step, dtype=np.float64)
        return points, win


def _interpolate_many(array: np.ndarray, where: np.ndarray) -> tuple:
    """Intention: `_interpolate` for many looks' points at once — (looks, points, axes) in, the same numbers out."""
    base = np.floor(where).astype(np.int64)
    frac = where - base
    values = np.zeros(where.shape[:2])
    inside = np.zeros(where.shape[:2])
    limit = np.array(array.shape)
    for corner in itertools.product((0, 1), repeat=where.shape[2]):
        index = base + np.array(corner)
        weight = np.prod(np.where(np.array(corner) == 1, frac, 1.0 - frac), axis=2)
        valid = np.all((index >= 0) & (index < limit), axis=2)
        safe = np.clip(index, 0, limit - 1)
        got = array[tuple(np.moveaxis(safe, 2, 0))]
        values += np.where(valid, weight * got, 0.0)
        inside += np.where(valid, weight, 0.0)
    return values, inside


def _rung0_mix(levels: Levels, look: Look) -> tuple:
    """Intention: the two levels a rung-0 look is read between and how far between, as `glimpse` works them out."""
    spread = [math.log2(max(s, 1.0)) for s in look.step]
    level = min(max(sum(spread) / len(spread), 0.0), len(levels) - 1.0)
    low, high = int(math.floor(level)), int(math.ceil(level))
    return low, high, level - low


def _glimpse_group(levels: Levels, rungs, looks: list, grids: list, rung: int, channel: int,
                   low: int, high: int) -> np.ndarray:
    """Intention: `glimpse` for looks that share rung, channel and (for rung 0) the two levels — rows in their order."""
    points = np.stack([p for p, _ in grids])
    window = np.stack([w for _, w in grids])
    if rung == 0:
        seen, real = np.zeros(points.shape[:2]), np.zeros(points.shape[:2])
        mixes = np.array([_rung0_mix(levels, look)[2] for look in looks])
        for which, weight in ((low, 1.0 - mixes), (high, mixes)):
            used = weight > 0.0
            if not used.any():
                continue
            steps = np.array(levels.steps[which])
            v, r = _interpolate_many(levels.arrays[which][channel], points[used] / steps)
            seen[used] += weight[used, None] * v
            real[used] += weight[used, None] * r
    else:
        seen, real = _interpolate_many(rungs(rung)[channel], points)
    coverage = np.array([float((real[k] * window[k]).sum() / window[k].sum()) for k in range(len(looks))])
    return np.concatenate([seen * window, coverage[:, None]], axis=1)


def glimpse_many(levels: Levels, rungs, looks: list, shape: Shape, flower: bool = False) -> np.ndarray:
    """What many looks of one side see: row k is exactly `glimpse(levels, rungs, looks[k], shape, flower)`.

    Intention: a big cascade reads a million looks a cycle, and one look at
    a time spent its time in numpy's per-call cost. Looks are grouped by
    what decides their reading (rung, channel, the two levels), read
    together in batches of GLIMPSE_BATCH, and put back in the order they
    came. Same numbers, same order (eye/ladder/tests/test_glimpse_many.py).
    """
    out = np.zeros((len(looks), glimpse_width(shape)))
    flowers = _FlowerGrids(shape) if flower and shape.space == 2 else None
    groups: dict = {}
    for k, look in enumerate(looks):
        low, high = _rung0_mix(levels, look)[:2] if look.rung == 0 else (0, 0)
        groups.setdefault((look.rung, look.channel, low, high), []).append(k)
    for (rung, channel, low, high), where in groups.items():
        for start in range(0, len(where), GLIMPSE_BATCH):
            batch = where[start:start + GLIMPSE_BATCH]
            chosen = [looks[k] for k in batch]
            grids = [flowers.grid(look) if flowers else _grid(look, shape, flower) for look in chosen]
            out[batch] = _glimpse_group(levels, rungs, chosen, grids, rung, channel, low, high)
    return out


def sample(levels: Levels, look: Look, shape: Shape, channel: int, flower: bool = False) -> np.ndarray:
    """What the look's retina points read on one channel, with no window — the values themselves.

    Intention: for making data rather than reading it (the painter): the
    level blend is the same as `glimpse`, so a coarse look sees a coarse
    picture and a close look sees detail.
    """
    points, _ = _grid(look, shape, flower)
    spread = [math.log2(max(s, 1.0)) for s in look.step]
    level = min(max(sum(spread) / len(spread), 0.0), len(levels) - 1.0)
    low, high = int(math.floor(level)), int(math.ceil(level))
    mix = level - low
    seen = np.zeros(len(points))
    for which, weight in ((low, 1.0 - mix), (high, mix)):
        if weight <= 0.0:
            continue
        steps = np.array(levels.steps[which])
        v, _ = _interpolate(levels.arrays[which][int(channel)], points / steps)
        seen += weight * v
    return seen


def sample_many(levels: Levels, looks: list, shape: Shape, channels: int, flower: bool = False) -> np.ndarray:
    """What many looks' retina points read, channel after channel: row k is exactly
    np.concatenate([sample(levels, looks[k], shape, ch, flower) for ch in range(channels)]).

    Intention (2026-11-14, measured live: practice_centering ran past 80
    minutes, every 2-minute stack dump inside painter._lessons calling
    `sample` once per look and channel): the painter reads every look of a
    level of a full-size picture, thousands of looks, and one look at a time
    spent its time in numpy's per-call cost. Looks that share their level
    blend (the two levels and how far between) are read together in batches
    of GLIMPSE_BATCH, by the same arithmetic point for point, so the numbers
    are the very ones `sample` gives (ladder/tests/test_sample_many.py).
    The picture is still read at full size; nothing is shrunk or skipped.
    """
    width = int(np.prod(shape.retina))
    out = np.zeros((len(looks), int(channels) * width))
    flowers = _FlowerGrids(shape) if flower and shape.space == 2 else None
    groups: dict = {}
    for k, look in enumerate(looks):
        groups.setdefault(_rung0_mix(levels, look), []).append(k)
    for (low, high, mix), where in groups.items():
        for start in range(0, len(where), GLIMPSE_BATCH):
            batch = where[start:start + GLIMPSE_BATCH]
            points = np.stack([(flowers.grid(looks[k]) if flowers else _grid(looks[k], shape, flower))[0]
                               for k in batch])
            for ch in range(int(channels)):
                seen = np.zeros(points.shape[:2])
                for which, weight in ((low, 1.0 - mix), (high, mix)):
                    if weight <= 0.0:
                        continue
                    steps = np.array(levels.steps[which])
                    v, _ = _interpolate_many(levels.arrays[which][ch], points / steps)
                    seen += weight * v
                out[batch, ch * width:(ch + 1) * width] = seen
    return out


def place(look: Look, shape: Shape, size: tuple, channels: int) -> np.ndarray:
    """Where the look is, as smooth numbers.

    Intention: per axis, the place from -1 (first point) to 1 (last point),
    its sines and cosines at doubling frequencies, and how much of that axis
    the look spans (squashed smoothly); then how closely it looks overall,
    its rung (squashed smoothly — there is no deepest rung to divide by),
    and its channel from -1 to 1.
    """
    out = []
    for c, n, sp in zip(look.center, size, look.span(shape)):
        where = 2.0 * (c + 0.5) / max(n, 1) - 1.0
        out.append(where)
        for f in range(PLACE_FREQUENCIES):
            angle = math.pi * (2 ** f) * where
            out.extend([math.sin(angle), math.cos(angle)])
        wide = math.log2(max(sp, 1e-12) / max(n + 1.0, 1.0))
        out.append(wide / (1.0 + abs(wide)))
    out.append(closeness(look, shape, size))
    out.append(look.rung / (1.0 + look.rung))
    out.append(2.0 * (look.channel + 0.5) / max(channels, 1) - 1.0)
    return np.asarray(out, dtype=np.float64)
