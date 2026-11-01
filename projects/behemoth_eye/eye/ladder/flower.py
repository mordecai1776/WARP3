# WARP2/projects/behemoth_eye/eye/ladder/flower.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/ladder/flower.py
#  Used by   : ladder/glimpse.py (`_grid` — where a 2-D look's retina points
#              sit), eye/painter.py (`_laid` — how a look's points are laid
#              back onto the canvas).
#  Uses      : numpy; (stdlib) functools, math.
#  Description:
#    A 2-D look sees through a FLOWER OF LIFE instead of a square grid: one
#    point at the look's centre, then rings of 6, 12, 18 ... points around it
#    (the rings of circles of the flower of life, on a hexagonal lattice),
#    as many points as the grid had, so every network reading a look keeps
#    its width. The flower is rotated by the look's level — each closer
#    level by a half petal — so the points of one level fall between the
#    points of the level above: the same kind of analysis as a grid, with
#    finer resolution at the separation points. The rings fill the same
#    area the grid's square did. The window over the points falls off
#    smoothly with the distance from the centre, as the grid's did.
#    THREE FLOWERS per look (Andrew, muse-552): the look's points are
#    shared by three flowers whose centres sit evenly around the look's
#    centre (a small triangle, CENTRES_APART steps out), each flower turned
#    by a third of a petal from the one before, so the three see the same
#    place from three angles. The look's centre is the middle of the three.
#    Laying a look back (the painter): each pixel takes the look's point
#    values weighted by how near each point is (a smooth kernel the width
#    of the ring spacing), under the same round window.
#  User intention (Andrew, muse-477, 2026-10-23 ~23:31 CDT): "the universal
#    adapter system as it sits only spits out images as a grid pattern ...
#    grids are incredibly inefficient we should do rotated flowers of life
#    from centralized points it forms the same type of analysis as a grid but
#    it allows for a much finer resolution upon separation points".
#    BUILD_LOG 592.
#    Andrew, muse-551 (2026-10-25 ~01:34 CDT): the flower goes on the front
#    (how the image comes in) and the back (how the image goes out) — both
#    read (glimpse) and paint (painter) use these points. muse-552 (~01:36
#    CDT): "it should have at least three points ... three points with the
#    flower on different angles gains a full picture"; three is the aim,
#    two is close but below it, four is too much. BUILD_LOG 604.
# ============================================================================
"""The flower-of-life retina for 2-D looks: three flowers, at different angles."""
from __future__ import annotations

import math
from functools import lru_cache

import numpy as np

# Intention: rings of the flower; ring k holds 6k points (the hexagonal rings).
PETALS = 6
# Intention (Andrew, muse-552): three flower points per look — his aim.
FLOWERS = 3
# Intention: how far each flower's centre sits from the look's centre, in
# steps of the look. Measured 2026-10-25 (BUILD_LOG 604), true values laid
# back on six real 64x64 references: 1.5 steps was best of 0, 0.5, 1, 1.25,
# 1.5, 1.75, 2 (mean error 0.0443; one flower 0.0455; shared centre 0.0523).
CENTRES_APART = 1.5


@lru_cache(maxsize=32)
def _unit_flower(count: int) -> tuple:
    """Intention: `count` points — the centre, then whole rings of 6k, the last ring spread evenly; ring radius = ring number."""
    points = [(0.0, 0.0)]
    ring = 0
    while len(points) < count:
        ring += 1
        room = min(PETALS * ring, count - len(points))
        for i in range(room):
            angle = 2.0 * math.pi * i / room
            points.append((ring * math.sin(angle), ring * math.cos(angle)))
    return tuple(points), ring


def _turned(pts: np.ndarray, angle: float) -> np.ndarray:
    """Intention: points turned about their own centre by `angle`."""
    c, s = math.cos(angle), math.sin(angle)
    return np.stack([pts[:, 0] * c - pts[:, 1] * s, pts[:, 0] * s + pts[:, 1] * c], axis=1)


def shares(count: int) -> list:
    """Intention: how many of the look's points each of the FLOWERS gets — as even as the count allows, the first takes the rest."""
    each = count // FLOWERS
    return [count - each * (FLOWERS - 1)] + [each] * (FLOWERS - 1)


