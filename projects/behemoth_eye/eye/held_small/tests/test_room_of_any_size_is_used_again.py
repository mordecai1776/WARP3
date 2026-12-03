# WARP3/projects/behemoth_eye/eye/held_small/tests/test_room_of_any_size_is_used_again.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/tests/test_room_of_any_size_is_used_again.py
#  Used by   : pytest.
#  Uses      : eye/held_small/{book,epochs,forms}.py; numpy.
#  Description:
#    Proves:
#      - a tensor is written over the smallest left place that holds it, and
#        what is over of that place stays room (it used to need a place of
#        exactly its size, or the page grew);
#      - an upgrade with no room to move into is written at a page's end only
#        while the book's room stays within its largest tensor; past that the
#        tensor stays as it is - and everything still reads back bit for bit;
#      - separation epochs over a book of model-like weights make what is
#        kept smaller WITHOUT the pages on disk growing past one tensor's
#        worth (measured before: 3 percent off what was kept, the pages
#        doubled);
#      - an epoch always gets somewhere, whatever its time, and an epoch with
#        nothing left to try does nothing and says so (it used to divide by
#        nought);
#      - a base made for a cohort that no member came to lean on is let go.
#  User intention (Andrew, 2026-11-11 22:02-22:25): separations "happen in
#    epochs ... And time and gain is the judge". 2026-11-13 10:06: "build
#    something for that just to have something in place and then we will
#    alter or refine from there." BUILD_LOG 1602c.
# ============================================================================
"""Intention: left room of any size is used again, and making tensors smaller does not make the pages grow."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
sys.path.insert(0, str(Path(__file__).resolve().parents[5]))

from behemoth_eye.eye.held_small.book import TensorBook  # noqa: E402
from behemoth_eye.eye.held_small.epochs import ModelSeparationEpochs  # noqa: E402
from behemoth_eye.eye.held_small.forms import Rows  # noqa: E402


def _pages(book) -> int:
    """Intention: what the book's pages take on disk."""
    return sum(page.stat().st_size for page in book.home.glob("page-*.bin"))


def _kept(book) -> int:
    """Intention: the bytes the kept tensors take."""
    return int(book.index.execute("SELECT COALESCE(SUM(bytes), 0) FROM tensor").fetchone()[0])


def _bytes(rows: int, wide: int, seed: int) -> np.ndarray:
    """Intention: bytes no form makes smaller, every row different."""
    return np.random.default_rng(seed).integers(0, 256, size=(rows, wide), dtype=np.uint8)


def _same_bits(a: np.ndarray, b: np.ndarray) -> bool:
    """Intention: the same kind, shape and bytes."""
    return a.dtype == b.dtype and a.shape == b.shape and a.tobytes() == b.tobytes()


def test_a_tensor_is_written_over_the_smallest_left_place_that_holds_it(tmp_path):
    """Intention: left places of 4096 and 1024 bytes; a tensor of 600 goes into the 1024 one and 424 stay room; one of
    3000 into the 4096 one; one of 5000 fits nowhere and the page grows by exactly that."""
    book = TensorBook(tmp_path / "book")
    try:
        big, small = _bytes(64, 64, 1), _bytes(16, 64, 2)
        at_big, at_small = book.place(big), book.place(small)
        book.hold([at_big[0], at_small[0]])
        assert book.let_go([at_big[0], at_small[0]]) == 2 and book.room() == 4096 + 1024
        pages = _pages(book)
        a = _bytes(1, 600, 3)
        at_a = book.place(a)
        assert (at_a[1], at_a[2]) == (at_small[1], at_small[2]) and book.room() == 4096 + 424
        b = _bytes(1, 3000, 4)
        at_b = book.place(b)
        assert (at_b[1], at_b[2]) == (at_big[1], at_big[2]) and book.room() == 1096 + 424
        assert _pages(book) == pages, "nothing was written at a page's end"
        c = _bytes(1, 5000, 5)
        at_c = book.place(c)
        assert _pages(book) == pages + 5000 and book.room() == 1096 + 424
        for values, place in ((a, at_a), (b, at_b), (c, at_c)):
            assert _same_bits(book.at(place), values)
        assert book.used_again == 2
    finally:
        book.close()


