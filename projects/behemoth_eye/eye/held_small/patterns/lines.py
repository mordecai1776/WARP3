# WARP3/projects/behemoth_eye/eye/held_small/patterns/lines.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/patterns/lines.py
#  Used by   : eye/held_small/patterns/near_parts.py;
#              eye/held_small/patterns/tests/.
#  Uses      : eye/held_small/patterns/table.py (WEIGHTS); numpy.
#  Description:
#    THE LINES PARTS ARE LAID IN, SO THAT NEAR PARTS LIE SIDE BY SIDE. To
#    find, for every part, a near part without measuring every part against
#    every other (work that grows with the square of the parts), the parts
#    are laid in a line and each is measured only against those beside it.
#    One line misses much, so there are two SOURCES of lines, each giving
#    one line after another for as long as it is asked:
#      weighings - the parts in the order of one weighing of their values
#                  (each value's size pressed down first, so a few huge
#                  values do not decide the order); every line a different
#                  weighing;
#      pieces    - the parts cut into pieces of one size, one line for each
#                  piece along the part: parts whose piece there is the same,
#                  bit for bit, lie together.
#    How many lines are used is not set here: whoever lays the parts stops
#    asking a source when a line of it gains nothing (near_parts.py).
#    Measured 2026-11-13 on the tags half of the Eye's rows: weighings alone
#    left the differences at 5.05 MB; with the piece lines, 3.26 MB.
#  User intention (Andrew, 2026-11-13 15:48): "Both at the node levels and
#    in clusters" - these lines are how the clusters are found.
#    BUILD_LOG 1611c.
# ============================================================================
"""The lines parts are laid in so near parts lie side by side: by weighings of their values, and by their pieces."""
from __future__ import annotations

import numpy as np

from .table import WEIGHTS


def pressed(values: np.ndarray) -> np.ndarray:
    """Intention: each value with its size pressed down (a value a million times larger counts about fourteen times
    as much, not a million), and what is not a number counted as nought - what the weighings weigh."""
    as_numbers = np.asarray(values, dtype=np.float64)
    return np.arcsinh(np.where(np.isfinite(as_numbers), as_numbers, 0.0))


def weighings(weighed: np.ndarray, seed: int = 11):
    """Intention: one line after another, each the parts in the order of a different weighing of their values. The
    seed only makes the same table give the same lines every time."""
    chance = np.random.default_rng(seed)
    while True:
        yield np.argsort(weighed @ chance.normal(size=weighed.shape[1]), kind="stable")


def pieces(marks: np.ndarray, weighed: np.ndarray, piece: int, seed: int = 11):
    """Intention: one line for each piece of `piece` values along the part - the parts whose piece there is the same
    lie together, and among those, in the order of one weighing. It ends when every piece has had its line."""
    spread = weighed @ np.random.default_rng(seed).normal(size=weighed.shape[1])
    for at in range(0, marks.shape[1] - piece + 1, piece):
        same = (marks[:, at:at + piece] * WEIGHTS[:piece]).sum(axis=1, dtype=np.uint64)
        yield np.lexsort((spread, same))
