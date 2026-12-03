# WARP3/projects/behemoth_eye/eye/held_small/tests/test_an_epoch_names_the_tensors_it_upgraded.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/tests/test_an_epoch_names_the_tensors_it_upgraded.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/held_small/{book,epochs,upkeep}.py; numpy.
#  Description:
#    BUILD_LOG 2230 (relay Codex 595 / Muse 2326, 2333): an epoch's receipt
#    used to give only how many tensors it made smaller and the total gain.
#    Now it names each one: its tag (the blake2b of kind, shape and values),
#    its form now and its bytes now. Proves:
#      - the named tags are exactly the tensors whose form changed (a
#        Chunked upgrade's own chunks made smaller are named too, though the
#        "upgraded" count leaves them out);
#      - each named tag reads back from the book to the same tag (the check
#        a later reader makes from the book, not from the list);
#      - a second epoch with nothing left names none;
#      - the upkeep's Separating carries the names into the turn's receipt.
#  User intention (Andrew, 2026-10-24 ruling): keep everything; receipts a
#    reader can check.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
sys.path.insert(0, str(Path(__file__).resolve().parents[5]))

from behemoth_eye.eye.held_small.book import TensorBook, tag_of  # noqa: E402
from behemoth_eye.eye.held_small.epochs import ModelSeparationEpochs, upgraded_names  # noqa: E402


def _book_with_smaller_forms(tmp_path):
    """Intention: a book holding tensors an epoch can make smaller (repeated chunks, mostly one value)."""
    book = TensorBook(tmp_path / "book", keep_back=False)
    unit = np.sin(np.arange(64, dtype=np.float32))
    book.place(np.tile(unit, 8))
    flat = np.full((16, 16), 0.5, dtype=np.float32)
    flat[2, 3] = -1.25
    book.place(flat)
    return book


def _forms(book) -> dict:
    """Intention: each tensor's form, read from the book's index."""
    return {bytes(r[0]).hex(): int(r[1]) for r in book.index.execute("SELECT tag, form FROM tensor")}


def test_the_epoch_names_exactly_the_tensors_it_made_smaller(tmp_path):
    """Intention: the named tags are the tensors whose form moved from 0, and each reads back to its own tag."""
    book = _book_with_smaller_forms(tmp_path)
    before = _forms(book)
    epoch = ModelSeparationEpochs(book, max_tensors=32, time_budget_s=5.0).run_epoch()
    after = _forms(book)
    moved = {tag for tag, form in after.items() if form != before.get(tag, 0)}
    named = {row["tag"] for row in epoch["upgraded_tensors"]}
    assert epoch["upgraded"] >= 1
    assert named == moved
    assert epoch["upgraded_tensors_not_named"] == 0
    for row in epoch["upgraded_tensors"]:
        assert row["form"] == after[row["tag"]] != 0
        assert tag_of(book.get(bytes.fromhex(row["tag"]))) == bytes.fromhex(row["tag"])


def test_an_epoch_with_nothing_left_names_none(tmp_path):
    """Intention: what an earlier epoch upgraded is not named again by the next."""
    book = _book_with_smaller_forms(tmp_path)
    ModelSeparationEpochs(book, max_tensors=32, time_budget_s=5.0).run_epoch()
    again = ModelSeparationEpochs(book, max_tensors=32, time_budget_s=5.0).run_epoch()
    assert again["upgraded_tensors"] == []


def test_names_are_new_or_changed_rows_only():
    """Intention: a row already in the record and unchanged is not this epoch's upgrade."""
    old = (b"\x01" * 16, "p", 0, 10, "<f4", "4", 2, b"")
    new = (b"\x02" * 16, "p", 8, 12, "<f4", "4", 3, b"")
    moved = (b"\x01" * 16, "p", 20, 6, "<f4", "4", 4, b"")
    assert upgraded_names({old[0]: old}, {old[0]: old, new[0]: new}) == [
        {"tag": new[0].hex(), "form": 3, "bytes": 12}]
    assert upgraded_names({old[0]: old}, {old[0]: moved}) == [{"tag": old[0].hex(), "form": 4, "bytes": 6}]


def test_the_turn_receipt_carries_the_names(tmp_path):
    """Intention: the upkeep's Separating adds each epoch's names to what the turn says."""
    from behemoth_eye.eye.held_small.upkeep import Measures, Separating

    book = _book_with_smaller_forms(tmp_path)
    work = Separating(book, Measures(tmp_path))
    work.do(True, 5.0)
    assert work.done["upgraded"] >= 1
    # A Chunked upgrade can also make its new chunks smaller (its fractal step); those are real upgrades that the
    # "upgraded" count leaves out, so the names may be more than the count, never fewer.
    assert len(work.done["upgraded_tensors"]) >= work.done["upgraded"]
    for row in work.done["upgraded_tensors"]:
        assert row["form"] != 0
        assert tag_of(book.get(bytes.fromhex(row["tag"]))) == bytes.fromhex(row["tag"])
