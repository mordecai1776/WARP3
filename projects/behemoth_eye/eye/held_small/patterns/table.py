# WARP3/projects/behemoth_eye/eye/held_small/patterns/table.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/patterns/table.py
#  Used by   : eye/held_small/patterns/{sizes,found,same_parts,grouped_values,
#              near_parts,finder}.py; eye/held_small/patterns/tests/.
#  Uses      : numpy.
#  Description:
#    ONE TABLE: rows by columns, of float values kept bit for bit ("values")
#    or of whole numbers ("numbers"). A table that says which part stands at
#    each place is a table of numbers marked `places` - a pattern that works
#    on what values ARE (their nearness, their resolution) leaves it alone.
#    A table also carries the readings made of it, so a thing counted once
#    is not counted again. It can say what its distinct parts of one size and
#    their places would be, for a reading that counts them as they would be
#    kept (BUILD_LOG 1616c).
#  User intention (Andrew, 2026-11-13 15:48): "Both at the node levels and
#    in clusters" - a table's single values are the nodes; its rows, and the
#    parts its rows are cut into, are the clusters. BUILD_LOG 1611c.
# ============================================================================
"""One table of values or of whole numbers, rows by columns."""
from __future__ import annotations

import numpy as np

VALUES, NUMBERS = "values", "numbers"
# Intention: one odd weight for each place of a part, so a part's values in their order make one number (two parts
# with different values make different numbers but for a chance of one in many millions of millions; the exact parts
# are compared whenever they are kept). Its length is the longest part that can be told apart this way.
WEIGHTS = np.random.default_rng(7).integers(1, 2**63, 1 << 16, dtype=np.uint64) | np.uint64(1)


class Table:
    """Intention: what every pattern is tried on and what every pattern makes - so a pattern's own tables can be
    tried again by the same patterns."""

    def __init__(self, kind: str, rows: np.ndarray, name: str, places: bool = False) -> None:
        """Intention: `values` tables are float32 and kept bit for bit; `numbers` tables are whole numbers."""
        if kind not in (VALUES, NUMBERS):
            raise ValueError(f"a table is of values or of numbers, not {kind!r}")
        rows = np.ascontiguousarray(rows, dtype=np.float32 if kind == VALUES else np.int64)
        if rows.ndim != 2:
            raise ValueError("a table is rows by columns")
        self.kind, self.rows, self.name, self.places = kind, rows, str(name), bool(places)
        self.read: dict = {}

    @property
    def count(self) -> int:
        """Intention: how many values the table holds."""
        return int(self.rows.size)

    def marks(self) -> np.ndarray:
        """Intention: every value as a whole number that is the same exactly when the value is the same bit for bit
        (so -0.0 and 0.0 are two things) - what parts are told apart by."""
        if self.kind == VALUES:
            return self.rows.view(np.uint32).astype(np.uint64)
        return self.rows.astype(np.uint64)

    def distinct(self) -> tuple:
        """Intention: the table's distinct values (by bit), where each value of the table is among them, and how
        often each occurs - counted once a table."""
        if "distinct" not in self.read:
            flat = self.rows.view(np.uint32).ravel() if self.kind == VALUES else self.rows.ravel()
            self.read["distinct"] = np.unique(flat, return_inverse=True, return_counts=True)
        return self.read["distinct"]

    def distinct_parts(self, width: int) -> int:
        """Intention: how many distinct parts of `width` values the table has, cut evenly along its rows - counted by
        one number a part (the exact parts are made only when they are kept), and counted once a table."""
        key = ("parts", int(width))
        if key not in self.read:
            marks = self.marks().reshape(-1, int(width))
            if width == 1:
                self.read[key] = int(np.unique(marks).size)
            else:
                self.read[key] = int(np.unique((marks * WEIGHTS[:width]).sum(axis=1, dtype=np.uint64)).size)
        return self.read[key]

    def parts_and_places(self, width: int) -> tuple:
        """Intention (BUILD_LOG 1616c): the distinct parts of `width` values (a table of the same kind) and which part
        stands at each place - what the same parts would make, found by one number a part, for a reading that counts
        them as they would be kept. Not kept on the table: the places are as large as the table over the width."""
        rows, columns = self.rows.shape
        parts = self.rows.reshape(-1, int(width))
        marks = self.marks().reshape(-1, int(width))
        one = marks.ravel() if width == 1 else (marks * WEIGHTS[:width]).sum(axis=1, dtype=np.uint64)
        _, first, where = np.unique(one, return_index=True, return_inverse=True)
        return (Table(self.kind, np.ascontiguousarray(parts[first]), f"parts of {width}"),
                Table(NUMBERS, where.astype(np.int64).reshape(rows, columns // int(width)), "which part stands where",
                      places=True))

    def cuts(self) -> list:
        """Intention: every part size that cuts the table's rows evenly, the whole row last - from the table's own
        shape, not from a list."""
        columns = int(self.rows.shape[1])
        return [w for w in range(1, columns + 1) if columns % w == 0 and w <= WEIGHTS.size]

    def value_bytes(self) -> int:
        """Intention: the bytes one value takes as it is - four for a float value; for whole numbers, what their
        span from least to most needs."""
        if self.kind == VALUES:
            return 4
        span = int(self.rows.max()) - int(self.rows.min()) if self.count else 0
        return max(1, (max(1, span.bit_length()) + 7) // 8)
