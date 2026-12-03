# WARP3/projects/behemoth_eye/eye/held_small/kept_back.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/kept_back.py
#  Used by   : eye/held_small/book.py (TensorBook._free - every tensor let go is kept back here first),
#              eye/held_small/upkeep.py (the kept-back book's epochs; the retired pages taken in),
#              eye/held_small/book.py and own_tries.py (tell_the_mine),
#              eye/held_small/room_cover.py (keep_span - room not yet kept back, before a compacted page goes),
#              eye/held_small/tests/test_nothing_let_go_is_lost.py.
#  Uses      : eye/held_small/book.py (TensorBook - its own book, which keeps nothing back itself),
#              eye/held_small/forms.py (Forms - a tensor kept in another form made whole again);
#              warp2/vault/mined/touch.py (touched - the warp's own mine told of a save), warp2/record/swallowed.py;
#              numpy; (stdlib) hashlib, sqlite3, threading, time, pathlib.
#  Description:
#    NOTHING A TENSOR BOOK LETS GO IS LOST. A book lets a tensor go when no kept thing points at it any more - an old
#    version of a pair's weights after the pair is saved again - and gives its place to the next tensor written. Before
#    that, the tensor is kept back here, dehydrated: its values go into this folder's own tensor book (each distinct
#    tensor once - a version seen before is not kept twice), and a line of the index says which tensor of which book
#    it was, when it was let go, and how to make it whole again. The kept-back book is then made smaller by the same
#    epochs as every book (upkeep.py), so what is kept back is kept compressed. A tensor kept in plain values comes in
#    as its values (so the epochs see its numbers); one already kept in a smaller form comes in as those bytes, with
#    the form and what it leans on said, and is made whole on reading.
#    A page a compaction retired holds the let-go tensors of before this was in place, whose shape and kind are no
#    longer known - it is taken in whole, as its bytes, named by the page (`keep_page`), and checked byte for byte.
#    A place of room that was never kept back (let go before this was in place, or the piece left of a place taken
#    again) is kept as its bytes before a compacted page is let go (`keep_span`, room_cover.py, BUILD_LOG 2244).
#    batch (BUILD_LOG 2413): every tensor one let-go frees is kept back in one turn of the book and index.
#    tell_the_mine: every save a book makes (a tensor let go and kept back, a tensor kept by the warp's own
#    compression) is told to the warp's own mine, which then runs a few rows into the vault (BUILD_LOG 2234).
#  User intention (Andrew, 2026-11-23 22:03: "all should be saved so none are lost"; 22:09: "fix it and have it
#    dehydrate it then compress it insted"; 2026-11-24 13:50: "there should be one in warp2" - the mine).
# ============================================================================
"""Every tensor a book lets go, kept back - dehydrated in its own book, then compressed."""
from __future__ import annotations

import hashlib
import sqlite3
import threading
import time
from contextlib import contextmanager
from pathlib import Path

import numpy as np

SCHEMA = ("CREATE TABLE IF NOT EXISTS kept (tag BLOB NOT NULL, kept_tag BLOB NOT NULL, dtype TEXT NOT NULL, "
          "shape TEXT NOT NULL, form INTEGER NOT NULL, needs BLOB NOT NULL, at REAL NOT NULL)")
PAGES = ("CREATE TABLE IF NOT EXISTS page (name TEXT NOT NULL, kept_tag BLOB NOT NULL, bytes INTEGER NOT NULL, "
         "sha256 TEXT NOT NULL, at REAL NOT NULL)")
# Intention (BUILD_LOG 2244): a place of room not kept back before (let go before kept-back books existed, or the piece
# of a place left when part of it was taken again) - its bytes, which page and where it was, kept before the page goes.
SPANS = ("CREATE TABLE IF NOT EXISTS span (kept_tag BLOB NOT NULL, page TEXT NOT NULL, place INTEGER NOT NULL, "
         "bytes INTEGER NOT NULL, sha256 TEXT NOT NULL, at REAL NOT NULL)")


