# WARP2/warp2/refine/groups.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/refine/groups.py
#  Used by   : warp2/refine/refinery.py.
#  Uses      : warp2/refine/simhash.py, warp2/refine/rows.py; stdlib math.
#  Description:
#    Rows grouped by how they read: rows whose fingerprints share their
#    leading bits are one group. A group, not a row, is what is weighed, kept,
#    compressed or removed — one row's effect is too small to measure, a
#    group's is not.
#  User intention (Andrew, 2026-09-23): "train on weighted groups of those".
# ============================================================================
from __future__ import annotations

import math

from warp2.refine.rows import text_of
from warp2.refine.simhash import BITS, fingerprint


def bits_for(count: int, offset: int = 0) -> int:
    """How many leading bits make the groups: about the square root of the rows, as groups.

    Intention: MEASURED FROM THE SIZE, NOT PICKED. √n groups of √n rows each
    is the balance between groups too small to measure and too big to tell
    apart; `offset` is the refinery's own setting, moved by how runs went
    (warp2/refine/ledger.py).
    """
    if count <= 1:
        return 0
    return max(0, min(BITS, round(math.log2(math.sqrt(count))) + int(offset)))


def group(rows: list, offset: int = 0) -> dict:
    """{group key: [rows]} by the leading bits of each row's fingerprint."""
    bits = bits_for(len(rows), offset)
    out: dict = {}
    for row in rows:
        mark = fingerprint(text_of(row))
        key = f"g{mark >> (BITS - bits):0{max(1, (bits + 3) // 4)}x}" if bits else "g0"
        out.setdefault(key, []).append(row)
    return out
