# WARP3/warp2/store/small_kg/sorted_pages.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/small_kg/sorted_pages.py
#  Used by   : warp2/store/small_kg/{ways,kg}.py.
#  Uses      : warp2/store/small_kg/pack.py; numpy.
#  Description:
#    A SORTED PACK READ ONE PAGE AT A TIME. The ways of finding facts (by
#    subject, relation, object, attr, key), the endings and the repeats are
#    each entries in order, cut into pages, each column of each page kept by
#    function. The build wrote the first and last value of every page, so a
#    question asks only the pages that can hold what it wants, and unfolds only
#    the columns it reads.
#  User intention (Andrew, 2026-11-15 13:24): "It should unfold parts of that as
#    needed as it's going".
# ============================================================================
"""A sorted pack: pages found by their first and last value, columns unfolded one at a time."""
from __future__ import annotations

import bisect
from pathlib import Path

import numpy as np

from warp2.store.small_kg.pack import Pack


class SortedPages:
    """Intention: one sorted pack and what the build said of it (firsts, lasts, width)."""

    def __init__(self, path, said: dict) -> None:
        """Intention: the pack at `path`, with its page firsts and lasts and how many columns a page holds."""
        self.path = Path(path)
        self.firsts = list(said.get("firsts") or [])
        self.lasts = list(said.get("lasts") or [])
        self.width = int(said.get("width") or 1)
        self.entries = int(said.get("entries") or 0)
        self.pack = Pack(self.path) if self.path.exists() and self.firsts else None

    @property
    def pages(self) -> int:
        """Intention: how many pages the pack holds."""
        return len(self.firsts)

    def column(self, page: int, column: int) -> np.ndarray:
        """Intention: one column of one page, unfolded."""
        return self.pack.values(page * self.width + column)

    def pages_holding(self, low: int, high: int | None = None) -> range:
        """Intention: the pages whose values can lie between `low` and `high` (both held; one value when no high)."""
        high = low if high is None else high
        if self.pack is None:
            return range(0)
        start = max(0, bisect.bisect_left(self.lasts, low))
        end = bisect.bisect_right(self.firsts, high)
        return range(start, max(start, end))

    def find(self, low: int, high: int | None = None, columns=(1,)) -> list:
        """Intention: for every entry whose first column lies between `low` and `high`, the asked columns - as one
        array per column."""
        high = low if high is None else high
        found = [[] for _ in columns]
        for page in self.pages_holding(low, high):
            keys = self.column(page, 0)
            lo = int(np.searchsorted(keys, low, side="left"))
            hi = int(np.searchsorted(keys, high, side="right"))
            if lo >= hi:
                continue
            for at, column in enumerate(columns):
                found[at].append(keys[lo:hi] if column == 0 else self.column(page, column)[lo:hi])
        return [np.concatenate(parts) if parts else np.zeros(0, dtype=np.int64) for parts in found]

    def find_each(self, values, columns=(1,)) -> list:
        """Intention: `find` for many single values at once - each page unfolded once, and only the pages a wanted
        value can lie in; within a page the values are found by sorted search (the page is in order), and the other
        columns are unfolded only for a page where something was found."""
        wanted = np.unique(np.asarray(list(values), dtype=np.int64))
        found = [[] for _ in columns]
        if not len(wanted) or self.pack is None:
            return [np.zeros(0, dtype=np.int64) for _ in columns]
        firsts = np.asarray(self.firsts, dtype=np.int64)
        lasts = np.asarray(self.lasts, dtype=np.int64)
        for page in self._pages_of(wanted, firsts, lasts):
            inside = wanted[np.searchsorted(wanted, firsts[page], "left"):np.searchsorted(wanted, lasts[page], "right")]
            keys = self.column(page, 0)
            low, high = np.searchsorted(keys, inside, "left"), np.searchsorted(keys, inside, "right")
            hit = high > low
            if not hit.any():
                continue
            places = np.concatenate([np.arange(a, z) for a, z in zip(low[hit].tolist(), high[hit].tolist())])
            for at, column in enumerate(columns):
                found[at].append(keys[places] if column == 0 else self.column(page, column)[places])
        return [np.concatenate(parts) if parts else np.zeros(0, dtype=np.int64) for parts in found]

    @staticmethod
    def _pages_of(wanted: np.ndarray, firsts: np.ndarray, lasts: np.ndarray) -> list:
        """Intention: the pages any of the (sorted) wanted values can lie in, in order - from the first page whose
        last is not below the value to the last page whose first is not above it."""
        start = np.searchsorted(lasts, wanted, "left")
        end = np.searchsorted(firsts, wanted, "right")
        single = end - start == 1
        pages = set(start[single].tolist())
        for a, z in zip(start[~single].tolist(), end[~single].tolist()):
            pages.update(range(a, z))
        return sorted(pages)

    def all_of(self, columns=(0,)):
        """Intention: every page in turn, as the asked columns (for a question about everything)."""
        for page in range(self.pages):
            yield [self.column(page, column) for column in columns]
