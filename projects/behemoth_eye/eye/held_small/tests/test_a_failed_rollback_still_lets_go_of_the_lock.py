# WARP3/projects/behemoth_eye/eye/held_small/tests/test_a_failed_rollback_still_lets_go_of_the_lock.py
# Used by: pytest; CHECK_FIXES.bat.
# Uses: held_small.book (TensorBook); numpy; sqlite3.
# Intention (BUILD_LOG 2241): when a book's COMMIT fails and its ROLLBACK fails too, the write lock is still let go -
#   the index is closed (which ends the transaction) and opened again - so the cleared holder note and in_writing
#   agree with the lock, another writer can take it, and this book writes again. Both errors are kept (Codex 603).
import sqlite3

import numpy as np
import pytest

from projects.behemoth_eye.eye.held_small.book import TensorBook


class FailingIndex:
    """Intention: the real index, except that the statements named fail as sqlite would (synthetic, test only)."""

    def __init__(self, real, failing):
        self.real, self.failing = real, set(failing)

    def execute(self, sql, *args):
        if sql.strip().upper() in self.failing:
            raise sqlite3.OperationalError(f"synthetic {sql} failure")
        return self.real.execute(sql, *args)

    def __getattr__(self, name):
        return getattr(self.real, name)


def _another_writer_can_take_the_lock(path) -> bool:
    """Intention: whether a second connection gets the write lock within one second."""
    other = sqlite3.connect(path, isolation_level=None, timeout=1.0)
    try:
        other.execute("BEGIN IMMEDIATE")
        other.execute("ROLLBACK")
        return True
    except sqlite3.OperationalError:
        return False
    finally:
        other.close()


@pytest.fixture
def failing_book(tmp_path):
    book = TensorBook(tmp_path / "book", keep_back=False)
    real = book.index
    book.index = FailingIndex(real, {"COMMIT", "ROLLBACK"})
    yield book, tmp_path / "book" / "index.sqlite3"
    if isinstance(book.index, FailingIndex):   # old code: end the stuck transaction so the folder can be removed
        real.rollback()   # a no-op when no transaction is open
        book.index = real
    book.close()


def test_both_errors_are_kept(failing_book):
    """Intention: the ROLLBACK error is raised, with the COMMIT error as its context."""
    book, _ = failing_book
    with pytest.raises(sqlite3.OperationalError, match="ROLLBACK") as raised:
        book.place(np.full((2, 2), 3.5, dtype=np.float32))
    assert "COMMIT" in str(raised.value.__context__)


def test_another_writer_can_take_the_lock(failing_book):
    """Intention: after both fail, the lock is not still held by this process."""
    book, path = failing_book
    with pytest.raises(sqlite3.OperationalError):
        book.place(np.full((2, 2), 3.5, dtype=np.float32))
    assert not book.index.in_transaction
    assert _another_writer_can_take_the_lock(path)


def test_the_book_writes_again(failing_book):
    """Intention: the same book writes and reads back afterwards (old code: 'cannot start a transaction within a
    transaction'); the failed tensor was not kept."""
    book, _ = failing_book
    with pytest.raises(sqlite3.OperationalError):
        book.place(np.full((2, 2), 3.5, dtype=np.float32))
    values = np.full((2, 2), 4.5, dtype=np.float32)
    assert np.array_equal(book.at(book.place(values)), values)