def test_an_upgrade_does_not_pile_room_up(tmp_path):
    """Intention: the first upgrade may leave its old place behind (the room stays within the largest tensor); a
    second one that would have to be written at a page's end as well is not made - the tensor stays as it is."""
    book = TensorBook(tmp_path / "book")
    try:
        one = np.ascontiguousarray(np.tile(np.arange(64, dtype=np.uint8), (64, 1)))
        two = np.ascontiguousarray(np.tile(np.arange(64, dtype=np.uint8)[::-1], (64, 1)))
        at_one, at_two = book.place(one), book.place(two)
        first = book.upgrade(at_one[0], Rows.number, ())
        assert first is not None and book.room() == 4096
        book.place(_bytes(1, 4000, 7))          # something else takes most of the room that was left
        assert book.room() == 96
        pages = _pages(book)
        assert book.upgrade(at_two[0], Rows.number, ()) is None, "no room to move into, and room would pass the largest"
        assert _pages(book) == pages and int(book.where(at_two[0])[6]) == 0
        assert _same_bits(book.at(at_one), one) and _same_bits(book.at(at_two), two)
    finally:
        book.close()


def test_epochs_make_what_is_kept_smaller_without_the_pages_growing(tmp_path):
    """Intention: weights like a model's - layers of one shape from one making, and tables with a few repeated rows.
    The epochs go through the whole book; what is kept gets smaller, the pages on disk grow by less than one
    tensor's worth, and every tensor reads back bit for bit by the place it was first given."""
    book = TensorBook(tmp_path / "book")
    try:
        made = np.random.default_rng(0)
        kept = []
        for _ in range(24):
            values = (made.standard_normal((128, 128)) * 0.02).astype("<f4")
            kept.append((values, book.place(values)))
        for _ in range(6):
            values = (made.standard_normal((200, 64)) * 0.02).astype("<f4")
            values[150:] = values[0]
            kept.append((values, book.place(values)))
        pages, was = _pages(book), _kept(book)
        largest = max(int(place[3]) for _values, place in kept)
        epochs = ModelSeparationEpochs(book, max_tensors=8, time_budget_s=30.0)
        seen = [epochs.run_epoch() for _ in range(12)]
        assert sum(e["upgraded"] for e in seen) >= 6 and seen[-1]["left_to_try"] == 0
        assert seen[-1]["inspected"] == 0 and seen[-1]["upgraded"] == 0 and seen[-1]["gain_per_second"] == 0.0
        assert _kept(book) < was, "what is kept is smaller"
        assert _pages(book) <= pages + 2 * largest, "and the pages did not grow for it (they doubled before)"
        assert book.room() <= _pages(book) - _kept(book)
        for values, place in kept:
            assert _same_bits(book.at(place), values)
        again = TensorBook(tmp_path / "book")
        try:
            for values, place in kept:
                assert _same_bits(again.at(place), values)
        finally:
            again.close()
    finally:
        book.close()


def test_an_epoch_always_gets_somewhere(tmp_path):
    """Intention: with almost no time, an epoch still looks at one tensor and notes it; the next looks at the next."""
    book = TensorBook(tmp_path / "book")
    try:
        for seed, rows in enumerate((48, 40, 32)):
            book.place(_bytes(rows, 64, seed))
        epochs = ModelSeparationEpochs(book, max_tensors=8, time_budget_s=0.0)
        epochs.time_budget_s = 0.0
        seen = [epochs.run_epoch() for _ in range(4)]
        assert [e["inspected"] for e in seen] == [1, 1, 1, 0]
        assert [e["left_to_try"] for e in seen] == [2, 1, 0, 0]
    finally:
        book.close()


def test_a_base_no_member_leans_on_is_let_go(tmp_path):
    """Intention: a cohort whose members cannot move (no room, and the book's room may not grow) leaves no base behind:
    the base made for it is let go at once, and its place is room the next tries move into."""
    book = TensorBook(tmp_path / "book")
    try:
        shared = np.zeros((32, 32), dtype=np.float32)
        shared[0, :] = np.arange(32, dtype=np.float32)
        places = []
        for index in range(3):
            values = shared.copy()
            values[index + 1, index] = float(index + 10)
            places.append((values, book.place(values)))
        pages = _pages(book)
        epochs = ModelSeparationEpochs(book, max_tensors=8, time_budget_s=30.0)
        book._largest = lambda: 0        # as a book whose room may not grow at all
        said = epochs.run_epoch()
        assert said["by_form"][1] == 0, "no member could lean on the base"
        mine = {bytes(place[0]) for _values, place in places}
        loose = {bytes(row[0]) for row in book.index.execute("SELECT tag FROM tensor WHERE tag NOT IN (SELECT tag FROM held)")}
        assert loose <= mine, "and no base was left in the book, pointed at by nothing"
        assert _pages(book) <= pages + 2 * 4096
        for values, place in places:
            assert _same_bits(book.at(place), values)
    finally:
        book.close()
