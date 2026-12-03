# WARP3/projects/behemoth_eye/eye/held_small/tests/test_a_writer_note_clears_only_itself.py
# Used by: pytest; CHECK_FIXES.bat.
# Uses: held_small.book (TensorBook), held_small.writer_note (WriterNote, running); numpy; json, os, subprocess, sys.
# Intention (BUILD_LOG 2238; Codex 600 via Muse 2355): a book's lock note is cleared while the lock is still held, and
#   only the note of that very hold - never a successor's; a note naming a pid that is gone is said stale, not named.
import json
import os
import sqlite3
import subprocess
import sys

import numpy as np

from projects.behemoth_eye.eye.held_small import writer_note
from projects.behemoth_eye.eye.held_small.book import TensorBook
from projects.behemoth_eye.eye.held_small.writer_note import WriterNote


def test_a_successors_note_is_not_cleared(tmp_path):
    """Intention: when another writer's note is already there by the time this one lets go, it stays."""
    (tmp_path).mkdir(exist_ok=True)
    mine = WriterNote(tmp_path)
    mine.took()
    successor = {"pid": os.getpid() + 1, "since": 123.0, "started_as": "successor"}
    mine.now_path.write_text(json.dumps(successor), encoding="utf-8")
    mine.let_go("committed")
    assert json.loads(mine.now_path.read_text(encoding="utf-8")) == successor


def test_the_book_clears_its_note_before_it_lets_the_lock_go(tmp_path, monkeypatch):
    """Intention: by the time COMMIT runs, the note is already empty - the lock is still ours when it is cleared."""
    book = TensorBook(tmp_path / "book", keep_back=False)
    seen = {}
    real_execute = book.index.execute

    class Watching:
        def __getattr__(self, name):
            return getattr(book.index_real, name)

        def execute(self, sql, *args):
            if sql == "COMMIT":
                seen["note_at_commit"] = json.loads((tmp_path / "book" / "writer.now.json").read_text())
            return real_execute(sql, *args)

    book.index_real = book.index
    book.index = Watching()
    try:
        with book.writing():
            book.place(np.full((4, 4), 3.5, dtype=np.float32))
        assert seen["note_at_commit"] == {}
    finally:
        book.index = book.index_real
        book.close()


def test_a_note_naming_a_gone_pid_is_said_stale(tmp_path):
    """Intention: a crashed writer's leftover note is not named as the holder."""
    gone = subprocess.Popen([sys.executable, "-c", "pass"])
    gone.wait()
    (tmp_path / "writer.now.json").write_text(json.dumps({"pid": gone.pid, "since": 1.0, "started_as": "x"}))
    said = WriterNote(tmp_path).named(sqlite3.OperationalError("database is locked"))
    assert "stale" in said and "held by pid" not in said
    assert writer_note.running(os.getpid()) is True
