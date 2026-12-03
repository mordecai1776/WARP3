# WARP3/projects/behemoth_eye/eye/recreate/simple_pictures.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/recreate/simple_pictures.py
#  Used by   : eye/tools/recreate_pictures.py; recreate/tests.
#  Uses      : numpy.
#  Description:
#    Simple pictures to learn on first, made from a seed (the same seed, the same pictures): one flat colour; a
#    colour fading into another in any direction; two colours meeting at a straight edge at any angle; a bar; a
#    disc. Each has one thing in it. Every choice in a picture (which kind, colours, angle, place, width) is drawn
#    by chance from the seed.
#  User intention (Andrew, 2026-11-26 15:33): "we need to have simpler and simpler images learned on until it has
#    all concepts in the images and then get more complex from there".
# ============================================================================
"""Simple pictures, each with one thing in it."""
from __future__ import annotations

import numpy as np


def _colours(rng) -> tuple:
    """Intention: two colours drawn by chance."""
    return rng.integers(0, 256, 3).astype(np.float64), rng.integers(0, 256, 3).astype(np.float64)


def _across(side: int, rng) -> np.ndarray:
    """Intention: how far each pixel is along a direction drawn by chance, from a point drawn by chance (in
    picture widths)."""
    angle = rng.uniform(0.0, 2.0 * np.pi)
    y, x = np.mgrid[0:side, 0:side] / max(side - 1, 1)
    cy, cx = rng.uniform(0.25, 0.75, 2)
    return (y - cy) * np.sin(angle) + (x - cx) * np.cos(angle)


def flat(side: int, rng) -> np.ndarray:
    """Intention: one colour."""
    return np.broadcast_to(_colours(rng)[0][:, None, None], (3, side, side)).copy()


def fade(side: int, rng) -> np.ndarray:
    """Intention: one colour fading into another along a direction."""
    a, b = _colours(rng)
    along = _across(side, rng)
    share = (along - along.min()) / max(float(np.ptp(along)), 1e-12)
    return a[:, None, None] * (1.0 - share) + b[:, None, None] * share


def edge(side: int, rng) -> np.ndarray:
    """Intention: two colours meeting at a straight edge."""
    a, b = _colours(rng)
    return np.where(_across(side, rng) > 0.0, a[:, None, None], b[:, None, None])


def bar(side: int, rng) -> np.ndarray:
    """Intention: a bar of one colour across another."""
    a, b = _colours(rng)
    return np.where(np.abs(_across(side, rng)) < rng.uniform(0.05, 0.25), a[:, None, None], b[:, None, None])


def disc(side: int, rng) -> np.ndarray:
    """Intention: a disc of one colour on another."""
    a, b = _colours(rng)
    y, x = np.mgrid[0:side, 0:side] / max(side - 1, 1)
    cy, cx = rng.uniform(0.25, 0.75, 2)
    return np.where(np.hypot(y - cy, x - cx) < rng.uniform(0.1, 0.4), a[:, None, None], b[:, None, None])


KINDS = {"flat": flat, "fade": fade, "edge": edge, "bar": bar, "disc": disc}


def simple_pictures(count: int, side: int, seed: int = 0) -> dict:
    """Intention: `count` simple pictures of `side` pixels, each kind in turn, as {name: (3, side, side) grey
    steps}."""
    rng = np.random.default_rng(int(seed))
    kinds = list(KINDS)
    out = {}
    for i in range(int(count)):
        kind = kinds[i % len(kinds)]
        out[f"{kind} {i}"] = np.clip(np.rint(KINDS[kind](int(side), rng)), 0, 255).astype(np.uint8)
    return out
