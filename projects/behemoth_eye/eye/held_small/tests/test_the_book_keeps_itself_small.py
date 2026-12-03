# WARP3/projects/behemoth_eye/eye/held_small/tests/test_the_book_keeps_itself_small.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/tests/test_the_book_keeps_itself_small.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/held_small/book.py (TensorBook), eye/held_small/upkeep.py (one_turn, by_worth, Measures),
#              eye/turn_clock.py (turn), warp2/work/side/eye_book_small.py (KeepEyeBookSmallStep, EyeBookTurn); numpy.
#  Description:
#    A book that saves have left room in is kept small by one turn: room is given back and the tensors are made
#    smaller (trained-like weights in their least form), in turns; every tensor reads back the same, and the next turn
#    moves the old pages out of the book, kept whole beside it (never deleted), so the book's pages are smaller than before and the tensors take less than their plain
#    values. The bytes worth most are compacted first. With no
#    time left nothing is done. The measures are kept for the next turn. The warp's step says it is behind when the
#    book holds more room than tensors, and runs the turn in a child.
#  User intention (Andrew, 2026-11-23 18:25: "it should not be possible for the tag system to produce things bigger
#    than they were before"; 18:28: "then fix it"). BUILD_LOG 2218.
# ============================================================================
"""The tensor book keeps itself small as it is used."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
sys.path.insert(0, str(Path(__file__).resolve().parents[5]))

import numpy as np

from behemoth_eye.eye.held_small.book import TensorBook
from behemoth_eye.eye.held_small.upkeep import KEPT, RETIRED, by_worth, one_turn, pages_size
from behemoth_eye.eye.turn_clock import turn


def _saved_over(home: Path, rounds: int = 4):
    """Intention: a book used as the Eye uses it - weights saved, then saved again changed, the old let go - so room
    is left; trained-like weights (few distinct values) so a smaller form exists. The tensors still held, by tag."""
    rng = np.random.default_rng(5)
    book = TensorBook(home)
    levels = np.linspace(-1, 1, 7).astype(np.float32)
    held = {}
    for r in range(rounds):
        now = {}
        for k in range(24):
            values = levels[rng.integers(0, 7, (64 + 8 * (k % 5), 32))]
            place = book.place(values)
            book.hold([place[0]])
            now[place[0]] = values
        book.let_go(list(held))
        held = now
    return book, held


def test_one_turn_gives_the_room_back_makes_tensors_smaller_and_reads_back_the_same(tmp_path):
    home = tmp_path / "book"
    book, held = _saved_over(home)
    assert book.room() > 0
    before = pages_size(book)
    with turn(60.0):
        said = one_turn(book)
    assert said["room_given_back"] > 0 and said["room_after"] < said["room_before"]
    assert said["upgraded"] > 0 and said["gain_bytes"] > 0 and said["bytes_compacted"] > 0 and said["epochs"] > 0
    for tag, values in held.items():
        assert np.array_equal(book.get(tag), values)
    with turn(60.0):
        again = one_turn(book)                       # the next turn sweeps the pages the compaction left
    # BUILD_LOG 2244: the old pages are let go, not kept beside the book - every byte they held is held elsewhere
    # (their tensors on the new pages, their room kept back, room_cover.py), so nothing is lost and nothing is twice
    assert again["pages_let_go"] > 0 and again["pages_retired"] == 0 and pages_size(book) < before
    assert not list((home.parent / RETIRED).glob("page-*.bin"))
    with book.one_at_a_time:
        kept_bytes = int(book.index.execute("SELECT SUM(bytes) FROM tensor").fetchone()[0])
    assert kept_bytes < sum(values.nbytes for values in held.values())     # held in less than their plain values
    for tag, values in held.items():
        assert np.array_equal(book.get(tag), values)
    kept = json.loads((home / KEPT).read_text(encoding="utf-8"))
    assert kept["copied"]["bytes"] > 0 and kept["epochs"]["took"] > 0
    book.close()


def test_the_bytes_that_give_back_most_go_first(tmp_path):
    book, _held = _saved_over(tmp_path / "book")
    rows = by_worth(book)
    worth = [room / max(1, copies) for _byte, room, copies in rows]
    assert rows and worth == sorted(worth, reverse=True)
    book.close()


def test_with_no_time_left_nothing_is_done(tmp_path):
    book, _held = _saved_over(tmp_path / "book")
    room = book.room()
    with turn(1e-9):
        said = one_turn(book)
    assert said["bytes_compacted"] == 0 and said["epochs"] == 0 and book.room() == room
    book.close()


def test_the_warp_step_is_behind_when_the_book_holds_more_room_than_tensors(tmp_path, monkeypatch):
    from warp2.work.side import eye_book_small
    from warp2.work.side.eye_book_small import EyeBookTurn, KeepEyeBookSmallStep
    book, _held = _saved_over(tmp_path / "book", rounds=6)
    monkeypatch.setattr(eye_book_small, "eye_book", lambda state: book)
    step = KeepEyeBookSmallStep(SimpleNamespace(state=tmp_path / "state", tell=lambda line: None))
    with book.one_at_a_time:
        kept = int(book.index.execute("SELECT SUM(bytes) FROM tensor").fetchone()[0])
    assert step.behind() == (book.room() > kept)
    assert isinstance(step.child(), EyeBookTurn)
    with turn(60.0):
        said = step.child()()
    assert said["room_given_back"] > 0 and set(said["books"]) == {"eye", "house", "media"}   # every book had its turn
    book.close()
