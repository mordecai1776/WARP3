# WARP3/projects/behemoth_eye/eye/held_small/tests/test_an_epoch_takes_only_what_the_machine_has_room_for.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/tests/test_an_epoch_takes_only_what_the_machine_has_room_for.py
#  Used by   : pytest.
#  Uses      : eye/held_small/{book,epochs,forms}.py; numpy.
#  Description:
#    Proves:
#      - `trying_room` says what trying every form on a tensor may take: five
#        times its bytes, or three times and eight bytes an element of one
#        byte lane, whichever is more;
#      - an epoch takes on only the tensors the machine has room to try now:
#        one too large for the room is passed over, NOT noted as tried, the
#        smaller ones behind it are still reached, and it is taken once
#        there is room;
#      - with no room at all an epoch does nothing and says so;
#      - a cohort is as many members as fit the room together - each held
#        once, their base once, and a piece of working (BUILD_LOG 1608c);
#      - left to itself the epoch measures the room (a whole number of bytes).
#  User intention (Andrew, 2026-11-08 15:39): the program must not take the
#    machine's memory. 2026-11-09 17:45: "get it to be adaptive to what it
#    has access to." Measured 2026-11-13: one 622 MB tensor's try had taken
#    3.06 GB of a 15.7 GB machine when it was stopped. BUILD_LOG 1604c.
# ============================================================================
"""Intention: separation epochs try only what the machine has room for now."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
sys.path.insert(0, str(Path(__file__).resolve().parents[5]))

from behemoth_eye.eye.held_small.book import TensorBook  # noqa: E402
from behemoth_eye.eye.held_small.epochs import ModelSeparationEpochs, room_now  # noqa: E402
from behemoth_eye.eye.held_small.forms import Rows, trying_room  # noqa: E402


def _rows_repeat(rows: int, wide: int) -> np.ndarray:
    """Intention: a table whose rows are all one row - the rows form makes it much smaller."""
    return np.ascontiguousarray(np.tile((np.arange(wide) % 251).astype(np.uint8), (rows, 1)))


def test_what_a_try_may_take():
    """Intention: bytes-wide values are the hungriest (eleven times); wide ones never less than five times."""
    assert trying_room(1000, 1) == 11000 and trying_room(1000, 2) == 7000
    assert trying_room(1000, 4) == 5000 and trying_room(1000, 8) == 5000 and trying_room(0, 2) == 0


def test_a_tensor_too_large_for_the_room_waits_and_the_rest_are_reached(tmp_path):
    """Intention: 40,000 bytes of byte-wide values need 440,000 to try; with room for 200,000 the large one is passed
    over (and not noted as tried), the small ones are done, and with more room the large one is taken."""
    book = TensorBook(tmp_path / "book")
    try:
        large, small, smaller = _rows_repeat(400, 100), _rows_repeat(100, 100), _rows_repeat(50, 64)
        at_large, at_small, at_smaller = book.place(large), book.place(small), book.place(smaller)
        room = {"now": 200_000}
        epochs = ModelSeparationEpochs(book, max_tensors=8, time_budget_s=30.0, room=lambda: room["now"])
        said = epochs.run_epoch()
        assert said["upgraded"] == 2 and said["room"] == 200_000
        assert said["left_to_try"] == 1 and said["too_large_for_the_room"] == 1
        assert int(book.where(at_large[0])[6]) == 0, "the large one stays as it is"
        assert int(book.where(at_small[0])[6]) == Rows.number and int(book.where(at_smaller[0])[6]) == Rows.number
        assert book.index.execute("SELECT COUNT(*) FROM tried").fetchone()[0] == 0, "and it was not noted as tried"
        again = epochs.run_epoch()
        assert again["inspected"] == 0 and again["left_to_try"] == 1
        room["now"] = 440_000
        then = epochs.run_epoch()
        assert then["upgraded"] == 1 and then["left_to_try"] == 0 and then["too_large_for_the_room"] == 0
        for values, place in ((large, at_large), (small, at_small), (smaller, at_smaller)):
            assert book.at(place).tobytes() == values.tobytes()
    finally:
        book.close()


def test_with_no_room_an_epoch_does_nothing_and_says_so(tmp_path):
    """Intention: a measure that is missing, or a machine with nothing free, takes nothing on."""
    book = TensorBook(tmp_path / "book")
    try:
        book.place(_rows_repeat(50, 64))
        said = ModelSeparationEpochs(book, max_tensors=8, time_budget_s=30.0, room=lambda: 0).run_epoch()
        assert said["inspected"] == 0 and said["upgraded"] == 0 and said["room"] == 0
        assert said["left_to_try"] == 1 and said["too_large_for_the_room"] == 1
    finally:
        book.close()


def test_a_cohort_is_as_many_as_fit_the_room_together(tmp_path):
    """Intention (BUILD_LOG 1608c): each member is held once and the base once; the working is a piece at a time - a
    piece of every member and thirteen more. For members smaller than a piece the piece is the member: seven of
    1,000 bytes fit in 29,000, one in 17,000, none in 15,000. For large members the working hardly counts: three of
    100 million bytes fit in 430 million."""
    book = TensorBook(tmp_path / "book")
    try:
        group = [(b"t%d" % n, "page", 0, 1000, "|u1", "10,100", 0, b"") for n in range(8)]
        fits = lambda room: len(ModelSeparationEpochs(book, room=lambda: room)._cohort_that_fits(group))
        assert fits(29_000) == 7 and fits(17_000) == 1 and fits(15_000) == 0 and fits(10**9) == 8
        large = [(b"L%d" % n, "page", 0, 100_000_000, "<f2", "50000000", 0, b"") for n in range(8)]
        assert len(ModelSeparationEpochs(book, room=lambda: 430_000_000)._cohort_that_fits(large)) == 3
    finally:
        book.close()


def test_left_to_itself_the_epoch_measures_the_room(tmp_path):
    """Intention: the room is read from the machine - a whole number of bytes, never a guess."""
    book = TensorBook(tmp_path / "book")
    try:
        epochs = ModelSeparationEpochs(book)
        assert epochs.room is room_now and isinstance(room_now(), int) and room_now() >= 0
    finally:
        book.close()
