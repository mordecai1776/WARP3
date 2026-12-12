# WARP3/projects/behemoth_eye/eye/held_small/book.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/book.py
#  Used by   : eye/held_small/pair_form.py, eye/held_small/whole.py,
#              eye/held_small/epochs.py, warp2/house/held_small/weights_form.py
#              (tensor; parts_at for the small arithmetic),
#              warp2/tags/media/door.py (form_at - a picture's pixels straight
#              from form 6, BUILD_LOG 1653c) and pictures.py, eye/held_small/tests/.
#  Uses      : eye/held_small/forms.py (Forms), eye/held_small/kept_back.py (KeptBack - what is let go),
#              eye/held_small/writer_note.py (WriterNote - who holds the write lock); numpy; (stdlib) hashlib, mmap,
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
#    BUILD_LOG 1600c: AN UPGRADE IS SEEN BY EVERY PROCESS. `upgrade` moves a
#    tensor to a smaller form in a new place. Its old place used to be given
#    away at once, while a process that opened the book earlier still read
#    the tensor from there - and would have taken whatever was written over
#    it for the tensor, with no error. Now the old place is given away only
#    after the index says the new one and the book's count of upgrades
#    (upgrades.count, eight bytes every process shares in memory) has moved;
#    BUILD_LOG 1602c: ROOM OF ANY SIZE IS USED AGAIN. A tensor is written
#    over the smallest left place that holds it, and what is over stays room
#    (`_take_room`); it was only ever a place of exactly its size. And an
#    upgrade with no room to move into is written at a page's end only while
#    the book's room stays within its largest tensor - so making tensors
#    smaller can no longer make the pages grow without end.
#    BUILD_LOG 2865: LEFT PLACES SIDE BY SIDE ARE USED AS ONE. When no single left place holds a tensor, a run of
#    left places next to each other on one page is taken together (`_take_run`), before the page's end is - the
#    Eye's tensors grow from save to save and were going to the end every time, with 56 GB of room left beside them.
#    `at` reads the count before and after, and when it moved asks the index
#    where THIS tensor is (one look by its tag, remembered until the count
#    moves again). While the count is the one the book was opened at, the
#    index is still not asked. `parts_at` hands back a tensor as its kept
#    parts (form 4, rows) for the small arithmetic (small_math/).
#    BUILD_LOG 2224: NOTHING LET GO IS LOST. A tensor let go is kept back
#    before its place is given away - dehydrated in the book's kept-back
#    folder (kept_back.py) and compressed there by the epochs.
#    BUILD_LOG 2237: WHO HOLDS THE WRITE LOCK IS SAID. writing() notes its holder beside
#    the index while it holds the lock and logs each hold of a second or more
#    (writer_note.py); a writer that finds the lock taken names the holder.
#    BUILD_LOG 2238: the note is cleared while the lock is still held (clear_own before
#    COMMIT / ROLLBACK), and only its own note - never a successor's.
#    BUILD_LOG 2239: A WRITER WAITS PAST THE LONGEST HOLD. The index waits up to BUSY_WAIT seconds for another
#    writer's lock (it waited sqlite's own 5 s, while the warp's own holds were measured up to 13.7 s and train_eye
#    20920 failed "database is locked" on a book another process held).
#    BUILD_LOG 2241: A FAILED ROLLBACK STILL LETS GO OF THE LOCK. When ROLLBACK fails with the transaction still
#    open (Codex 603), the index is closed (which ends the transaction) and opened again, then the error is raised.
#  User intention (Andrew, 2026-11-11): storing the models "As dehydrated
#    tokens ... In the same way and function"; 2026-11-10 18:30: tags "nests
#    of tags", signatures kept once. BUILD_LOG 1535; BUILD_LOG 1537 (a tensor of no
#    dimensions is read back with none).
# ============================================================================
"""The tensor book: each distinct tensor kept once, read back exactly from its place."""
from __future__ import annotations

import hashlib
import mmap
import os
import sqlite3
import threading
import time
from contextlib import contextmanager
from pathlib import Path

