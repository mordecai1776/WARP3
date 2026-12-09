# WARP3/projects/behemoth_eye/eye/ladder/looks.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/ladder/looks.py
#  Used by   : ladder/glimpse.py, eye/tags.py, eye/cascade.py, eye/eye.py,
#              ladder/tests.
#  Uses      : heads/shapes.py; (stdlib) dataclasses, itertools, math.
#  Description:
#    Where the Eye looks: a place (any real-valued position, so between two
#    points and past the ends are places too), how far apart its retina's
#    points are along each axis, which channel, and which rung of the values.
#    The first look takes in a whole side of the data. A look's children are
#    the same region looked at twice as closely, in halves; once a look is
#    down to a single place, its child reads the next rung of the values
#    there. A look with no children is as deep as the data itself goes.
#  User intention (Andrew, 2026-09-19):
#    "tag all the smaller parts in repeating cycles"; "the concept of the
#    hidden part of the sentence or data should be a thing that can be
#    tagged into as well such and the hidden or implied I."
# ============================================================================
"""Looks: where the Eye looks, how closely, and what is looked at next."""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, replace

from ..heads.shapes import Shape


@dataclass(frozen=True)
class Look:
    """One place looked at, at one closeness, on one channel and one rung.

    Intention: `center` and `step` are in the data's own point units along
    each axis; the look spans `retina * step` around its center.
    """

    side: str
    channel: int
    center: tuple
    step: tuple
    rung: int = 0

    def span(self, shape: Shape) -> tuple:
        """Intention: how much of each axis the look takes in."""
        return tuple(n * s for n, s in zip(shape.retina, self.step))

    def key(self) -> str:
        """Intention: a stable name for the look, so a tag can say where it was made."""
        c = ",".join(f"{v:.6g}" for v in self.center)
        s = ",".join(f"{v:.6g}" for v in self.step)
        return f"{self.side}/{self.channel}@{c}~{s}#{self.rung}"


def first_look(side: str, channel: int, size: tuple, shape: Shape) -> Look:
    """The whole of one channel, with half a point to spare past each end.

    Intention: the spare half point on each side makes the places before
    the first point and after the last one lookable — where an implied part
    (the unspoken "I" before a sentence) sits.
    """
    center = tuple((n - 1) / 2.0 for n in size)
    step = tuple((n + 1) / float(r) for n, r in zip(size, shape.retina))
    return Look(side, int(channel), center, step, 0)


def detail_first_looks(side: str, channel: int, size: tuple, shape: Shape, peak: float | None = None) -> list:
    """Multi-scale first looks for pure time-axis data (sound) so fine pitch is not aliased away.

    Intention (closes 2832.4): a single 64-point look over a long sound clip
    aliases every audible frequency above ~32 Hz. When a pure time-axis channel
    is longer than its retina, add a sample-rate (step=1.0) local look around
    its peak-energy sample (and one geometric-midpoint scale when the whole
    step exceeds the retina width), using the data's own size and retina with
    no set constants.
    """
    whole = first_look(side, channel, size, shape)
    if not (shape.space == 0 and shape.timed and len(size) == 1):
        return [whole]
    n, r = int(size[0]), int(shape.retina[0])
    if n <= r:
        return [whole]
    half = (r - 1) / 2.0
    center = float((n - 1) / 2.0 if peak is None else peak)
    center = min(max(center, half), max(half, (n - 1) - half))
    out = [whole]
    whole_step = whole.step[0]
    if whole_step > float(r):
        mid_step = math.sqrt(whole_step)
        mid_half = half * mid_step
        mid_center = min(max(center, mid_half), max(mid_half, (n - 1) - mid_half))
        out.append(Look(side, int(channel), (mid_center,), (mid_step,), 0))
    out.append(Look(side, int(channel), (center,), (1.0,), 0))
    return out


def is_single_place(look: Look, shape: Shape) -> bool:
    """Intention: a look no wider than one point along every axis is one place."""
    return all(s <= 1.0 for s in look.span(shape))


def is_hidden_place(look: Look, shape: Shape, size: tuple) -> bool:
    """A single place that is not a point of the data: between points, or past an end.

    Intention: these are the hidden places. They are looked at and tagged
    like any other; nothing about them is in the data itself.
    """
    if not is_single_place(look, shape):
        return False
    for c, n in zip(look.center, size):
        if c < -0.25 or c > n - 0.75:
            return True
        if abs(c - round(c)) >= 0.25:
            return True
    return False


def children(look: Look, shape: Shape, deepest_rung: int) -> list:
    """The looks one step closer.

    Intention: every axis still wider than one point is halved, into two
    halves each, so every smaller part is covered once. When no axis can be
    halved the look is one place, and its one child reads the next rung
    there — until the data's own deepest rung, where the looking ends.
    """
    spans = look.span(shape)
    split = [a for a, s in enumerate(spans) if s > 1.0]
    if not split:
        if look.rung >= int(deepest_rung):
            return []
        return [replace(look, rung=look.rung + 1)]
    out = []
    for signs in itertools.product((-1.0, 1.0), repeat=len(split)):
        center, step = list(look.center), list(look.step)
        for a, sign in zip(split, signs):
            center[a] = look.center[a] + sign * spans[a] / 4.0
            step[a] = look.step[a] / 2.0
        out.append(Look(look.side, look.channel, tuple(center), tuple(step), look.rung))
    return out


def closeness(look: Look, shape: Shape, size: tuple) -> float:
    """Intention: how closely the look looks, from 0 (the whole) toward 1 (a single place), smoothly."""
    ratios = [max(sp / max(n + 1.0, 1.0), 1e-12) for sp, n in zip(look.span(shape), size)]
    depth = -sum(math.log2(min(r, 1.0)) for r in ratios) / max(len(ratios), 1)
    return depth / (1.0 + depth)
