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
#    BUILD_LOG 1568: the book counts how many kept things point at each
#    tensor (`hold`, `let_go`). A tensor nothing points at any more leaves
#    the index and its place on the page is written over by the next tensor
#    of exactly its size - so a pair saved again does not make the book
#    grow. `settle` sets the counts for a book that grew before the counting
#    began. Whoever reads by place checks afterwards that what it read from
#    was not replaced meanwhile (door.py).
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
# Intention (BUILD_LOG 1568): how many kept things point at each tensor, and the places on the pages that nothing
# points at any more - so a tensor nobody uses gives its place to the next one of its size, and the book stops
# growing every time a pair is saved again.
HELD = "CREATE TABLE IF NOT EXISTS held (tag BLOB PRIMARY KEY, times INTEGER NOT NULL) WITHOUT ROWID"
MARK = "CREATE TABLE IF NOT EXISTS mark (name TEXT PRIMARY KEY, value TEXT NOT NULL) WITHOUT ROWID"
ROOM = ("CREATE TABLE IF NOT EXISTS room (page TEXT NOT NULL, place INTEGER NOT NULL, bytes INTEGER NOT NULL, "
        "PRIMARY KEY (bytes, page, place)) WITHOUT ROWID")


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
        fresh = self.index.execute("SELECT name FROM sqlite_master WHERE name = 'mark'").fetchone() is None \
            and self.index.execute("SELECT 1 FROM tensor LIMIT 1").fetchone() is None
        self.index.execute(HELD)
        self.index.execute(ROOM)
        self.index.execute(MARK)
        if fresh:
            # a book begun with the counting has every count right from its first tensor
            self.index.execute("INSERT OR IGNORE INTO mark VALUES ('settled', 'from the start')")
        self.kept_again = 0
        self.used_again = 0
        self.kept_new = 0
        self.open_pages = {}
        self.one_at_a_time = threading.RLock()
        self.in_writing = False
        self.touched = set()
        has_upgraded = self.index.execute("SELECT 1 FROM mark WHERE name = 'upgraded'").fetchone() is not None
        self.upgraded = (
            {bytes(r[0]): tuple(r) for r in self.index.execute(f"SELECT {COLUMNS} FROM tensor WHERE form != 0")}
            if has_upgraded else {}
        )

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
            free = self.index.execute("SELECT page, place FROM room WHERE bytes = ? LIMIT 1", (len(kept),)).fetchone()
            if free is not None:
                # a place nothing points at any more, of exactly this size, is written over (BUILD_LOG 1568)
                name, place = free
                self.index.execute("DELETE FROM room WHERE bytes = ? AND page = ? AND place = ?", (len(kept), name, place))
                out = self._page(name)
                out.seek(place)
                self.used_again += 1
            else:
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

    def hold(self, tags) -> None:
        """Intention (BUILD_LOG 1568): one more kept thing points at each of these tensors (a tensor named twice counts
        twice)."""
        with self.writing():
            for tag in tags:
                self.index.execute("INSERT INTO held VALUES (?, 1) ON CONFLICT(tag) DO UPDATE SET times = times + 1",
                                   (bytes(tag),))

    def let_go(self, tags) -> int:
        """Intention (BUILD_LOG 1568): one kept thing fewer points at each of these tensors. A tensor nothing points at
        any more leaves the index and its place on the page is free for the next tensor of its size; how many did.
        A tensor never counted (kept before the counting began) is left alone - only `settle` decides on those."""
        freed = 0
        with self.writing():
            for tag in tags:
                tag = bytes(tag)
                found = self.index.execute("SELECT times FROM held WHERE tag = ?", (tag,)).fetchone()
                if found is None:
                    continue
                if int(found[0]) > 1:
                    self.index.execute("UPDATE held SET times = times - 1 WHERE tag = ?", (tag,))
                    continue
                self.index.execute("DELETE FROM held WHERE tag = ?", (tag,))
                if self.settled():
                    freed += self._free(tag)
        return freed

    def settled(self) -> bool:
        """Intention: whether the counts are the whole truth - a book that grew before the counting began holds
        tensors that older kept things point at uncounted, so nothing in it is freed until `settle` has read them."""
        with self.one_at_a_time:
            return self.index.execute("SELECT 1 FROM mark WHERE name = 'settled'").fetchone() is not None

    def _free(self, tag: bytes) -> int:
        """Intention: the tensor's row taken out and its place noted as room; 1 when it was there."""
        row = self.where(tag)
        if row is None:
            return 0
        self.index.execute("DELETE FROM tensor WHERE tag = ?", (tag,))
        self.index.execute("INSERT OR IGNORE INTO room VALUES (?, ?, ?)", (row[1], int(row[2]), int(row[3])))
        return 1

    def settle(self, pointed: dict) -> dict:
        """Intention (BUILD_LOG 1568): the counts set to what really points at each tensor now ({tag: times}, from
        every kept thing read once), and every tensor nothing points at freed - for a book that grew before the
        counting began. A tensor another leans on (its `needs`) is kept while the one leaning on it is.
        {"kept", "freed", "bytes_freed"}."""
        with self.writing():
            wanted = {bytes(tag): int(times) for tag, times in pointed.items() if int(times) > 0}
            leaning = list(wanted)
            while leaning:
                row = self.where(leaning.pop())
                needs = row[7] if row is not None else b""
                for at in range(0, len(needs), 16):
                    if needs[at:at + 16] not in wanted:
                        wanted[needs[at:at + 16]] = 1
                        leaning.append(needs[at:at + 16])
            self.index.execute("DELETE FROM held")
            self.index.executemany("INSERT INTO held VALUES (?, ?)", list(wanted.items()))
            freed = bytes_freed = 0
            for tag, size in self.index.execute("SELECT tag, bytes FROM tensor").fetchall():
                if bytes(tag) not in wanted:
                    freed += self._free(bytes(tag))
                    bytes_freed += int(size)
            known = {bytes(row[0]) for row in self.index.execute("SELECT tag FROM tensor")}
            self.index.executemany("DELETE FROM held WHERE tag = ?", [(tag,) for tag in wanted if tag not in known])
            self.index.execute("INSERT OR REPLACE INTO mark VALUES ('settled', 'by settle')")
            return {"kept": len(wanted), "freed": freed, "bytes_freed": bytes_freed}

    def room(self) -> int:
        """Intention: the bytes on the pages that nothing points at, waiting to be written over."""
        with self.one_at_a_time:
            return int(self.index.execute("SELECT COALESCE(SUM(bytes), 0) FROM room").fetchone()[0])

    def at(self, place: tuple) -> np.ndarray:
        """Intention: the tensor at a place, exactly as it was put - the index is not asked. Fewer bytes on the page
        than the place says is said, never handed on as a tensor."""
        if self.upgraded and bytes(place[0]) in self.upgraded:
            place = self.upgraded[bytes(place[0])]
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

    def upgrade(self, tag: bytes, form: int, needs: tuple = ()) -> tuple | None:
        """Intention (Andrew, 2026-11-11 16:03-22:25): re-pack an existing tensor in `form` with `needs` when the new
        form is smaller and reads back bit for bit; frees the old page slot into `room` and records the new place."""
        tag = bytes(tag)
        with self.writing():
            found = self.where(tag)
            if found is None:
                return None
            _t, old_page, old_place, old_bytes, dtype, shape_str, _old_form, old_needs = found
            values = self.at(tuple(found))
            leaned = [self.get(n) for n in needs]
            kept = self.forms.of(form).pack(values, leaned)
            if len(kept) >= int(old_bytes):
                return None
            shape = tuple(int(n) for n in shape_str.split(",")) if shape_str else ()
            back = self.forms.of(form).unpack(kept, dtype, shape, leaned)
            if np.ascontiguousarray(back).view(np.uint8).tobytes() != np.ascontiguousarray(values).view(np.uint8).tobytes():
                return None
            free = self.index.execute("SELECT page, place FROM room WHERE bytes = ? LIMIT 1", (len(kept),)).fetchone()
            if free is not None:
                name, place = free
                self.index.execute("DELETE FROM room WHERE bytes = ? AND page = ? AND place = ?", (len(kept), name, place))
                out = self._page(name)
                out.seek(place)
                self.used_again += 1
            else:
                name = f"page-{tag[:1].hex()}.bin"
                out = self._page(name)
                place = out.seek(0, 2)
            view = memoryview(kept)
            while len(view):
                view = view[out.write(view):]
            self.touched.add(name)
            row = (tag, name, place, len(kept), dtype, shape_str, int(form), b"".join(needs))
            self.index.execute(
                "UPDATE tensor SET page = ?, place = ?, bytes = ?, form = ?, needs = ? WHERE tag = ?",
                (name, place, len(kept), int(form), b"".join(needs), tag),
            )
            self.index.execute("INSERT OR IGNORE INTO room VALUES (?, ?, ?)", (old_page, int(old_place), int(old_bytes)))
            if needs:
                self.hold(needs)
            if old_needs:
                old_list = [old_needs[i:i + 16] for i in range(0, len(old_needs), 16)]
                self.let_go(old_list)
            self.index.execute("INSERT OR REPLACE INTO mark VALUES ('upgraded', 'by epoch')")
            self.upgraded[tag] = row
            return row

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
