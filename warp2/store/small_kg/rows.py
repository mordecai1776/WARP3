# WARP3/warp2/store/small_kg/rows.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/small_kg/rows.py
#  Used by   : warp2/store/small_kg/kg.py.
#  Uses      : warp2/store/small_kg/pack.py; numpy.
#  Description:
#    THE FACTS BY NUMBER. Fact n is row n of rows.pack: ROW_PAGE facts a page,
#    each part a column kept by function. Asked for some facts' parts, only
#    their pages' asked columns are unfolded.
#  User intention (Andrew, 2026-11-15 13:24): "everything's in its smallest
#    form until it's about to be used."
# ============================================================================
"""Facts by number: the asked parts of the asked facts, a page column at a time."""
from __future__ import annotations

from pathlib import Path

import numpy as np

from warp2.store.small_kg.pack import Pack


class Rows:
    """Intention: rows.pack and what the build said of it."""

    def __init__(self, folder, layout: dict) -> None:
        """Intention: the facts' pages in `folder`; their size and columns from the build's layout."""
        self.page_size = int(layout.get("row_page") or 1)
        self.columns = list(layout.get("row_columns") or [])
        self.facts = int(layout.get("facts") or 0)
        path = Path(folder) / "rows.pack"
        self.pack = Pack(path) if path.exists() and self.facts else None

    def column(self, page: int, name: str) -> np.ndarray:
        """Intention: one part of every fact of one page."""
        return self.pack.values(page * len(self.columns) + self.columns.index(name))

    def parts(self, facts, names) -> dict:
        """Intention: the asked parts of the asked facts (numbers 1..facts), each as an array in the order asked."""
        facts = np.asarray(facts, dtype=np.int64)
        out = {name: np.zeros(len(facts), dtype=np.int64) for name in names}
        if not len(facts) or self.pack is None:
            return out
        places = facts - 1
        pages = places // self.page_size
        for page in np.unique(pages).tolist():
            mine = np.nonzero(pages == page)[0]
            inside = places[mine] - page * self.page_size
            for name in names:
                out[name][mine] = self.column(page, name)[inside]
        return out