import numpy as np

from .forms import Forms
from .writer_note import WriterNote

# Intention (BUILD_LOG 2239): how long a writer waits for another writer's lock on the index before it says the lock
# is taken (and names the holder). sqlite's own wait is 5 s; the warp's own longest hold, measured in
# writer.log.jsonl, was 13.7 s (train_pairs, 2026-11-24). 60 s is the kept-back index's own wait (kept_back.py).
BUSY_WAIT = 60.0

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
# Intention (2026-11-21, Andrew 19:10 "then do so" - the book compacted): the page each tag's first byte adds to now.
# A page made by compaction (compact.py) takes over from the one it was made from; with no row, the first page of
# that byte, as always (page-XX.bin).
CURRENT = "CREATE TABLE IF NOT EXISTS current (byte TEXT PRIMARY KEY, page TEXT NOT NULL) WITHOUT ROWID"


def tag_of(values: np.ndarray) -> bytes:
    """Intention: the tag of a tensor - its kind, shape and values, and nothing else."""
    head = f"{values.dtype.str}|{','.join(map(str, values.shape))}|".encode()
    # Intention: hash the same header and C-order bytes without two tensor-sized
    # bytes copies (train_pairs 25946 failed in tobytes under commit pressure).
    digest = hashlib.blake2b(head, digest_size=16)
    if values.size:
        digest.update(memoryview(np.ascontiguousarray(values)).cast("B"))
    return digest.digest()


