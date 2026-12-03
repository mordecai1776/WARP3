# WARP3/projects/behemoth_eye/eye/held_small/tests/test_nothing_let_go_is_lost.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/tests/test_nothing_let_go_is_lost.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/held_small/book.py (TensorBook), eye/held_small/kept_back.py (KeptBack, folder_of),
#              eye/held_small/epochs.py (ModelSeparationEpochs), eye/held_small/upkeep.py (one_turn, RETIRED),
#              eye/turn_clock.py (turn); numpy.
#  Description:
#    A tensor a book lets go is kept back first and reads back the same values - from plain values, and from a smaller
#    form it was kept in - while its place in the book is given to the next tensor; every time it is let go is counted.
#    The kept-back book keeps nothing back itself. A retired page is taken into the kept-back book whole, read back byte
#    for byte, and its raw file let go; the turn runs the epochs on the kept-back book too.
#  User intention (Andrew, 2026-11-23 22:03: "all should be saved so none are lost"; 22:09: "fix it and have it
#    dehydrate it then compress it insted"). BUILD_LOG 2224.
# ============================================================================
"""Nothing a tensor book lets go is lost."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
sys.path.insert(0, str(Path(__file__).resolve().parents[5]))

import numpy as np

from behemoth_eye.eye.held_small.book import TensorBook
from behemoth_eye.eye.held_small.kept_back import folder_of
from behemoth_eye.eye.turn_clock import turn


def _weights(seed: int, rows: int = 64) -> np.ndarray:
    """Intention: trained-like weights - few distinct values - so a smaller form exists for them."""
    levels = np.linspace(-1, 1, 7).astype(np.float32)
    return levels[np.random.default_rng(seed).integers(0, 7, (rows, 32))]


def test_a_let_go_tensor_is_kept_back_and_reads_back_the_same(tmp_path):
    book = TensorBook(tmp_path / "book")
    old = _weights(1)
    place = book.place(old)
    book.hold([place[0]])
    book.let_go([place[0]])
    assert not book.has(place[0])                                # gone from the book: its place is room
    kept = book.kept_back()
    assert kept.versions(place[0]) == 1 and np.array_equal(kept.read(place[0], book), old)
    new = book.place(_weights(2))                                # the room is used again ...
    assert np.array_equal(kept.read(place[0], book), old)        # ... and the old version is still whole
    again = book.place(old)
    book.hold([again[0]])
    book.let_go([again[0]])
    assert kept.versions(place[0]) == 2                          # each letting go is counted, the values kept once
    assert kept.book.count() == 1
    assert not folder_of(kept.book.home).exists()                # the kept-back book keeps nothing back itself
    book.close()
    assert new


def test_a_tensor_let_go_from_a_smaller_form_reads_back_the_same(tmp_path):
    from behemoth_eye.eye.held_small.epochs import ModelSeparationEpochs
    book = TensorBook(tmp_path / "book")
    values = _weights(3, rows=512)
    place = book.place(values)
    book.hold([place[0]])
    ModelSeparationEpochs(book, max_tensors=8, time_budget_s=30.0).run_epoch()
    assert int(book.where(place[0])[6]) != 0                     # kept in a smaller form now
    book.let_go([place[0]])
    assert np.array_equal(book.kept_back().read(place[0], book), values)
    book.close()


def test_a_retired_page_is_taken_in_whole_and_the_turn_compresses_what_is_kept_back(tmp_path):
    from behemoth_eye.eye.held_small.upkeep import RETIRED, one_turn
    home = tmp_path / "book"
    book = TensorBook(home)
    held = []
    for k in range(12):
        place = book.place(_weights(10 + k))
        book.hold([place[0]])
        held.append(place[0])
    book.let_go(held[:6])
    retired = home.parent / RETIRED
    retired.mkdir()
    raw = np.random.default_rng(9).integers(0, 255, 50_000, dtype=np.uint8).tobytes()
    (retired / "page-ab.g1.bin").write_bytes(raw)
    with turn(60.0):
        said = one_turn(book)
    assert said["pages_taken_in"] == 1 and not (retired / "page-ab.g1.bin").exists()
    assert book.kept_back().page("page-ab.g1.bin") == raw
    assert said["kept_back_epochs"] >= 1
    for tag in held[:6]:
        assert book.kept_back().versions(tag) == 1
    book.close()
