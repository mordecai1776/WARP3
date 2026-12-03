# WARP3/projects/behemoth_eye/eye/held_small/patterns/same_parts.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/patterns/same_parts.py
#  Used by   : eye/held_small/patterns/finder.py (one of the base patterns);
#              eye/held_small/patterns/tests/.
#  Uses      : eye/held_small/patterns/{table,sizes}.py; numpy.
#  Description:
#    PATTERN: THE SAME PART IN MANY PLACES. The table's rows are cut into
#    parts of one size; every distinct part is kept once, and a table of
#    places says which part stands where. Every size that cuts the rows
#    evenly is read, from a single value (the table's distinct values, each
#    once) to the whole row; the finder tries those that can gain. Each
#    reading counts the parts and places as they would be kept (BUILD_LOG
#    1616c), so the finder tries the paths in the right order.
#    Measured 2026-11-13 on the Eye's 265,680 kept rows of 512: as whole
#    rows every one is distinct; cut into parts of 64, 90 percent of the
#    parts are a part already seen (518.9 MB -> 50.5 MB).
#  User intention (Andrew, 2026-11-13 13:34): "the Arithmetic should be done
#    by smaller parts than rows it should work in all the layers that the
#    form compresses." BUILD_LOG 1611c.
# ============================================================================
"""Pattern: the same part in many places - each distinct part once, and which part stands where."""
from __future__ import annotations

import numpy as np

from .sizes import Sizes
from .table import NUMBERS, Table


class SameParts:
    """Intention: clusters that match exactly, at whatever size they match."""

    def readings(self, table: Table, sizes: Sizes, clock=None) -> list:
        """Intention: for every part size that cuts the rows evenly, a reading of what the table would take as parts
        of that size - (bytes, the size). Counted as they would be kept (BUILD_LOG 1616c): a reading in plain bytes was
        twice what the finder made, so better paths were never tried."""
        return [(sizes.as_parts_and_places(table, width), width) for width in table.cuts()]

    def make(self, table: Table, width: int) -> list:
        """Intention: the distinct parts (once each, the same kind of table) and the places - exact."""
        rows, columns = table.rows.shape
        parts = table.rows.reshape(-1, int(width))
        as_one = np.ascontiguousarray(parts).view(np.dtype((np.void, parts.dtype.itemsize * int(width)))).ravel()
        _, first, where = np.unique(as_one, return_index=True, return_inverse=True)
        return [Table(table.kind, parts[first], f"parts of {width}"),
                Table(NUMBERS, where.reshape(rows, columns // int(width)), "which part stands where", places=True)]

    def back(self, made: list, table: Table, width: int) -> np.ndarray:
        """Intention: the table again - each place filled with its part."""
        parts, where = made
        return parts[where.ravel()].reshape(table.rows.shape)

    def said(self, width: int) -> str:
        """Intention: the step in plain words."""
        return f"THE SAME PART IN MANY PLACES, parts of {width}"
