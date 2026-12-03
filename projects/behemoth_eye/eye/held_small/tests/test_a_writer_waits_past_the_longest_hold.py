# WARP3/projects/behemoth_eye/eye/held_small/tests/test_a_writer_waits_past_the_longest_hold.py
# Used by: pytest; CHECK_FIXES.bat.
# Uses: held_small.book (TensorBook, BUSY_WAIT); numpy; sqlite3, subprocess, sys, time.
# Intention (BUILD_LOG 2239): a book's writer waits for another process's write lock longer than the warp's own
#   longest measured hold (13.7 s, writer.log.jsonl, 2026-11-24) - it waited sqlite's 5 s and failed
#   "database is locked" (train_eye 20920). The wait still ends: a lock never let go is still said, with its holder.
import subprocess
import sys
import time

import numpy as np

from projects.behemoth_eye.eye.held_small import book as book_module
from projects.behemoth_eye.eye.held_small.book import TensorBook

HOLDER = """
import sqlite3, sys, time
index = sqlite3.connect(sys.argv[1], isolation_level=None)
index.execute("BEGIN IMMEDIATE")
print("holding", flush=True)
time.sleep(float(sys.argv[2]))
index.execute("COMMIT")
"""


def test_the_wait_is_past_the_longest_measured_hold():
    """Intention: the wait is longer than the longest hold the warp's own writers were measured at."""
    assert book_module.BUSY_WAIT > 13.7


def test_a_writer_gets_the_lock_after_another_process_held_it_seven_seconds(tmp_path):
    """Intention: another process holds the index's write lock for 7 s (past sqlite's own 5 s); this writer waits
    for it and then writes, instead of failing "database is locked"."""
    book = TensorBook(tmp_path / "book", keep_back=False)
    holder = subprocess.Popen([sys.executable, "-c", HOLDER, str(tmp_path / "book" / "index.sqlite3"), "7"],
                              stdout=subprocess.PIPE, text=True)
    try:
        assert holder.stdout.readline().strip() == "holding"
        began = time.monotonic()
        place = book.place(np.full((3, 3), 1.25, dtype=np.float32))
        assert time.monotonic() - began >= 5.0
        assert np.array_equal(book.at(place), np.full((3, 3), 1.25, dtype=np.float32))
    finally:
        holder.wait(timeout=30)
        book.close()