class TensorBook:
    """Intention: every distinct tensor once, on pages; found by its tag when written, by its place when read."""

    def __init__(self, home, keep_back: bool = True) -> None:
        """Intention: the book's folder; its index is opened (made the first time). With `keep_back` (every book but a
        book of kept-back tensors itself, BUILD_LOG 2224), every tensor it lets go is kept back first (kept_back.py)."""
        self.home = Path(home)
        self.keep_back = bool(keep_back)
        self._kept_back = None
        self.home.mkdir(parents=True, exist_ok=True)
        self.forms = Forms()
        self.index = self._connect()
        self.index.execute(SCHEMA)
        fresh = self.index.execute("SELECT name FROM sqlite_master WHERE name = 'mark'").fetchone() is None \
            and self.index.execute("SELECT 1 FROM tensor LIMIT 1").fetchone() is None
        self.index.execute(HELD)
        self.index.execute(ROOM)
        self.index.execute(MARK)
        self.index.execute(CURRENT)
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
        # Intention (BUILD_LOG 2237): who holds the write lock and for how long, said beside the index (writer_note.py).
        self.writer_note = WriterNote(self.home)
        # Intention (BUILD_LOG 1600c): THE BOOK'S COUNT OF UPGRADES, SEEN BY EVERY PROCESS THAT HAS IT OPEN. An
        # upgrade moves a tensor to a new place and leaves its old one; a process that opened the book earlier still
        # holds the old place. The count is read first, then what has moved - so anything that moves afterwards
        # shows as a count that is no longer the one this book was opened at, and is asked of the index (`_now`).
        self.left: list = []
        self.turn_file, self.turns = self._open_turns()
        self.turn_loaded = self.turn_seen = self._turn()
        self.asked: dict = {}
        self.current_pages = self._current_pages()
        has_upgraded = self.index.execute("SELECT 1 FROM mark WHERE name = 'upgraded'").fetchone() is not None
        self.upgraded = (
            {bytes(r[0]): tuple(r) for r in self.index.execute(f"SELECT {COLUMNS} FROM tensor WHERE form != 0")}
            if has_upgraded else {}
        )

    def _open_turns(self):
        """Intention (BUILD_LOG 1600c): the count of upgrades as eight bytes every process shares - made the first
        time, then read with no call to the system (it is in memory for all of them at once)."""
        path = self.home / "upgrades.count"
        if not path.is_file() or path.stat().st_size < 8:
            with path.open("ab") as made:
                made.write(bytes(8))
        held = path.open("r+b")
        return held, mmap.mmap(held.fileno(), 8)

    def _current_pages(self) -> dict:
        """Intention (2026-11-22, BUILD_LOG 2163): each byte's page now, as compaction left it - read once at opening
        and again whenever the count of upgrades moves (compaction moves it), so no read asks the index for it."""
        return {str(b): str(p) for b, p in self.index.execute("SELECT byte, page FROM current")}

    def _retired(self, page: str) -> bool:
        """Intention (2026-11-22, BUILD_LOG 2163): whether a page is one compaction took everything off - a page of a
        byte whose page now is another. Compaction moves every tensor on that byte's pages onto the new one and clears
        their room, so nothing is ever kept on a retired page again."""
        name = str(page)
        if not (name.startswith("page-") and name.endswith(".bin") and len(name) >= 11):
            return False
        now = self.current_pages.get(name[5:7])
        return now is not None and now != name

    def _let_go_retired(self) -> None:
        """Intention (2026-11-22, seen: a sweep after compaction could take none of the old pages - the running Eye
        still held every one open, so 3.2 GB stayed on disk): a page compaction retired is never read again, so it is
        let go here, under the same lock every read of a page holds. A sweep can then take it away."""
        with self.one_at_a_time:
            for name in [n for n in self.open_pages if self._retired(n)]:
                self.open_pages.pop(name).close()

    def _turn(self) -> int:
        """Intention: the count of upgrades as it is now, for every process."""
        return int.from_bytes(self.turns[:8], "little")

    def _hand_on_left(self) -> None:
        """Intention (BUILD_LOG 1600c): the places upgrades left are given to the next tensors of their size only
        AFTER the index says where those tensors are now and the count has moved. A reader in another process that
        still held an old place sees the count move and asks again where the tensor is, before or after it read - so
        it never takes for a tensor the bytes of whatever was written over its old place."""
        if not self.left:
            return
        left, self.left = self.left, []
        # The count is moved while the index's write lock is held, so two processes upgrading at once each move it
        # (neither's move is lost), and the places are given away only when that lock is let go - after the move.
        self.index.execute("BEGIN IMMEDIATE")
        try:
            self.turns[:8] = (self._turn() + 1).to_bytes(8, "little")
            self.turns.flush()
            self.index.executemany("INSERT OR IGNORE INTO room VALUES (?, ?, ?)", left)
            self.index.execute("COMMIT")
        except BaseException:
            self._roll_back()   # the places stay left (unused room, never a wrong read); 2241: the lock let go for certain
            raise

    def _connect(self) -> sqlite3.Connection:
        """Intention: the index, opened the one way the book opens it - its own transactions, any thread, and a wait
        past the warp's longest measured hold (BUSY_WAIT, 2239)."""
        return sqlite3.connect(self.home / "index.sqlite3", isolation_level=None, check_same_thread=False,
                               timeout=BUSY_WAIT)

    def _roll_back(self) -> None:
        """Intention (BUILD_LOG 2241): end this writer's transaction so its write lock is surely let go. When ROLLBACK
        itself fails while the transaction is still open (Codex 603: the note was cleared, in_writing set False, yet
        the lock still held), the index is closed - closing ends the transaction
        and lets go of the lock - and opened again the same way, so the note, in_writing and the lock agree. The
        ROLLBACK error is raised with the first error as its context, so both are kept; it is not swallowed."""
        try:
            self.index.execute("ROLLBACK")
        except sqlite3.Error:
            if self.index.in_transaction:
                stuck, self.index = self.index, self._connect()
                try:
                    stuck.close()
                except sqlite3.Error as exc:
                    from warp2.record.swallowed import noted   # loaded only here, as writer_note.py does
                    noted("held_small.book.roll_back.close", exc)
            raise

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
            try:
                self.index.execute("BEGIN IMMEDIATE")
            except sqlite3.OperationalError as error:
                # BUILD_LOG 2237: the same error, with the holder named from its note - the wait itself is unchanged
                if "locked" in str(error):
                    raise sqlite3.OperationalError(self.writer_note.named(error)) from error
                raise
            self.writer_note.took()
            self.in_writing = True
            self.touched = set()
            outcome = "committed"
            try:
                yield self
                for name in self.touched:
                    os.fsync(self._page(name).fileno())
                self.writer_note.clear_own()   # 2238: cleared while the lock is still ours - never a successor's note
                self.index.execute("COMMIT")
            except BaseException as error:
                outcome = f"rolled back: {type(error).__name__}"
                self.writer_note.clear_own()   # 2238: as above, before the lock is let go
                try:
                    self._roll_back()
                except sqlite3.Error:
                    outcome += "; ROLLBACK failed - index closed and opened again"   # 2241
                    raise
                finally:
                    self.left = []   # nothing was upgraded after all, so no place was left ...
                    self.turn_loaded, self.asked = -1, {}   # ... and where a tensor is, is asked of the index from now on
                raise
            finally:
                self.in_writing = False
                self.writer_note.let_go(outcome)
            self._hand_on_left()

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
            free = self._take_room(len(kept))
            if free is not None:
                # a place nothing points at any more is written over (BUILD_LOG 1568; any that holds it, 1602c)
                name, place = free
                out = self._page(name)
                out.seek(place)
            else:
                name = self.end_page(tag)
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

    def end_page(self, tag: bytes) -> str:
        """Intention (2026-11-21): the page a new tensor of this tag is added at the end of - the one compaction made
        for its first byte, or that byte's first page."""
        byte = bytes(tag)[:1].hex()
        found = self.index.execute("SELECT page FROM current WHERE byte = ?", (byte,)).fetchone()
        return str(found[0]) if found is not None else f"page-{byte}.bin"

    def _take_room(self, size: int):
        """Intention (BUILD_LOG 1602c): (page, place) to write `size` bytes over - THE SMALLEST LEFT PLACE THAT HOLDS
        THEM, with what is over of it staying room - or None when no left place is big enough. Until now a left
        place was written over only by a tensor of exactly its size, so room of any other size was never used again
        and the pages only grew. Measured on a made book of model-like weights: separation epochs took 3 percent
        off what was kept and doubled the pages on disk (7.5 MB to 15.3 MB, 8 MB of it room nothing could use)."""
        size = int(size)
        if size <= 0:
            return None
        free = self.index.execute("SELECT page, place, bytes FROM room WHERE bytes >= ? ORDER BY bytes LIMIT 1",
                                  (size,)).fetchone()
        if free is None:
            return self._take_run(size)
        name, place, had = free[0], int(free[1]), int(free[2])
        self.index.execute("DELETE FROM room WHERE bytes = ? AND page = ? AND place = ?", (had, name, place))
        if had > size:
            self.index.execute("INSERT OR IGNORE INTO room VALUES (?, ?, ?)", (name, place + size, had - size))
        self.used_again += 1
        return name, place

    def _take_run(self, size: int):
        """Intention (BUILD_LOG 2865): (page, place) to write `size` bytes over - LEFT PLACES SIDE BY SIDE ON ONE PAGE,
        TAKEN TOGETHER - or None when no such run holds them. Each let-go place stays its own row of room, so places
        next to each other were never used as one. The Eye's tensors grow from save to save, so a new one was bigger
        than any single left place and went to a page's end every time. Measured 2026-12-10 on the Eye's pairs book:
        56.3 GB of room in 255 big places (largest 507 MB) against 41 big tensors of up to 596 MB; page-0f.bin was
        1,377 MB of nothing but room, six places all side by side; the pages grew about 6 GB an hour while C: was
        full. The run with the smallest total that holds the tensor is taken; its rows leave the room table and what
        is over of its last place stays room, as `_take_room` does with one place. The rows are not merged ahead of
        time, so each left place still names what it held (room_cover.py looks a place up by what it held)."""
        best = None   # (total, page, first place, the run's rows)
        page, run, total = None, [], 0
        for name, place, had in self.index.execute("SELECT page, place, bytes FROM room ORDER BY page, place"):
            place, had = int(place), int(had)
            if name != page or not run or run[-1][0] + run[-1][1] != place:
                page, run, total = name, [], 0   # a new page, or a gap: a new run begins here
            run.append((place, had))
            total += had
            while len(run) > 1 and total - run[0][1] >= size:
                total -= run.pop(0)[1]   # the run's first place is not needed to hold the tensor
            if total >= size and len(run) > 1 and (best is None or total < best[0]):
                best = (total, page, run[0][0], list(run))
        if best is None:
            return None
        total, name, first, rows = best
        for place, had in rows:
            self.index.execute("DELETE FROM room WHERE page = ? AND place = ? AND bytes = ?", (name, place, had))
        if total > size:
            self.index.execute("INSERT OR IGNORE INTO room VALUES (?, ?, ?)", (name, first + size, total - size))
        self.used_again += 1
        return name, first

    def _largest(self) -> int:
        """Intention: the bytes of the largest tensor the book keeps (nought for an empty book)."""
        with self.one_at_a_time:
            return int(self.index.execute("SELECT COALESCE(MAX(bytes), 0) FROM tensor").fetchone()[0])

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
        nothing_points_at = []
        began = time.perf_counter()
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
                    nothing_points_at.append(tag)
            freed = self._free_all(nothing_points_at)
        # Intention (BUILD_LOG 2234): a save that let tensors go (kept back) is told to the warp's own mine.
        if freed and self.keep_back:
            from .kept_back import tell_the_mine
            tell_the_mine(self.home, time.perf_counter() - began)
        return freed

    def settled(self) -> bool:
        """Intention: whether the counts are the whole truth - a book that grew before the counting began holds
        tensors that older kept things point at uncounted, so nothing in it is freed until `settle` has read them."""
        with self.one_at_a_time:
            return self.index.execute("SELECT 1 FROM mark WHERE name = 'settled'").fetchone() is not None

    def kept_back(self):
        """Intention (BUILD_LOG 2224): where this book's let-go tensors are kept back, opened the first time."""
        if self._kept_back is None:
            from .kept_back import KeptBack, folder_of
            self._kept_back = KeptBack(folder_of(self.home))
        return self._kept_back

    def _free_all(self, tags: list) -> int:
        """Intention (BUILD_LOG 2413): every tensor here freed, and all of them kept back in ONE turn of the kept-back
        book (kept_back.py KeptBack.batch) - not one turn of its book and index for each tensor. Measured 2026-11-29: a
        pair's re-keep took 0.17 s and its let-go 3.6 s, nearly all of it the kept-back book's write turns (two a
        tensor, each with its own commit and writer note); the Eye's save of 1,384 trained pairs took 3,897 s. If any
        one fails, none is kept back and none is freed (the two turns end together), so nothing is lost either way.
        How many were freed."""
        if not tags:
            return 0
        from contextlib import ExitStack
        with ExitStack() as batch:
            if self.keep_back:
                batch.enter_context(self.kept_back().batch())
            return sum(self._free(tag) for tag in tags)

    def _free(self, tag: bytes) -> int:
        """Intention: the tensor's row taken out and its place noted as room; 1 when it was there.

        Intention (Andrew, 2026-11-23 22:03: "all should be saved so none are lost"; 22:09: "fix it and have it
        dehydrate it then compress it insted"; BUILD_LOG 2224): NOTHING LET GO IS LOST. Before its place is given away
        the tensor is kept back - its bytes and what it was, in the book's kept-back folder, dehydrated in a tensor
        book of its own and compressed there by the epochs (kept_back.py, upkeep.py). Before this, its place was
        written over and its shape and kind forgotten."""
        row = self.where(tag)
        if row is None:
            return 0
        if self.keep_back:
            self.kept_back().keep(tuple(row), bytes(self._kept_bytes(row[1], int(row[2]), int(row[3]))))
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
            # Intention (BUILD_LOG 2413): all that nothing points at freed together, kept back in one turn.
            unwanted = [(bytes(tag), int(size)) for tag, size in
                        self.index.execute("SELECT tag, bytes FROM tensor").fetchall() if bytes(tag) not in wanted]
            freed = self._free_all([tag for tag, _size in unwanted])
            bytes_freed = sum(size for _tag, size in unwanted)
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
        place, kept = self._kept_now(place)
        _tag, _page, _start, _size, dtype, shape, form, needs = place
        shape = tuple(int(n) for n in shape.split(",")) if shape else ()
        leaned = [self.get(needs[i:i + 16]) for i in range(0, len(needs), 16)]
        return self.forms.of(form).unpack(kept, dtype, shape, leaned)

    def form_at(self, place: tuple) -> tuple:
        """Intention (BUILD_LOG 1653c; Andrew 2026-11-15 01:01: "start working more directly through the kg"): (the
        form a tensor is kept in now, the bytes kept for it) - for a reader that can take what it needs straight from
        a form's own content (a picture's pixels from form 6) without the tensor being made whole first."""
        now, kept = self._kept_now(place)
        return int(now[6]), bytes(kept)

    def parts_at(self, place: tuple):
        """Intention (BUILD_LOG 1600c): a kept tensor AS ITS PARTS, when the form it is kept in has parts the small
        arithmetic works on (forms.py Rows: the distinct rows and which of them each row is) - the tensor is not
        made whole. None for a tensor kept in any other form: that one is read with `at`."""
        if not hasattr(self.forms.of(self._now(place)[6]), "parts"):
            return None
        place, kept = self._kept_now(place)
        _tag, _page, _start, _size, dtype, shape, form, _needs = place
        form = self.forms.of(form)
        if not hasattr(form, "parts"):   # it moved to another form between the asking and the reading
            return None
        return form.parts(kept, dtype, tuple(int(n) for n in shape.split(",")) if shape else ())

    def _now(self, place: tuple) -> tuple:
        """Intention (BUILD_LOG 1600c): where this tensor is kept NOW. While the book's count of upgrades is the one
        this process opened it at, that is its own place or the one this process noted for it - the index is not
        asked. Once the count has moved, some process moved a tensor: each tensor's place is then asked of the index
        the first time it is read at that count (one look by its tag) and remembered until the count moves again -
        never the whole list of moved tensors read again, which for the picture book is every picture."""
        tag = bytes(place[0])
        turn = self._turn()
        if turn != self.turn_seen:
            self.asked = {}
            self.turn_seen = turn
            self.current_pages = self._current_pages()
            self._let_go_retired()
        if turn == self.turn_loaded:
            now = self.upgraded.get(tag, place) if self.upgraded else place
            # Intention (2026-11-22, BUILD_LOG 2163): a place kept on disk before a compaction (a pair's .tags) names a
            # page compaction retired; a process opened after it has the count it was opened at and would trust that
            # place - so a place on a retired page is asked of the index, once, like a moved one.
            if not self._retired(now[1]):
                return now
        found = self.asked.get(tag)
        if found is None:
            row = self.where(tag)
            found = self.asked[tag] = tuple(row) if row is not None else place
        return found

    def _kept_now(self, place: tuple) -> tuple:
        """Intention (BUILD_LOG 1600c): (where the tensor is now, the bytes kept there). The count of upgrades is read
        before and after: unmoved, nothing was given away meanwhile and what was read is the tensor. Moved, THIS
        tensor's place is asked again - if it is where it was, what was read is still it (another tensor moved); if
        it moved, it is read from where it is now. So a reader never spins on other tensors' upgrades."""
        turn = self._turn()
        now = self._now(place)
        while True:
            kept = self._kept_bytes(now[1], int(now[2]), int(now[3]))
            after = self._turn()
            if after == turn:
                return now, kept
            turn = after
            again = self._now(place)
            if (again[1], int(again[2]), int(again[3]), int(again[6])) == (now[1], int(now[2]), int(now[3]), int(now[6])):
                return now, kept
            now = again

    def _kept_bytes(self, page: str, start: int, size: int) -> bytearray:
        """Intention: the bytes kept at a place on a page; fewer than the place says is said, never handed on."""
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
        return kept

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
            return self._write_upgrade(found, form, needs, kept)

    def upgrade_with(self, found: tuple, form: int, needs: tuple, kept: bytes, than: int | None = None) -> tuple | None:
        """Intention (BUILD_LOG 2234): an upgrade whose new form was made, and read back the same, OUTSIDE the book's
        write lock - for a form that takes long to make (form 7, the warp's own compression), so the book is not held
        from every other process meanwhile. Written only if the tensor is still kept where `found` said and the new
        form is smaller than `than` (what it is kept as now, unless said - a tensor leaving the zip-style form 5 for
        the warp's own is bound by its plain size, Andrew 2026-11-19: no zip anywhere); None otherwise."""
        tag = bytes(found[0])
        with self.writing():
            now = self.where(tag)
            bound = int(now[3]) if now is not None and than is None else int(than or 0)
            if now is None or tuple(now[1:4]) != tuple(found[1:4]) or len(kept) >= bound:
                return None
            return self._write_upgrade(tuple(now), form, needs, kept)

    def _write_upgrade(self, found: tuple, form: int, needs: tuple, kept: bytes) -> tuple | None:
        """Intention: the new form written (into room, or at a page's end within the room rule) and the index told;
        called inside the write lock."""
        tag = bytes(found[0])
        _t, old_page, old_place, old_bytes, dtype, shape_str, _old_form, old_needs = found
        free = self._take_room(len(kept))
        if free is not None:
            name, place = free
            out = self._page(name)
            out.seek(place)
        elif self.room() + int(old_bytes) > self._largest():
            # Intention (BUILD_LOG 1602c): AN UPGRADE DOES NOT PILE ROOM UP. With no left place to move into, the
            # new form would be written at the end of a page and the old place left behind as well. That is
            # allowed only while the room left in the book stays within the size of the largest tensor it
            # keeps - so the pages grow by one tensor's worth at most, and after that every upgrade moves into
            # room an earlier one left. Past that, the tensor stays as it is.
            return None
        else:
            name = self.end_page(tag)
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
        # Intention (BUILD_LOG 1600c): the old place is LEFT, not given away here. It is given to the next tensor
        # of its size only once this is in the index and the count has moved (`_hand_on_left`), so a process
        # still holding the old place reads the tensor from it whole until then, and from the new place after.
        self.left.append((old_page, int(old_place), int(old_bytes)))
        if needs:
            self.hold(needs)
        if old_needs:
            old_list = [old_needs[i:i + 16] for i in range(0, len(old_needs), 16)]
            self.let_go(old_list)
        self.index.execute("INSERT OR REPLACE INTO mark VALUES ('upgraded', 'by epoch')")
        self.upgraded[tag] = row
        self.asked[tag] = row
        return row

    def get(self, tag: bytes) -> np.ndarray:
        """Intention: the tensor for a tag, exactly as it was put; a tag the book does not hold is said."""
        found = self.where(tag)
        if found is None:
            raise KeyError(f"the tensor book holds no tensor {tag.hex()}")
        return self.at(tuple(found))

    def size(self) -> int:
        """Intention: what the whole book takes on disk, in bytes."""
        return sum(p.stat().st_size for p in self.home.iterdir() if p.is_file() and not p.name.startswith("writer."))  # the lock's note is not the book (2237)

    def count(self) -> int:
        """Intention: how many distinct tensors are kept."""
        with self.one_at_a_time:
            return int(self.index.execute("SELECT COUNT(*) FROM tensor").fetchone()[0])

    def close(self) -> None:
        """Intention: let go of the kept-back folder (if it was opened), then the book's own pages and index."""
        if self._kept_back is not None:
            self._kept_back.close()
            self._kept_back = None
        self._close_book()

    def _close_book(self) -> None:
        """Intention: let go - every page and the index closed (BUILD_LOG 1547: the index was left open by a slip in
        BUILD_LOG 1539, where part of the file was written in twice)."""
        with self.one_at_a_time:
            for page in self.open_pages.values():
                page.close()
            self.open_pages = {}
            self.index.close()
            self.turns.close()
            self.turn_file.close()
