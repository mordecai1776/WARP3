# WARP2/warp2/refine/tests/test_pages_are_read_by_adding_counts.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/refine/tests/test_pages_are_read_by_adding_counts.py
#  Used by   : pytest.
#  Uses      : warp2/refine/{refinery,merge,proxy,rows,value}.py.
#  Description:
#    Fix 6.5 (check E7). A hub dataset is read page by page by adding each
#    page's counts to what was already counted, not by fitting the whole pool
#    again twice a page — the work grew with the square of the pages (over
#    40 minutes in one test). The decision where to stop is the same as the
#    full refit's: the old reading is kept here as the reference.
#  User intention (Andrew, 2026-09-23): "refine that down to the most useful";
#    a dataset is read while each page still teaches something new.
# ============================================================================
from __future__ import annotations

import random

from warp2.refine import proxy
from warp2.refine.merge import Merge
from warp2.refine.proxy import NgramLearner
from warp2.refine.refinery import Refinery
from warp2.refine.rows import text_of
from warp2.refine.value import held_out

WORDS = ["cat", "dog", "sat", "ran", "on", "the", "mat", "rug", "big", "small", "red", "blue",
         "a", "is", "was", "and", "under", "over", "tree", "house"]


def _pages(seed: int, pages: int, size: int) -> list:
    """Intention: pages of distinct rows of made-up sentences; later pages drift to other words."""
    rnd = random.Random(seed)
    out = []
    for p in range(pages):
        vocab = WORDS[: 8 + p * 2] if seed % 2 else WORDS
        out.append([{"id": f"s{seed}p{p}r{i}", "input": " ".join(rnd.choice(vocab) for _ in range(rnd.randint(3, 9))),
                     "targets": [], "sources": [f"hub:t{seed}"]} for i in range(size)])
    return out


class _Sources:
    """Intention: a hub that serves the given pages, then an empty one."""

    def __init__(self, pages: list) -> None:
        self.pages, self.asked = pages, 0

    def hub_page(self, name: str, page: int) -> list:
        self.asked = max(self.asked, page + 1)
        return self.pages[page] if page < len(self.pages) else []


def _old_read(sources, merged: Merge, learner) -> tuple:
    """Intention: the reading as it was before fix 6.5 — the whole pool fitted twice a page — the reference."""
    page, taught = 0, False
    while True:
        before = [text_of(r) for r in merged.pool() if not held_out(r)]
        rows = sources.hub_page("x", page)
        if not rows:
            return taught or page == 0 and not before, page
        merged.add(rows)
        pool = merged.pool()
        train = [text_of(r) for r in pool if not held_out(r)]
        test = [text_of(r) for r in pool if held_out(r)]
        if len(train) == len(before):
            return taught, page
        if before and test:
            learner.over(train + test)
            if learner.score(learner.fit(train), test) <= learner.score(learner.fit(before), test):
                return taught, page
        taught = True
        page += 1


def _new_read(tmp_path, pages: list) -> tuple:
    """Intention: the refinery's own reading of the same pages; (taught, the page it stopped on)."""
    refinery = Refinery(tmp_path)
    refinery.sources = _Sources(pages)
    taught = refinery._read("x", Merge(), NgramLearner(2))
    return taught, refinery.sources.asked - 1


def test_the_stop_is_the_same_as_the_full_refit(tmp_path):
    """Intention: adding counts measures exactly what refitting measured, so
    every dataset stops on the same page with the same answer."""
    for seed in range(12):
        pages = _pages(seed, 6, 25)
        old = _old_read(_Sources(pages), Merge(), NgramLearner(2))
        assert _new_read(tmp_path / str(seed), pages) == old, seed


def test_each_row_is_counted_once(tmp_path, monkeypatch):
    """Intention (E7): the work is the rows read, not the rows read times the pages."""
    added = []
    real = proxy.Counts.add

    def counted(self, text, weight=1.0):
        """Intention: every text counted into any model, noted."""
        added.append(text)
        return real(self, text, weight)

    monkeypatch.setattr(proxy.Counts, "add", counted)
    pages = [[{"id": f"p{p}r{i}", "input": f"word{p} {i} cat sat on mat number{i % 7}", "targets": [],
               "sources": ["hub:x"]} for i in range(30)] for p in range(8)]
    refinery, merged = Refinery(tmp_path), Merge()
    refinery.sources = _Sources(pages)
    refinery._read("x", merged, NgramLearner(2))
    # Intention: a near repeat joins the row it repeats (merge.py) and is not
    # a new row, so the rows counted are the pool's own training rows.
    assert refinery.sources.asked > 2
    assert len(added) == sum(1 for r in merged.pool() if not held_out(r))
