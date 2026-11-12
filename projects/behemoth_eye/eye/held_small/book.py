# WARP2/projects/behemoth_eye/eye/held_small/book.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/held_small/book.py
#  Used by   : eye/held_small/pair_form.py, eye/held_small/whole.py,
#              eye/held_small/tests/.
#  Uses      : eye/held_small/forms.py (Forms); numpy; (stdlib) hashlib,
#              sqlite3, threading, contextlib, os, pathlib.
#  Description:
#    THE TENSOR BOOK: EACH DISTINCT TENSOR KEPT ONCE. A tensor's tag is the
#    hash of its kind, shape and values, so the same tensor from any pair is
#    the same tag and is written only the first time. The values are added to
#    one of the book's pages (the page is named by the tag's first byte, so
#    no page size is set anywhere); the index says, for each tag, its page,
#    place, kind, shape, the form it is kept in and the tags that form leans
#    on. Reading a tag gives the same tensor back, bit for bit.
#    BUILD_LOG 1547: MADE FOR SEVERAL PROCESSES AT ONCE, AND READ WITHOUT THE
#    INDEX. place() gives back the tensor's whole place (tag, page, place,
#    bytes, kind, shape, form, needs), which a pair keeps in its own
#    structure - so reading a pair asks the index nothing and holds nothing
#    in memory. Writing happens inside `writing()`: the index's own write
#    lock is taken first, so two processes never add to a page at once; the
#    pages touched are pushed to the disk before the index says they are
#    there. The pages are opened without a buffer, so one process reads what
#    another has just written.
#  User intention (Andrew, 2026-11-11): storing the models "As dehydrated
#    tokens ... In the same way and function"; 2026-11-10 18:30: tags "nests
#    of tags", signatures kept once. BUILD_LOG 1535; BUILD_LOG 1537 (a tensor of no
#    dimensions is read back with none).
# ============================================================================
"""The tensor book: each distinct tensor kept once, read back exactly from its place."""
from __future__ import annotations

import hashlib
import os
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path

import numpy as np

from .forms import Forms

SCHEMA = ("CREATE TABLE IF NOT EXISTS tensor (tag BLOB PRIMARY KEY, page TEXT NOT NULL, place INTEGER NOT NULL, "
          "bytes INTEGER NOT NULL, dtype TEXT NOT NULL, shape TEXT NOT NULL, form INTEGER NOT NULL, needs BLOB NOT NULL) "
          "WITHOUT ROWID")
COLUMNS = "tag, page, place, bytes, dtype, shape, form, needs"


def tag_of(values: np.ndarray) -> bytes:
    """Intention: the tag of a tensor - its kind, shape and values, and nothing else."""
    head = f"{values.dtype.str}|{','.join(map(str, values.shape))}|".encode()
    return hashlib.blake2b(head + np.ascontiguousarray(values).tobytes(), digest_size=16).digest()


