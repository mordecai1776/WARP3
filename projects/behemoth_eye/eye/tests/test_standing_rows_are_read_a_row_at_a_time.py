# WARP3/projects/behemoth_eye/eye/tests/test_standing_rows_are_read_a_row_at_a_time.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_standing_rows_are_read_a_row_at_a_time.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/hierarchy/summary.py (each_standing); torch.
#  Description:
#    hierarchy.json's relations are made by each_standing. Measured
#    2026-12-06 20:40Z (state/models/eye/save_phases.jsonl): 13.2M standing
#    twos took 143 s of a 363 s save, read one tensor element at a time.
#    Here: each_standing never reads one element of the value or shared
#    table on its own, and its rows are the same rows, numbers and order
#    as the one-at-a-time walk (archived in
#    archive/2026-12-06_standing_rows_by_row/summary.py). BUILD_LOG 2749.
#  User intention (Andrew, 2026-11-11 21:31): "It works in chunks of time and
#    not in the moment and that can cost so much over time."
# ============================================================================
from __future__ import annotations

import importlib
from types import SimpleNamespace

import torch

summary = importlib.import_module("projects.behemoth_eye.eye.hierarchy.summary")


class _NoOneByOne:
    """Intention: a table that refuses to be read one element at a time."""

    # Intention: the table this stand-in wraps.
    def __init__(self, tensor) -> None:
        self.tensor = tensor

    # Intention: an element read only as a whole row or block; one element on its own fails the test.
    def __getitem__(self, key):
        if isinstance(key, tuple) and len(key) == 2 and all(isinstance(k, int) for k in key):
            raise AssertionError("one element read on its own")
        return self.tensor[key]


def _book(table, names):
    """Intention: the least a relation book shows each_standing."""
    return SimpleNamespace(train=SimpleNamespace(names=names), table=lambda: table)


def _one_by_one(table, names):
    """Intention: the old walk, as it was, for the comparison."""
    for i in range(len(names)):
        for offset in table["stands"][i, i + 1:].nonzero().flatten().tolist():
            j = i + 1 + offset
            yield [names[i], names[j], round(float(table["value"][i, j]), 4), round(float(table["shared"][i, j]), 1)]


def _table(n, dtype):
    """Intention: a random symmetric book with some rows that have nothing standing."""
    g = torch.Generator().manual_seed(7)
    stands = torch.rand((n, n), generator=g) > 0.6
    stands[3, :] = False
    stands[n - 1, :] = False
    value = (torch.rand((n, n), generator=g) * 2 - 1).to(dtype)
    shared = (torch.rand((n, n), generator=g) * 300).to(dtype)
    return {"stands": stands, "value": value, "shared": shared}


def test_standing_rows_never_read_one_element_on_its_own():
    """Intention: the value and shared tables are read a row of standing twos at a time."""
    table = _table(12, torch.float32)
    guarded = {"stands": table["stands"], "value": _NoOneByOne(table["value"]),
               "shared": _NoOneByOne(table["shared"])}
    names = [f"n{k}" for k in range(12)]
    assert list(summary.each_standing(_book(guarded, names))) == list(_one_by_one(table, names))


def test_standing_rows_are_the_same_rows_numbers_and_order():
    """Intention: nothing in the file changes - every kind of table the book may hold."""
    for dtype in (torch.float32, torch.float64, torch.bfloat16, torch.float16):
        table = _table(40, dtype)
        names = [f"name {k}" for k in range(40)]
        rows = list(summary.each_standing(_book(table, names)))
        assert rows == list(_one_by_one(table, names)), dtype
        assert rows
