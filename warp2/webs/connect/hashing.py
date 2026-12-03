# WARP3/warp2/webs/connect/hashing.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/connect/hashing.py
#  Used by   : warp2/webs/connect/{sketches,sources}.py.
#  Uses      : numpy, warp2/webs/connect/tables.py (HASHES).
#  Description:
#    Sixteen marks for every number (a thing's or a tag's), worked out from the
#    number alone (splitmix64 with sixteen different starts), so the same
#    thing gets the same marks in every turn and every process. The least
#    mark over a tag's holders is its min-hash: two tags held by nearly the
#    same things share most of their sixteen (the chance one is shared is
#    how much their holders overlap). Kept below 2^63 so SQLite holds them.
#  User intention (Andrew, 2026-11-15 02:42): "When things are the same, they
#    don't have to be repeated." BUILD_LOG 1654c.
# ============================================================================
from __future__ import annotations

import numpy as np

from warp2.webs.connect.tables import HASHES

GOLDEN = np.uint64(0x9E3779B97F4A7C15)
MIX_A = np.uint64(0xBF58476D1CE4E5B9)
MIX_B = np.uint64(0x94D049BB133111EB)


def _mixed(z: np.ndarray) -> np.ndarray:
    """Intention: splitmix64's finish - every bit of the number spread over every bit of the mark."""
    with np.errstate(over="ignore"):
        z = (z ^ (z >> np.uint64(30))) * MIX_A
        z = (z ^ (z >> np.uint64(27))) * MIX_B
        return z ^ (z >> np.uint64(31))


def marks(numbers: np.ndarray) -> np.ndarray:
    """Intention: (len(numbers), HASHES) marks, each below 2^63, the same for the same number everywhere."""
    base = np.asarray(numbers, dtype=np.int64).astype(np.uint64)
    out = np.empty((len(base), HASHES), dtype=np.int64)
    with np.errstate(over="ignore"):
        for k in range(HASHES):
            out[:, k] = (_mixed(base + GOLDEN * np.uint64(k + 1)) >> np.uint64(1)).astype(np.int64)
    return out


def one_mark(numbers: np.ndarray) -> np.ndarray:
    """Intention: one mark a number (the first of its sixteen), for adding up into a set's own signature."""
    base = np.asarray(numbers, dtype=np.int64).astype(np.uint64)
    with np.errstate(over="ignore"):
        return (_mixed(base + GOLDEN) >> np.uint64(1)).astype(np.int64)