def state_of(path):
    """Intention: the warp's state folder a book lives under (the first folder above it named "state" that holds a
    store), or None for a book outside any warp."""
    for above in Path(path).resolve().parents:
        if above.name == "state" and (above / "store").is_dir():
            return above
    return None


def tell_the_mine(book_home, took: float) -> None:
    """Intention (Andrew, 2026-11-24 13:50: "there should be one in warp2" - the mine; 2026-11-20 03:35: "each time
    something is saved or brought back it should be adding a bit more to the vault"; BUILD_LOG 2234): a tensor book's
    save told to the warp's own mine (warp2/vault/mined/touch.py) - a few rows of the run it is at, added to the vault
    the warp's own compression draws on. A book with no warp beside it, or a mine that cannot run now, is passed by,
    and said."""
    state = state_of(book_home)
    if state is None:
        return
    try:
        from warp2.vault.mined.touch import touched
        touched(state, float(took), True)
    except ImportError:  # fault: ok - the Eye stands alone without the warp; there is no mine to tell then
        return
    except Exception as trouble:  # fault: ok - a mine that cannot run now never stops a save; it is said, on file
        from warp2.record.swallowed import noted
        noted("eye/held_small/kept_back.py:tell_the_mine", trouble)


def folder_of(book_home) -> Path:
    """Intention: where a book's let-go tensors are kept back - beside the book, under its own name."""
    home = Path(book_home)
    return home.parent / f"{home.name}_kept_back"


