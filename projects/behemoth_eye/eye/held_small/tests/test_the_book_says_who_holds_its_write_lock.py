# WARP3/projects/behemoth_eye/eye/held_small/tests/test_the_book_says_who_holds_its_write_lock.py
# Used by: pytest; CHECK_FIXES.bat.
# Uses: held_small.book (TensorBook), held_small.writer_note; numpy; sqlite3, json, os, time.
# Intention (BUILD_LOG 2237; Codex 599, Muse 2350/2353): a tensor book says who holds its write lock and for how long,
#   and a writer that finds it taken names the holder - measured first, the wait itself unchanged.
import json
import os
import sqlite3
import time

import numpy as np
import pytest

from projects.behemoth_eye.eye.held_small import writer_note
from projects.behemoth_eye.eye.held_small.book import TensorBook


def test_a_held_lock_is_noted_and_a_long_hold_is_logged(tmp_path, monkeypatch):
    """Intention: while writing, the note names this process; afterwards the hold's seconds are in the log."""
    monkeypatch.setattr(writer_note, "LOGGED_FROM_SECONDS", 0.0)
    book = TensorBook(tmp_path / "book", keep_back=False)
    try:
        with book.writing():
            note = json.loads((tmp_path / "book" / "writer.now.json").read_text(encoding="utf-8"))
            assert note["pid"] == os.getpid()
            book.place(np.full((4, 4), 1.5, dtype=np.float32))
            time.sleep(0.05)
        lines = [json.loads(l) for l in (tmp_path / "book" / "writer.log.jsonl").read_text().splitlines()]
        assert lines[-1]["pid"] == os.getpid() and lines[-1]["outcome"] == "committed"
        assert lines[-1]["held_seconds"] >= 0.05
        assert json.loads((tmp_path / "book" / "writer.now.json").read_text()) == {}
    finally:
        book.close()


def test_a_writer_that_finds_the_lock_taken_names_the_holder(tmp_path):
    """Intention: a second book on the same folder, finding the lock held, says by whom - it does not just say locked."""
    first = TensorBook(tmp_path / "book", keep_back=False)
    second = TensorBook(tmp_path / "book", keep_back=False)
    second.index.execute("PRAGMA busy_timeout = 100")   # the test's own short wait; the book's wait is untouched
    try:
        with first.writing():
            with pytest.raises(sqlite3.OperationalError) as caught:
                with second.writing():
                    pass
        said = str(caught.value)
        assert "locked" in said and f"pid {os.getpid()}" in said and "so far" in said
    finally:
        second.close()
        first.close()


def test_the_note_is_not_counted_as_the_book(tmp_path):
    """Intention: the lock's note and log are not the book's size."""
    book = TensorBook(tmp_path / "book", keep_back=False)
    try:
        with book.writing():
            book.place(np.full((4, 4), 2.5, dtype=np.float32))
        before = book.size()
        (tmp_path / "book" / "writer.log.jsonl").write_text("x" * 1000)
        assert book.size() == before
    finally:
        book.close()
