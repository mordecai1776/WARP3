# WARP3/projects/behemoth_eye/eye/tests/test_web_edges_are_read_a_row_at_a_time.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_web_edges_are_read_a_row_at_a_time.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/relations/web_edges.py (each_edge_of); numpy, torch.
#  Description:
#    concept_web.json's edges are made by each_edge_of. Measured
#    2026-12-06 (state/models/eye/save_phases.jsonl): 13.2M edges took
#    168-206 s of every save, each number read from its table on its own.
#    Here: each_edge_of never reads one number of a table on its own, and its
#    edges are the same edges, keys, numbers and order as the one-at-a-time
#    walk (archived in archive/2026-12-06_web_edges_by_row/web_edges.py,
#    copied below as _one_by_one). BUILD_LOG 2751.
#  User intention (Andrew, 2026-11-11 21:31): "It works in chunks of time and
#    not in the moment and that can cost so much over time."
# ============================================================================
from __future__ import annotations

import importlib
from types import SimpleNamespace

import numpy as np
import torch

web_edges = importlib.import_module("projects.behemoth_eye.eye.relations.web_edges")
_KINDS = ("value", "synonym", "opposite", "broader", "shared", "stands")


class _NoOneByOne(np.ndarray):
    """Intention: a table that refuses to be read one number at a time."""

    # Intention: an element read only as a whole row or block; one element on its own fails the test.
    def __getitem__(self, key):
        if isinstance(key, tuple) and len(key) == 2 and all(isinstance(k, (int, np.integer)) for k in key):
            raise AssertionError("one number read on its own")
        return super().__getitem__(key)


def _book(n, dtype, seed=7):
    """Intention: a random book with rows that draw nothing and names the order table does not hold."""
    g = torch.Generator().manual_seed(seed)
    names = [f"name {k}" for k in range(n)]
    table = {k: (torch.rand((n, n), generator=g) * 2 - 1).to(dtype) for k in ("value", "synonym", "opposite", "broader")}
    table["shared"] = (torch.rand((n, n), generator=g) * 300).floor().to(dtype)
    table["stands"] = torch.rand((n, n), generator=g) > 0.6
    table["stands"][2, :] = False
    table["value"][2, :] = 0
    order = torch.rand((n, n), generator=g)
    index = {a: k for k, a in enumerate(names) if k % 5}
    return SimpleNamespace(train=SimpleNamespace(names=names), table=lambda: table,
                           order=SimpleNamespace(of=lambda: order, index=index))


def _one_by_one(book, side, min_weight):
    """Intention: the old walk, as it was, for the comparison."""
    names = book.train.names
    n = len(names)
    raw = book.table()
    t = {k: web_edges._plain(raw[k]) for k in _KINDS}
    order = web_edges._plain(book.order.of())
    where = book.order.index
    drawn = np.triu(((np.abs(t["value"]) >= min_weight) | t["stands"].astype(bool))[:n, :n], k=1)
    for i, j in zip(*np.nonzero(drawn)):
        i, j = int(i), int(j)
        a, b = names[i], names[j]
        edge = {"source": a, "target": b, "side": side,
                "value": round(float(t["value"][i, j]), 4), "synonym": round(float(t["synonym"][i, j]), 4),
                "opposite": round(float(t["opposite"][i, j]), 4), "broader": round(float(t["broader"][i, j]), 4),
                "shared": round(float(t["shared"][i, j]), 1), "stands": bool(t["stands"][i, j])}
        if a in where and b in where:
            edge["order"] = round(float(order[where[a], where[b]]), 4)
        yield edge


def test_web_edges_never_read_one_number_on_its_own(monkeypatch):
    """Intention: each table is read a row of drawn twos at a time."""
    book = _book(14, torch.float32)
    want = list(_one_by_one(book, "concepts", 0.5))
    plain = web_edges._plain
    monkeypatch.setattr(web_edges, "_plain", lambda x: plain(x).view(_NoOneByOne))
    got = list(web_edges.each_edge_of(book, "concepts", 0.5))
    assert got == want and got


def test_web_edges_are_the_same_edges_numbers_and_order():
    """Intention: nothing in the file changes - every kind of table the book may hold, every least weight."""
    for dtype in (torch.float32, torch.float64, torch.bfloat16, torch.float16):
        for min_weight in (0.0, 0.3, 2.0):
            book = _book(30, dtype)
            got = list(web_edges.each_edge_of(book, "actions", min_weight))
            assert got == list(_one_by_one(book, "actions", min_weight)), (dtype, min_weight)
            assert got


def test_an_empty_book_draws_nothing():
    """Intention: a book with no names gives no edges."""
    book = SimpleNamespace(train=SimpleNamespace(names=[]))
    assert list(web_edges.each_edge_of(book, "concepts")) == []