class KeptBack:
    """Intention: one book's let-go tensors, kept back in their own book with an index of what each was."""

    def __init__(self, home) -> None:
        """Intention: the folder; its book and index made the first time."""
        from .book import TensorBook
        self.home = Path(home)
        self.home.mkdir(parents=True, exist_ok=True)
        self.book = TensorBook(self.home / "book", keep_back=False)
        self.index = sqlite3.connect(self.home / "kept.sqlite3", isolation_level=None, check_same_thread=False,
                                     timeout=60.0)
        self.index.execute(SCHEMA)
        self.index.execute(PAGES)
        self.index.execute(SPANS)
        self.index.execute("CREATE INDEX IF NOT EXISTS kept_by_tag ON kept (tag)")
        self.lock = threading.RLock()
        self.batching = False

    @contextmanager
    def batch(self):
        """Intention (BUILD_LOG 2413): many let-go tensors kept back in one turn - one write turn of this folder's book
        and one of its index, however many tensors - instead of a turn of each for every tensor (2.8 s a pair on the
        live Eye). The book's turn ends first, then the index's, the same order a single `keep` writes them in; if
        anything fails inside, both are rolled back and the error goes on, so the book that let the tensors go rolls
        back too and nothing is lost. A batch inside a batch is the same batch."""
        with self.lock:
            if self.batching:
                yield self
                return
            self.index.execute("BEGIN IMMEDIATE")
            self.batching = True
            try:
                with self.book.writing():
                    yield self
                self.index.execute("COMMIT")
            except BaseException:
                try:
                    self.index.execute("ROLLBACK")
                except sqlite3.Error as exc:
                    from warp2.record.swallowed import noted
                    noted("eye/held_small/kept_back.py:batch", exc)
                raise
            finally:
                self.batching = False

    def keep(self, row: tuple, kept: bytes) -> None:
        """Intention: one let-go tensor kept back - `row` is its place in the book it left (tag, page, place, bytes,
        dtype, shape, form, needs), `kept` the bytes it was kept as there."""
        tag, _page, _place, _size, dtype, shape, form, needs = row
        if int(form) == 0:
            dims = tuple(int(n) for n in str(shape).split(",")) if shape else ()
            values = np.frombuffer(bytes(kept), dtype=np.dtype(str(dtype))).reshape(dims)
        else:
            values = np.frombuffer(bytes(kept), dtype=np.uint8)
        with self.lock:
            place = self.book.place(values)
            self.book.hold([place[0]])
            self.index.execute("INSERT INTO kept VALUES (?, ?, ?, ?, ?, ?, ?)",
                               (bytes(tag), bytes(place[0]), str(dtype), str(shape), int(form), bytes(needs or b""),
                                time.time()))

    def versions(self, tag: bytes) -> int:
        """Intention: how many times this tensor was let go and kept back."""
        with self.lock:
            return int(self.index.execute("SELECT COUNT(*) FROM kept WHERE tag = ?", (bytes(tag),)).fetchone()[0])

    def read(self, tag: bytes, book=None) -> np.ndarray:
        """Intention: a let-go tensor made whole again, the same values it had - from its plain values, or from the
        form it was kept in with what that form leans on (found in `book`, the book it left, or kept back here)."""
        from .forms import Forms
        with self.lock:
            row = self.index.execute("SELECT kept_tag, dtype, shape, form, needs FROM kept WHERE tag = ? "
                                     "ORDER BY at DESC LIMIT 1", (bytes(tag),)).fetchone()
        if row is None:
            raise KeyError(f"no tensor {bytes(tag).hex()} was kept back")
        kept_tag, dtype, shape, form, needs = row
        values = self.book.get(bytes(kept_tag))
        if int(form) == 0:
            return values
        dims = tuple(int(n) for n in shape.split(",")) if shape else ()
        leaned = []
        for at in range(0, len(needs), 16):
            need = bytes(needs[at:at + 16])
            leaned.append(book.get(need) if book is not None and book.has(need) else self.read(need, book))
        return Forms().of(int(form)).unpack(bytearray(values.tobytes()), dtype, dims, leaned)

    def keep_page(self, path) -> bool:
        """Intention: a page a compaction retired, taken in whole as its bytes and checked byte for byte; whether it
        is now held here (then its file is no longer needed)."""
        path = Path(path)
        data = path.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        with self.lock:
            place = self.book.place(np.frombuffer(data, dtype=np.uint8))
            self.book.hold([place[0]])
            back = self.book.get(bytes(place[0])).tobytes()
            if hashlib.sha256(back).hexdigest() != digest:
                return False
            self.index.execute("INSERT INTO page VALUES (?, ?, ?, ?, ?)",
                               (path.name, bytes(place[0]), len(data), digest, time.time()))
        return True

    def keep_span(self, page: str, place: int, data: bytes) -> bytes:
        """Intention (BUILD_LOG 2244): a place of room not kept back before, kept as its bytes and checked byte for
        byte, with the page and place it was at; gives the tag it is kept under. Raises if it does not read back."""
        digest = hashlib.sha256(bytes(data)).hexdigest()
        with self.lock:
            kept = self.book.place(np.frombuffer(bytes(data), dtype=np.uint8))
            self.book.hold([kept[0]])
            if hashlib.sha256(self.book.get(bytes(kept[0])).tobytes()).hexdigest() != digest:
                raise OSError(f"a place of {page} kept back did not read back the same")
            self.index.execute("INSERT INTO span VALUES (?, ?, ?, ?, ?, ?)",
                               (bytes(kept[0]), str(page), int(place), len(data), digest, time.time()))
        return bytes(kept[0])

    def span(self, page: str, place: int) -> bytes:
        """Intention: a place of room kept back, its bytes as they were."""
        with self.lock:
            row = self.index.execute("SELECT kept_tag FROM span WHERE page = ? AND place = ? ORDER BY at DESC LIMIT 1",
                                     (str(page), int(place))).fetchone()
        if row is None:
            raise KeyError(f"no place {place} of {page} was kept back")
        return self.book.get(bytes(row[0])).tobytes()

    def page(self, name: str) -> bytes:
        """Intention: a retired page's bytes back, as they were."""
        with self.lock:
            row = self.index.execute("SELECT kept_tag FROM page WHERE name = ? ORDER BY at DESC LIMIT 1",
                                     (str(name),)).fetchone()
        if row is None:
            raise KeyError(f"no page {name} was kept back")
        return self.book.get(bytes(row[0])).tobytes()

    def close(self) -> None:
        """Intention: the book and the index let go."""
        self.book.close()
        self.index.close()
