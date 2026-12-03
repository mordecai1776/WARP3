# WARP3/projects/behemoth_eye/eye/held_small/tests/test_upkeep_stops_at_an_expired_clock.py
# Used by: pytest; CHECK_FIXES.bat.
# Uses: held_small.book, held_small.upkeep, turn_clock; numpy.
# Intention: test the real turn-clock expiry independently of the host clock's resolution.
from types import SimpleNamespace

import numpy as np

from projects.behemoth_eye.eye import turn_clock
from projects.behemoth_eye.eye.held_small.book import TensorBook
from projects.behemoth_eye.eye.held_small.upkeep import one_turn, pages_size


def test_an_expired_turn_runs_no_upkeep_units(tmp_path, monkeypatch):
    """Intention: the actual turn clock expires before upkeep starts; neither compaction nor epochs run."""
    book = TensorBook(tmp_path / 'book')
    values = np.arange(24, dtype=np.float32).reshape(6, 4)
    tag = book.place(values)[0]
    book.hold([tag])
    now = [100.0]
    monkeypatch.setattr(turn_clock, 'time', SimpleNamespace(monotonic=lambda: now[0]))
    try:
        before = (book.room(), pages_size(book))
        with turn_clock.turn(1.0) as clock:
            now[0] = 102.0
            assert clock.over() and clock.left() == 0.0
            said = one_turn(book)
        assert said['bytes_compacted'] == 0 and said['epochs'] == 0
        assert (book.room(), pages_size(book)) == before
        assert np.array_equal(book.get(tag), values)
    finally:
        book.close()