def offsets(retina: tuple, level: float) -> np.ndarray:
    """The three flowers' points, in steps of the look, rotated by its level.

    Intention: the look's points are split among FLOWERS flowers (muse-552);
    each flower's rings fill the area of the grid's square (n_rows by n_cols
    steps), so together they keep the grid's point count and reach; flower k
    sits CENTRES_APART steps from the look's centre at 1/FLOWERS of a turn
    around it and is turned k/FLOWERS of a petal more than the first, so the
    three see the place from different angles. Each closer level turns the
    whole by half a petal (pi / 6), so its points fall between the coarser
    level's. Points come flower by flower, each flower's own centre first.
    """
    n_rows, n_cols = int(retina[0]), int(retina[1])
    radius = math.sqrt(n_rows * n_cols / math.pi)
    turn = (math.pi / PETALS) * float(level)
    petal = 2.0 * math.pi / PETALS
    out = []
    for k, count in enumerate(shares(n_rows * n_cols)):
        unit, rings = _unit_flower(count)
        pts = np.array(unit, dtype=np.float64)
        if rings > 0:
            pts = pts * (radius / (rings + 0.5))
        pts = _turned(pts, turn + petal * k / FLOWERS)
        where = turn + 2.0 * math.pi * k / FLOWERS
        centre = CENTRES_APART * np.array([math.sin(where), math.cos(where)])
        out.append(pts + centre)
    return np.concatenate(out, axis=0)


def centres(retina: tuple, level: float) -> np.ndarray:
    """Intention: each flower's own centre, in steps of the look (the first point of each flower in `offsets`)."""
    n_rows, n_cols = int(retina[0]), int(retina[1])
    firsts = np.cumsum([0] + shares(n_rows * n_cols)[:-1])
    return offsets(retina, level)[firsts]


def window(retina: tuple, unit_offsets: np.ndarray) -> np.ndarray:
    """Intention: a round Gaussian window, half the outer radius across, so a look's edge fades."""
    n_rows, n_cols = int(retina[0]), int(retina[1])
    half = math.sqrt(n_rows * n_cols / math.pi) / 2.0
    r = np.sqrt((unit_offsets ** 2).sum(axis=1))
    return np.exp(-0.5 * (r / half) ** 2)


def level_of(step) -> float:
    """Intention: how close a look is, as a number of halvings (its level on the ladder)."""
    return float(np.mean([math.log2(max(float(s), 1e-9)) for s in step]))


def spacing(retina: tuple) -> float:
    """Intention: the distance between neighbouring rings, in steps of the look."""
    n_rows, n_cols = int(retina[0]), int(retina[1])
    _, rings = _unit_flower(n_rows * n_cols)
    return math.sqrt(n_rows * n_cols / math.pi) / (rings + 0.5) if rings else 1.0


def laid(points: np.ndarray, values: np.ndarray, center, step, retina: tuple, ys: np.ndarray, xs: np.ndarray):
    """One look's values laid on the pixels ys x xs: (channels, len(ys), len(xs)) and the window weight there.

    Intention: each pixel takes the points' values weighted by a smooth
    kernel the width of the ring spacing (nearer points count more), under
    the round window around the look's centre.
    """
    sy, sx = float(step[0]), float(step[1])
    gap = spacing(retina)
    yy, xx = np.meshgrid(ys.astype(np.float64), xs.astype(np.float64), indexing="ij")
    du = (yy[..., None] - points[:, 0]) / (sy * gap)
    dv = (xx[..., None] - points[:, 1]) / (sx * gap)
    kernel = np.exp(-0.5 * (du ** 2 + dv ** 2))
    kernel_sum = np.maximum(kernel.sum(axis=-1), 1e-12)
    patch = np.einsum("hwn,cn->chw", kernel, values) / kernel_sum[None]
    n_rows, n_cols = int(retina[0]), int(retina[1])
    half = math.sqrt(n_rows * n_cols / math.pi) / 2.0
    ry, rx = (yy - float(center[0])) / sy, (xx - float(center[1])) / sx
    weight = np.exp(-0.5 * (ry ** 2 + rx ** 2) / (half ** 2))
    return patch, weight


def reach(retina: tuple) -> float:
    """Intention: how far from its centre a look lays paint, in steps: the outer ring (a flower's reach past its own centre) and one spacing more."""
    n_rows, n_cols = int(retina[0]), int(retina[1])
    return math.sqrt(n_rows * n_cols / math.pi) + CENTRES_APART + spacing(retina)
