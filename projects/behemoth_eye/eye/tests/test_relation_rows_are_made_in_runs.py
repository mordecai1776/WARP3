# Pathway: projects/behemoth_eye/eye/tests/test_relation_rows_are_made_in_runs.py
# Used by: pytest, CHECK_FIXES.bat.
# Uses: eye/hierarchy/kept_relations.py, eye/hierarchy/summary.py; json, hashlib, math, torch.
# Description: when hierarchy.json's relations are made again, they come out in runs of rows (one piece a run, not one
#   piece a row: 21.4M pieces took 120.8 s, save_phases.jsonl 2026-12-08 20:38Z), with exactly the bytes json.dumps
#   gives - names with any letters, NaN and infinities included (BUILD_LOG 2810).
# User intention: Andrew, 2026-11-11 21:31: "It works in chunks of time and not in the moment and that can cost so
#   much over time." (BUILD_LOG 1574)
"""Intention: same bytes, far fewer pieces."""
import hashlib
import importlib
import json
from types import SimpleNamespace

import torch

kept_mod = importlib.import_module("projects.behemoth_eye.eye.hierarchy.kept_relations")
summary_mod = importlib.import_module("projects.behemoth_eye.eye.hierarchy.summary")


class Book:
    """Intention: a relation book with only what each_standing reads."""

    # Intention: keeps what this made-up stand-in is given, for the test to read back.
    def __init__(self, n: int, names=None) -> None:
        g = torch.Generator().manual_seed(3)
        value = torch.rand((n, n), generator=g) * 2 - 1
        self.t = {"stands": value.abs() > 0.05, "value": value, "shared": torch.rand((n, n), generator=g) * 9}
        self.train = SimpleNamespace(names=names or [f"n{i}" for i in range(n)])

    # Intention: the made-up stand-in's table, giving the code under test only what this test needs.
    def table(self):
        return self.t


def run_made(book):
    """Intention: every piece _made gives, and the sha256 it hands back."""
    gen = kept_mod.KeptRelations.__new__(kept_mod.KeptRelations)._made(book)
    pieces = []
    while True:
        try:
            pieces.append(next(gen))
        except StopIteration as done:
            return pieces, done.value


# Intention: many rows come out in few pieces with the same bytes.
def test_many_rows_come_out_in_few_pieces_with_the_same_bytes():
    book = Book(520)
    pieces, sha = run_made(book)
    out = b"".join(pieces)
    rows = summary_mod.standing(book)
    assert len(rows) > 2 * kept_mod.RUN
    assert out == json.dumps(rows, ensure_ascii=False).encode("utf-8")
    assert sha == hashlib.sha256(out).hexdigest()
    # The old code gave one piece a row (plus "[" and "]").
    assert len(pieces) <= len(rows) // kept_mod.RUN + 3


# Intention: odd names and numbers are written as json dumps writes them.
def test_odd_names_and_numbers_are_written_as_json_dumps_writes_them():
    book = Book(6, names=["café", 'say "hi"', "א", "back\\slash", "tab\tx", "n5"])
    book.t["value"][0, 1] = float("nan")
    book.t["value"][0, 2] = float("inf")
    book.t["value"][1, 2] = -0.0
    book.t["stands"][0, 1] = book.t["stands"][0, 2] = book.t["stands"][1, 2] = True
    pieces, _ = run_made(book)
    assert b"".join(pieces) == json.dumps(summary_mod.standing(book), ensure_ascii=False).encode("utf-8")


# Intention: an empty book is an empty list.
def test_an_empty_book_is_an_empty_list():
    book = Book(0)
    book.train.names = []
    pieces, _ = run_made(book)
    assert b"".join(pieces) == b"[]"
