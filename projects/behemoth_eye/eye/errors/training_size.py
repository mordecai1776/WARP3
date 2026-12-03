# WARP3/projects/behemoth_eye/eye/errors/training_size.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/errors/training_size.py
#  Used by   : warp2/work/side/true_image_lessons.py (the size each lesson's
#              truth is taught at), eye/errors/tests/test_training_size.py.
#  Uses      : eye/errors/lesson_well.py (_smaller); numpy.
#  Description:
#    The size ladder the true-image lessons grow up. Each well step starts
#    on the frame made small (1/8 of its own size, area-averaged — the
#    small frame is the truth for that lesson), so a lesson is quick while
#    the concept knows little. When the concept beats what it was shown
#    enough times in a row, it goes up a rung (1/4, 1/2, then the frame's
#    own full size). A step only passes at full size; the next step starts
#    small again. Rungs are worked out from each frame's own size (no fixed
#    resolution): a rung is skipped when it would make the frame's short
#    side smaller than SMALLEST_SIDE pixels. BUILD_LOG 738: one rung is one
#    size for every frame: a frame that cannot be made that small waits at
#    its smallest size (it used to skip ahead, so at "1/4" most lessons ran
#    at 1/2 or full size); a step passes only at the ladder's top rung.
#  User intention (Andrew, 2026-10-26): "then lets do that and have a system
#    to keep training with the larger things as it gets better". BUILD_LOG 716.
# ============================================================================
"""The size ladder: lessons start on the frame made small and grow to its full size as the concept gets better."""
from __future__ import annotations

import numpy as np

from .lesson_well import _smaller

# Intention: how many times smaller than its own size the frame is taught at, smallest first; 1 is full size.
FACTORS = (8, 4, 2, 1)
# Intention: the shortest a frame's short side may be made (smaller rungs are skipped for that frame).
SMALLEST_SIDE = 64
# Intention (BUILD_LOG 876): the fewest pixels an error must move somewhere for a lesson to show it (from the -0.05
# lens lessons: 2-4 px helped 29% of the time, 4-8 px 56%; design/research/FAINT_LENS_BEND.md).
SHOWS_PX = 4.0


class TrainingSize:
    """Intention: which sizes a frame is taught at, and the frame at a rung."""

    def __init__(self, factors=FACTORS, smallest_side: int = SMALLEST_SIDE) -> None:
        """Intention: the sizes to go through (times smaller, smallest picture first) and the shortest side allowed."""
        self.factors, self.smallest_side = tuple(int(f) for f in factors), int(smallest_side)

    def rungs(self, high: int, wide: int) -> tuple:
        """Intention: the factors this frame is taught at, smallest picture first, always ending at full size (1)."""
        short = min(int(high), int(wide))
        return tuple(f for f in self.factors if f == 1 or short // f >= self.smallest_side) or (1,)

    def nominal(self, rung: int) -> int:
        """Intention (BUILD_LOG 738): the ladder's own size at this rung, the same for every frame (past the top, full size)."""
        return self.factors[min(max(int(rung), 0), len(self.factors) - 1)]

    def factor(self, rung: int, high: int, wide: int) -> int:
        """Intention (BUILD_LOG 738): how many times smaller this frame is at this rung: the ladder's size at the
        rung, or, when that would make the frame too small, the smallest size the frame can take — never a size
        further up the ladder than the rung (a small frame waits at its smallest size; it does not jump ahead)."""
        allowed = [f for f in self.rungs(high, wide) if f <= self.nominal(rung)]
        return max(allowed) if allowed else 1

    def is_full(self, rung: int, high: int, wide: int) -> bool:
        """Intention (BUILD_LOG 738): whether this rung is the top of the ladder, full size (the only rung a step passes
        at) — judged by the rung, not by one frame, so a small frame already at its own size cannot pass a step early."""
        return self.nominal(rung) == 1

    def showing(self, rung: int, high: int, wide: int, moves=None) -> int:
        """Intention (Andrew, 2026-10-28: "then lets do all of them" — count the bend in pixels; BUILD_LOG 876): how many
        times smaller to show this frame at this rung so its error still moves pixels by at least SHOWS_PX: the rung's
        own size when it does (or when `moves` is None — an error that moves no pixel); else the smallest size that
        does — bigger than the rung (a faint bend on a small picture moves almost nothing: measured, under 2 px helped
        10% of the time, 4 to 8 px 56%); full size when no size does (that lesson then has nothing to see)."""
        own = self.factor(rung, high, wide)
        if moves is None or moves(own) is None or moves(own) >= SHOWS_PX:
            return own
        bigger = [f for f in self.rungs(high, wide) if f < own and moves(f) >= SHOWS_PX]
        return max(bigger) if bigger else 1

    def truth_at(self, frame: np.ndarray, factor: int) -> np.ndarray:
        """Intention (BUILD_LOG 876): the frame made `factor` times smaller (area-averaged)."""
        return _smaller(np.asarray(frame, dtype=np.float64), int(factor))

    def truth(self, frame: np.ndarray, rung: int) -> np.ndarray:
        """Intention: the frame at this rung's size (area-averaged) — the truth that lesson is taught to."""
        _, high, wide = frame.shape
        return _smaller(np.asarray(frame, dtype=np.float64), self.factor(rung, high, wide))
