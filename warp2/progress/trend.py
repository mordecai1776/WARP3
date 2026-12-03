# WARP3/warp2/progress/trend.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/progress/trend.py
#  Used by   : warp2/progress/{training,graded,verdict}.py.
#  Uses      : nothing.
#  Description:
#    Which way a run of numbers is going: the slope of the straight line
#    through them, and how sure that slope is next to the scatter around it.
#    A temperature, not a bar — it says how strongly, not just yes or no.
#  User intention (Andrew, 2026-10-16): "Nothing is a solid bar. Everything is
#    temperatures"; "is there any indication that we're on that route?"
# ============================================================================
from __future__ import annotations

import math


def slope(values: list) -> float | None:
    """Intention: the change per step of the straight line through the values, None with fewer than two."""
    points = [float(v) for v in values if v is not None]
    n = len(points)
    if n < 2:
        return None
    mean_x = (n - 1) / 2.0
    mean_y = sum(points) / n
    across = sum((i - mean_x) ** 2 for i in range(n))
    return sum((i - mean_x) * (y - mean_y) for i, y in enumerate(points)) / across


def heat(values: list) -> float | None:
    """How firmly the values move, from -1 (clearly falling) to 1 (clearly rising).

    Intention: the slope over its own standard error, squashed smoothly into
    -1..1 (tanh), so three noisy points say little and a long steady climb
    says a lot. None when there is too little to say anything.
    """
    points = [float(v) for v in values if v is not None]
    n = len(points)
    if n < 3:
        return None
    b = slope(points)
    mean_x = (n - 1) / 2.0
    mean_y = sum(points) / n
    a = mean_y - b * mean_x
    scatter = sum((y - (a + b * i)) ** 2 for i, y in enumerate(points)) / (n - 2)
    across = sum((i - mean_x) ** 2 for i in range(n))
    error = math.sqrt(scatter / across) if across > 0 else 0.0
    if error == 0.0:
        return 0.0 if b == 0 else math.copysign(1.0, b)
    return math.tanh((b / error) / 2.0)
