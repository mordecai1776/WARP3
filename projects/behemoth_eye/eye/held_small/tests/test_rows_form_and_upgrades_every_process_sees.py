# WARP3/projects/behemoth_eye/eye/held_small/tests/test_rows_form_and_upgrades_every_process_sees.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/tests/test_rows_form_and_upgrades_every_process_sees.py
#  Used by   : pytest.
#  Uses      : eye/held_small/{forms,book,epochs}.py; numpy.
#  Description:
#    Proves:
#      - form 4 (Rows) keeps each distinct row of a tensor once and reads it
#        back bit for bit (fractions, half fractions, whole numbers, three
#        dimensions; -0.0 is not 0.0; the same NaN bytes are one row), and
#        `parts` hands back the distinct rows and the places without making
#        the tensor whole;
#      - a book opened EARLIER (as another process has it) still reads a
#        tensor right after a second book upgraded it and something else was
#        written over the place it left - the fault this entry closes;
#      - the place an upgrade leaves is not given away until the index says
#        the new place and the count of upgrades has moved;
#      - separation epochs go on from where the last one stopped, reach the
#        bottom of the book, and start again at the top.
#  User intention (Andrew, 2026-11-13 10:06): "it should have been part of
#    something greater that allowed the models to be used in a dehydrated
#    form ... build something for that just to have something in place".
#    BUILD_LOG 1600c.
# ============================================================================
"""Intention: the rows form reads back exactly, and an upgrade is seen by every book open on the same folder."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
sys.path.insert(0, str(Path(__file__).resolve().parents[5]))

from behemoth_eye.eye.held_small.book import TensorBook  # noqa: E402
from behemoth_eye.eye.held_small.epochs import ModelSeparationEpochs  # noqa: E402
from behemoth_eye.eye.held_small.forms import Forms, Rows, distinct_rows  # noqa: E402


def _same_bits(a: np.ndarray, b: np.ndarray) -> bool:
    """Intention: the same kind, shape and bytes."""
    return a.dtype == b.dtype and a.shape == b.shape and a.tobytes() == b.tobytes()


def _repeating(kind: str, rows: int = 12, wide: int = 16) -> np.ndarray:
    """Intention: a table of `rows` rows of which only three are different, made by count."""
    three = (np.arange(3 * wide).reshape(3, wide) % 251).astype(kind)
    return np.ascontiguousarray(three[np.arange(rows) % 3])


def _nothing_repeats(rows: int, wide: int, seed: int) -> np.ndarray:
    """Intention: bytes no form can make smaller, every row different."""
    return np.random.default_rng(seed).integers(0, 256, size=(rows, wide), dtype=np.uint8)


@pytest.mark.parametrize("kind", ["<f4", "<f2", "<i2", "<i8", "|u1"])
def test_rows_keep_each_distinct_row_once_and_read_back_bit_for_bit(kind):
    """Intention: twelve rows of three kinds are kept as three rows and twelve places, and come back the same."""
    form = Forms().of(Rows.number)
    values = _repeating(kind)
    kept = bytearray(form.pack(values, []))
    assert len(kept) < values.nbytes
    distinct, where = form.parts(kept, values.dtype.str, values.shape)
    assert distinct.shape == (3, 16) and where.tolist() == [n % 3 for n in range(12)]
    assert _same_bits(form.unpack(kept, values.dtype.str, values.shape, []), values)


def test_rows_tell_rows_apart_by_their_bytes_and_take_three_dimensions():
    """Intention: -0.0 is not 0.0, the same NaN is one row, and a row is everything under one place of the first
    dimension; a tensor with no rows is refused."""
    form = Rows()
    values = np.zeros((4, 3), dtype=np.float32)
    values[1, 0] = -0.0
    values[2, 1] = float("nan")
    values[3, 1] = float("nan")
    met, where = distinct_rows(values.view(np.uint8).reshape(4, -1))
    assert met.tolist() == [0, 1, 2] and where.tolist() == [0, 1, 2, 2]
    kept = bytearray(form.pack(values, []))
    assert _same_bits(form.unpack(kept, values.dtype.str, values.shape, []), values)
    filters = np.ascontiguousarray(np.arange(2 * 3 * 4, dtype=np.float32).reshape(2, 3, 4)[[0, 1, 0, 0, 1]])
    kept = bytearray(form.pack(filters, []))
    distinct, where = form.parts(kept, filters.dtype.str, filters.shape)
    assert distinct.shape == (2, 3, 4) and where.tolist() == [0, 1, 0, 0, 1]
    assert _same_bits(form.unpack(kept, filters.dtype.str, filters.shape, []), filters)
    with pytest.raises(ValueError):
        form.pack(np.arange(8, dtype=np.float32), [])


def test_a_book_opened_earlier_still_reads_right_after_an_upgrade_and_a_write_over_the_left_place(tmp_path):
    """Intention: the fault closed here. A reader that opened the book before an upgrade holds the tensor's old
    place. The upgrade leaves that place, and the next tensor of that size is written over it. The reader must be
    handed the tensor, never the bytes of whatever lies there now."""
    writer = TensorBook(tmp_path / "book")
    values = _repeating("<f4", rows=64, wide=16)
    place = writer.place(values)
    reader = TensorBook(tmp_path / "book")
    try:
        assert _same_bits(reader.at(place), values)
        assert reader.parts_at(place) is None, "kept whole so far: no parts"
        row = writer.upgrade(place[0], Rows.number, ())
        assert row is not None and int(row[3]) < int(place[3]) and int(row[6]) == Rows.number
        other = (values + 1.0).astype(np.float32)
        used = writer.used_again
        over = writer.place(other)
        assert writer.used_again == used + 1 and (over[1], over[2]) == (place[1], place[2]), \
            "the left place was given to the next tensor of its size"
        assert _same_bits(reader.at(place), values), "the earlier reader is handed the tensor, not what was written over it"
        assert _same_bits(writer.at(place), values) and _same_bits(reader.at(over), other)
        distinct, where = reader.parts_at(place)
        assert distinct.shape == (3, 16) and _same_bits(np.ascontiguousarray(distinct[where]), values)
        assert reader.turn_seen == writer._turn() == 1
    finally:
        reader.close()
        writer.close()


def test_a_left_place_is_given_away_only_after_the_index_and_the_count_say_so(tmp_path):
    """Intention: while the upgrade is not yet in the index, its old place is nobody's to write over and the count
    has not moved; once it is in, the count has moved by one and the place is room."""
    book = TensorBook(tmp_path / "book")
    try:
        values = _repeating("<i8", rows=32, wide=8)
        place = book.place(values)
        with book.writing():
            assert book.upgrade(place[0], Rows.number, ()) is not None
            assert book.index.execute("SELECT COUNT(*) FROM room").fetchone()[0] == 0 and book._turn() == 0
            assert book.left == [(place[1], int(place[2]), int(place[3]))]
        assert book._turn() == 1 and book.left == []
        assert book.index.execute("SELECT page, place, bytes FROM room").fetchall() == [(place[1], place[2], place[3])]
        assert _same_bits(book.at(place), values)
    finally:
        book.close()


def test_epochs_go_on_down_the_book_and_try_nothing_twice(tmp_path):
    """Intention: before, every epoch took the same largest tensors; ones that could not be made smaller were tried
    again each turn and nothing below them was ever reached. Now each epoch goes on down the book, reaches the one
    tensor with repeated rows at the bottom and keeps it as rows; what gained nothing is not tried again, so an
    epoch then has nothing to do - until a new tensor comes (BUILD_LOG 1602c)."""
    book = TensorBook(tmp_path / "book")
    try:
        for seed, rows in enumerate((64, 48, 40, 32, 24, 16)):
            book.place(_nothing_repeats(rows, 64, seed))
        small = np.ascontiguousarray(np.tile(np.arange(16, dtype=np.uint8), (8, 1)))
        low = book.place(small)
        epochs = ModelSeparationEpochs(book, max_tensors=2, time_budget_s=30.0)
        seen = [epochs.run_epoch() for _ in range(5)]
        assert [e["inspected"] for e in seen] == [2, 2, 2, 1, 0]
        assert [e["upgraded"] for e in seen] == [0, 0, 0, 1, 0]
        assert [e["left_to_try"] for e in seen] == [5, 3, 1, 0, 0]
        assert seen[3]["by_form"][Rows.number] == 1 and seen[3]["gain_bytes"] > 0
        assert int(book.where(low[0])[6]) == Rows.number and _same_bits(book.at(low), small)
        book.place(_nothing_repeats(20, 64, 99))
        again = epochs.run_epoch()
        assert again["inspected"] == 1 and again["upgraded"] == 0 and again["left_to_try"] == 0
    finally:
        book.close()
