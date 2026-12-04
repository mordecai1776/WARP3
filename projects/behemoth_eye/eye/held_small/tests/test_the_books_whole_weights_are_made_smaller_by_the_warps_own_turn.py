# WARP3/projects/behemoth_eye/eye/held_small/tests/test_the_books_whole_weights_are_made_smaller_by_the_warps_own_turn.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/tests/test_the_books_whole_weights_are_made_smaller_by_the_warps_own_turn.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/held_small/{book,upkeep}.py; numpy.
#  Description:
#    One turn of the book's own upkeep puts its whole weights in the lane form: the tensors that can be kept
#    smaller are, every tensor reads back the same bit for bit, the bytes kept go down and the turn says how
#    many and by how much; a second turn finds nothing left to make smaller; a tensor of single bytes is left as
#    it is; and with no time left in the turn nothing is touched.
#  User intention (Andrew, 2026-12-03 16:45): "IT NEEDS TO RUN IN A DEHYDRATED FOR".
# ============================================================================
from __future__ import annotations

from types import SimpleNamespace

import numpy as np

from projects.behemoth_eye.eye import turn_clock
from projects.behemoth_eye.eye.held_small.book import TensorBook
from projects.behemoth_eye.eye.held_small.upkeep import one_turn


def _weights(seed: int) -> np.ndarray:
    """Intention: a weight the way a trained one looks - small values round a middle, so its high bytes repeat."""
    return (np.random.default_rng(seed).normal(0.0, 0.01, 4096)).astype(np.float32)


def _filled(tmp_path):
    """Intention: a book holding trained-looking weights and one tensor of single bytes."""
    book = TensorBook(tmp_path / "book", keep_back=False)
    held = {}
    for seed in range(6):
        values = _weights(seed)
        tag = bytes(book.place(values)[0])
        book.hold([tag])
        held[tag] = values
    single = np.random.default_rng(99).integers(0, 256, 3000, dtype=np.uint8)
    single_tag = bytes(book.place(single)[0])
    book.hold([single_tag])
    return book, held, single_tag, single


def _forms(book) -> dict:
    with book.one_at_a_time:
        return {bytes(tag): int(form) for tag, form in book.index.execute("SELECT tag, form FROM tensor")}


def _kept(book) -> int:
    with book.one_at_a_time:
        return int(book.index.execute("SELECT COALESCE(SUM(bytes), 0) FROM tensor").fetchone()[0])


def test_one_turn_puts_the_whole_weights_in_their_lane_form_and_all_read_back(tmp_path):
    book, held, single_tag, single = _filled(tmp_path)
    try:
        before = _kept(book)
        said = one_turn(book)
        forms = _forms(book)
        assert said["made_smaller"] > 0 and said["made_smaller_gain_bytes"] > 0
        # Intention: the turn's other works (the epochs) may put a tensor in a form of their own in the same turn.
        assert sum(1 for tag in held if forms[tag] != 0) >= said["made_smaller"]
        assert _kept(book) < before and forms[single_tag] == 0
        for tag, values in held.items():
            assert np.asarray(book.get(tag)).tobytes() == values.tobytes()
        assert np.array_equal(book.get(single_tag), single)
        again = one_turn(book)
        assert again["made_smaller"] == 0 and again["made_smaller_gain_bytes"] == 0
    finally:
        book.close()


def test_with_no_time_left_in_the_turn_nothing_is_touched(tmp_path, monkeypatch):
    book, held, _single_tag, _single = _filled(tmp_path)
    now = [100.0]
    monkeypatch.setattr(turn_clock, "time", SimpleNamespace(monotonic=lambda: now[0]))
    try:
        with turn_clock.turn(1.0):
            now[0] = 102.0
            said = one_turn(book)
        assert said["made_smaller"] == 0 and all(form == 0 for form in _forms(book).values())
    finally:
        book.close()