class TensorBook:
    """Intention: every distinct tensor once, on pages; found by its tag when written, by its place when read."""

    def __init__(self, home) -> None:
        """Intention: the book's folder; its index is opened (made the first time)."""
        self.home = Path(home)
        self.home.mkdir(parents=True, exist_ok=True)
        self.forms = Forms()
        self.index = sqlite3.connect(self.home / "index.sqlite3", isolation_level=None, check_same_thread=False)
        self.index.execute(SCHEMA)
        self.kept_again = 0
        self.kept_new = 0
        self.open_pages = {}
        self.one_at_a_time = threading.RLock()
        self.in_writing = False
        self.touched = set()

    def _page(self, name: str):
        """Intention: a page, opened once without a buffer and kept open while the book is."""
        if name not in self.open_pages:
            (self.home / name).touch()
            self.open_pages[name] = (self.home / name).open("r+b", buffering=0)
        return self.open_pages[name]

    @contextmanager
    def writing(self):
        """Intention: one writer at a time across every process - the index's write lock is held from the first
        tensor to the last, the pages written are pushed to the disk, and only then does the index say so."""
        with self.one_at_a_time:
            if self.in_writing:
                yield self
                return
            self.index.execute("BEGIN IMMEDIATE")
            self.in_writing = True
            self.touched = set()
            try:
                yield self
                for name in self.touched:
                    os.fsync(self._page(name).fileno())
                self.index.execute("COMMIT")
            except BaseException:
                self.index.execute("ROLLBACK")
                raise
            finally:
                self.in_writing = False

    def where(self, tag: bytes):
        """Intention: the whole place of a kept tensor, or None when no tensor with this tag is kept."""
        with self.one_at_a_time:
            return self.index.execute(f"SELECT {COLUMNS} FROM tensor WHERE tag = ?", (tag,)).fetchone()

    def has(self, tag: bytes) -> bool:
        """Intention: whether this tensor is already kept."""
        return self.where(tag) is not None

    def put(self, values: np.ndarray, form: int = 0, needs: tuple = ()) -> bytes:
        """Intention: the tensor's tag, as before; its values are written only if no tensor with this tag is kept."""
        return self.place(values, form, needs)[0]

    def place(self, values: np.ndarray, form: int = 0, needs: tuple = ()) -> tuple:
        """Intention: the tensor's whole place (its tag first), kept the same way - what a pair keeps so that reading
        it back asks the index nothing."""
        values = np.ascontiguousarray(values).reshape(np.shape(values))  # a tensor of no dimensions keeps none
        tag = tag_of(values)
        with self.writing():
            found = self.where(tag)
            if found is not None:
                self.kept_again += 1
                return tuple(found)
            kept = self.forms.of(form).pack(values, [self.get(n) for n in needs])
            name = f"page-{tag[:1].hex()}.bin"
            out = self._page(name)
            place = out.seek(0, 2)
            view = memoryview(kept)
            while len(view):  # a page has no buffer, so a write may take only part; the rest follows
                view = view[out.write(view):]
            self.touched.add(name)
            row = (tag, name, place, len(kept), values.dtype.str, ",".join(map(str, values.shape)), int(form),
                   b"".join(needs))
            self.index.execute("INSERT INTO tensor VALUES (?, ?, ?, ?, ?, ?, ?, ?)", row)
            self.kept_new += 1
            return row

    def at(self, place: tuple) -> np.ndarray:
        """Intention: the tensor at a place, exactly as it was put - the index is not asked. Fewer bytes on the page
        than the place says is said, never handed on as a tensor."""
        _tag, page, start, size, dtype, shape, form, needs = place
        with self.one_at_a_time:
            src = self._page(page)
            src.seek(start)
            kept = bytearray(size)
            got, view = 0, memoryview(kept)
            while got < size:
                step = src.readinto(view[got:])
                if not step:
                    break
                got += step
        if got != size:
            raise OSError(f"the tensor book's {page} holds {got} of the {size} bytes kept at {start}")
        shape = tuple(int(n) for n in shape.split(",")) if shape else ()
        leaned = [self.get(needs[i:i + 16]) for i in range(0, len(needs), 16)]
        return self.forms.of(form).unpack(kept, dtype, shape, leaned)

    def get(self, tag: bytes) -> np.ndarray:
        """Intention: the tensor for a tag, exactly as it was put; a tag the book does not hold is said."""
        found = self.where(tag)
        if found is None:
            raise KeyError(f"the tensor book holds no tensor {tag.hex()}")
        return self.at(tuple(found))

    def size(self) -> int:
        """Intention: what the whole book takes on disk, in bytes."""
        return sum(p.stat().st_size for p in self.home.iterdir() if p.is_file())

    def count(self) -> int:
        """Intention: how many distinct tensors are kept."""
        with self.one_at_a_time:
            return int(self.index.execute("SELECT COUNT(*) FROM tensor").fetchone()[0])

    def close(self) -> None:
        """Intention: let go - every page and the index closed (BUILD_LOG 1547: the index was left open by a slip in
        BUILD_LOG 1539, where part of the file was written in twice)."""
        with self.one_at_a_time:
            for page in self.open_pages.values():
                page.close()
            self.open_pages = {}
            self.index.close()
