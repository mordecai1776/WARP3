# WARP3/projects/behemoth_eye/eye/tests/test_books_bytes_unknown_kept_apart.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_books_bytes_unknown_kept_apart.py
#  Used by   : CHECK_FIXES.bat (BUILD_LOG 2544).
#  Uses      : eye/books_inside.py (BooksInside); stdlib sys, pathlib.
#  Description:
#    A book write that reported no byte number is counted as "bytes_unknown",
#    apart from a write that measured zero bytes. On the old code a missing
#    number was silently added as 0, so these tests fail there and pass now.
#  User intention (Andrew, 2026-10-16: "get everything to a working state";
#    measure first). Codex 745 via Muse 2957: tell missing measurements apart
#    from measured zero before the first books_inside row is read.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.books_inside import BooksInside  # noqa: E402


def _clock():
    """Intention: a clock that never moves, so only the counts are tested."""
    return 0.0


def test_missing_bytes_are_unknown_not_zero():
    """Intention: None, a dict with no bytes and a non-number bytes are unknown; a measured 0 is known."""
    books = BooksInside(_clock)
    books.wrote({"bytes": 0, "write": 0.1})
    books.wrote(None)
    books.wrote({"write": 0.2})
    books.wrote({"bytes": None})
    books.wrote({"bytes": 40})
    books.mark("best")
    assert books.kept()["best"] == {"seconds": 0.0, "book_writes": 5, "bytes": 40, "bytes_unknown": 3}


def test_a_fully_measured_job_has_no_unknown():
    """Intention: when every write gave its bytes, bytes_unknown is 0 and bytes is the full total."""
    books = BooksInside(_clock)
    books.wrote({"bytes": 7})
    books.wrote({"bytes": 0})
    books.mark("maps")
    books.mark("maps")
    assert books.kept()["maps"] == {"seconds": 0.0, "book_writes": 2, "bytes": 7, "bytes_unknown": 0}
