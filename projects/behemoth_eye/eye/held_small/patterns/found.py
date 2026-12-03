# WARP3/projects/behemoth_eye/eye/held_small/patterns/found.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/patterns/found.py
#  Used by   : eye/held_small/patterns/finder.py;
#              eye/held_small/patterns/tests/.
#  Uses      : eye/held_small/patterns/table.py; numpy.
#  Description:
#    HOW ONE TABLE ENDED UP KEPT: as it is, or by a pattern - with how each
#    of that pattern's own tables ended up kept in turn. It knows its size
#    in bytes, can give every value back (`back` - the proof that nothing is
#    lost), and can say itself in plain words, a line a table.
#  User intention (Andrew, 2026-11-13 15:48): "do it all over again until
#    there is no more gain form the system" - what is found is a tree of
#    steps that ends, at each branch, where a further step gained nothing.
#    BUILD_LOG 1611c.
# ============================================================================
"""How one table ended up kept, its size, its values back, and its account in plain words."""
from __future__ import annotations

import numpy as np

from .table import Table


class Found:
    """Intention: one table and the least way found to keep it."""

    def __init__(self, table: Table, size: int, as_it_is: int, pattern=None, how=None, tables: list = ()) -> None:
        """Intention: `pattern` None means the table is kept as it is; otherwise `tables` are how each of the
        pattern's own tables was kept."""
        self.table, self.size, self.as_it_is = table, int(size), int(as_it_is)
        self.pattern, self.how, self.tables = pattern, how, list(tables)

    def back(self) -> np.ndarray:
        """Intention: the table's values again from what is kept - bit for bit, or the pattern is wrong."""
        if self.pattern is None:
            return self.table.rows
        return self.pattern.back([kept.back() for kept in self.tables], self.table, self.how)

    def steps(self) -> int:
        """Intention: how many pattern steps deep the keeping goes below this table (nought: kept as it is)."""
        return 0 if self.pattern is None else 1 + max(kept.steps() for kept in self.tables)

    def said(self, depth: int = 0) -> list:
        """Intention: the account in plain words - a line a table: what it is, what it takes as it is, what it was
        kept as."""
        rows, columns = self.table.rows.shape
        kind = "places" if self.table.places else self.table.kind
        line = f"{'   ' * depth}{self.table.name}  [{kind}, {rows} x {columns}]  as it is {self.as_it_is} bytes"
        if self.pattern is None:
            return [line + "  -> kept as it is"]
        out = [line + f"  -> {self.pattern.said(self.how)}: {self.size} bytes"]
        for kept in self.tables:
            out.extend(kept.said(depth + 1))
        return out
