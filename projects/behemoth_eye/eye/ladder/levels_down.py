# WARP3/projects/behemoth_eye/eye/ladder/levels_down.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/ladder/levels_down.py
#  Used by   : eye/eye.py (Eye.lesson — a picture's concept lesson).
#  Uses      : ladder/looks.py (children, is_single_place); heads/shapes.py.
#  Description:
#    The looks of a picture side from the whole down to single pixels, level
#    by level: each level is every look of the one above halved. A level
#    with more looks than a lesson may teach gives an even spread of them
#    across the whole picture, so every level — the finest, at full size,
#    included — is in the lesson at about the same cost.
#  User intention (Andrew, 2026-10-03: "it should be training on pictures at
#    full resolution and color"; 2026-10-25: "it should be being trained with
#    full size color pictures"). BUILD_LOG 640.
# ============================================================================
"""A picture's looks, level by level, down to full size."""
from __future__ import annotations


# Intention: how many looks of one level, per channel, a concept lesson
# teaches — the 8x8 the whole picture is first seen in. Finer levels are an
# even spread of this many across the picture.
PER_LEVEL = 64



def spread(looks: list, count: int) -> list:
    """Intention: `count` looks evenly spaced through `looks` (all of them when there are fewer)."""
    if len(looks) <= count:
        return list(looks)
    step = len(looks) / float(count)
    return [looks[int(i * step)] for i in range(count)]


def _level(first, shape, depth: int, count: int) -> list:
    """Intention: `count` looks evenly spread over one level `depth` halvings below `first`, made directly.

    Each axis of the first look is cut into 2**depth equal parts (an axis
    already down to one point is not cut further), exactly the looks that
    halving `depth` times gives, without making all of them first.
    """
    import itertools
    from .looks import Look
    per_axis = []
    for c, st, r in zip(first.center, first.step, shape.retina):
        whole = st * r
        parts = 1
        for _ in range(depth):
            if whole / parts <= 1.0:
                break
            parts *= 2
        width = whole / parts
        per_axis.append([(c - whole / 2.0 + width * (i + 0.5), st / parts) for i in range(parts)])
    total = 1
    for axis in per_axis:
        total *= len(axis)
    if total <= 1:
        return []
    chosen = range(total) if total <= count else (int(i * total / float(count)) for i in range(count))
    out = []
    for index in chosen:
        center, step, rest = [], [], index
        for axis in reversed(per_axis):
            rest, k = divmod(rest, len(axis))
            center.insert(0, axis[k][0])
            step.insert(0, axis[k][1])
        out.append(Look(first.side, first.channel, tuple(center), tuple(step), 0))
    return out


def levels_down(first: list, shape, per_level: int = PER_LEVEL) -> list:
    """Intention: below each first look, every finer level down to single points, each spread to `per_level` looks."""
    out = []
    for look in first:
        seen = 1
        depth = 0
        while True:
            # Intention (2026-11-06): down to single points, however many levels that is - no count.
            depth += 1
            level = _level(look, shape, depth, per_level)
            total = 1
            for c, st, r in zip(look.center, look.step, shape.retina):
                whole, parts = st * r, 1
                for _ in range(depth):
                    if whole / parts <= 1.0:
                        break
                    parts *= 2
                total *= parts
            if not level or total == seen:
                break
            seen = total
            out.extend(level)
    return out
