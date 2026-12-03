# WARP3/projects/behemoth_eye/eye/held_small/compact.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/compact.py
#  Used by   : eye/held_small/upkeep.py (one byte at a time, each turn of the warp's keep_eye_book_small step -
#              BUILD_LOG 2218); started by hand or by the warp's command lane:
#              python -m eye.held_small.compact <book folder> [sweep] [keep_back]; eye/held_small/tests/test_the_book_gives_its_room_back.py.
#  Uses      : eye/held_small/book.py (TensorBook - its write lock, its pages, its index, its count of upgrades);
#              eye/held_small/room_cover.py (RoomCover - the room kept back before it is given back, BUILD_LOG 2244);
#              (stdlib) os, re, sys, time, pathlib.
#  Description:
#    THE TENSOR BOOK GIVES ITS ROOM BACK. A place nothing points at is used again only by a tensor that fits in it,
#    so what is left over of it stays as room nothing can use; measured on the Eye's book (2026-11-21): 2.28 GB of
#    tensors on 18 GB of pages, 16.5 GB of it room. For each first byte of the tags, inside the book's write lock:
#    every tensor on that byte's pages is copied, end to end, onto a new page; the index is told each tensor's new
#    place, that byte's room is gone, and the new page is the one that byte adds to from now on (book.py `end_page`).
#    Only after that is written does the book's count of upgrades move - the same way an upgrade moves a tensor
#    (BUILD_LOG 1600c) - so every process that holds a place asks the index where the tensor is now, and reads it
#    from there. The old pages are left whole, so a reader that read the count before it moved still reads a
#    whole tensor; they are taken away by a later run (`sweep`), once nothing in the index names them.
#    Every tensor is read back from its new place and checked byte for byte before the index is told.
#  User intention (Andrew, 2026-11-21 19:10): "then do so" - the Eye's book compacted so its freed room is given back,
#    then the Eye run from the book alone. (2026-11-12): "The small form of the kg should be the only thing there".
# ============================================================================
"""The tensor book's pages rewritten with no room between the tensors, every process told, the old pages swept later."""
from __future__ import annotations

import os
import re
import sys
import time
from pathlib import Path

# Intention: a page's name - its tag byte and, for a page compaction made, its generation.
PAGE = re.compile(r"^page-([0-9a-f]{2})(?:\.g(\d+))?\.bin$")


# Intention (BUILD_LOG 2244): the pages a compaction left whose every byte is held elsewhere - their tensors on the new
# page, their room kept back - so they are let go, not kept beside the book (upkeep.keep_retired).
LET_GO = "CREATE TABLE IF NOT EXISTS let_go_page (name TEXT PRIMARY KEY) WITHOUT ROWID"


def _named(book) -> set:
    """Intention: every page the index names - by a tensor, by room, or as a byte's page now."""
    q = book.index.execute
    return ({r[0] for r in q("SELECT DISTINCT page FROM tensor")} | {r[0] for r in q("SELECT DISTINCT page FROM room")}
            | {r[0] for r in q("SELECT page FROM current")})


def _generation(book, byte: str) -> int:
    """Intention: the next generation for a byte's page - one past every page of it on disk or in the index."""
    seen = [int(m.group(2) or 0) for p in list(book.home.glob(f"page-{byte}*.bin")) + [Path(n) for n in _named(book)]
            if (m := PAGE.match(Path(p).name)) and m.group(1) == byte]
    return max(seen, default=0) + 1


def _one_byte(book, byte: str, say) -> dict:
    """Intention: one byte's tensors copied end to end onto a new page, each checked, the index told; what moved."""
    q = book.index.execute
    with book.writing():
        pages = sorted({r[0] for r in q("SELECT DISTINCT page FROM tensor WHERE page LIKE ?", (f"page-{byte}%",))}
                       | {r[0] for r in q("SELECT DISTINCT page FROM room WHERE page LIKE ?", (f"page-{byte}%",))})
        room = int(q("SELECT COALESCE(SUM(bytes), 0) FROM room WHERE page LIKE ?", (f"page-{byte}%",)).fetchone()[0])
        if not room and len(pages) <= 1:
            return {"byte": byte, "moved": 0, "room_given_back": 0, "pages_left": []}
        new = f"page-{byte}.g{_generation(book, byte)}.bin"
        out = book._page(new)
        rows = q("SELECT tag, page, place, bytes FROM tensor WHERE page LIKE ? ORDER BY page, place",
                 (f"page-{byte}%",)).fetchall()
        at, moved = 0, 0
        for tag, page, place, size in rows:
            kept = book._kept_bytes(page, int(place), int(size))
            out.seek(at)
            view = memoryview(kept)
            while len(view):
                view = view[out.write(view):]
            if book._kept_bytes(new, at, int(size)) != kept:
                raise OSError(f"the tensor book's new page {new} did not give back what was copied to {at}")
            q("UPDATE tensor SET page = ?, place = ? WHERE tag = ?", (new, at, bytes(tag)))
            at += int(size)
            moved += 1
        book.touched.add(new)
        if book.keep_back:
            # Intention (BUILD_LOG 2244): before the room is given back, every place of it made sure of - already kept
            # back, or kept back now - so the pages left hold nothing that is not held elsewhere, and are let go, not
            # kept again whole beside the book.
            from .room_cover import RoomCover
            cover = getattr(book, "room_cover", None) or RoomCover(book)
            book.room_cover = cover
            cover.cover(q("SELECT page, place, bytes FROM room WHERE page LIKE ?", (f"page-{byte}%",)).fetchall())
            q(LET_GO)
            book.index.executemany("INSERT OR IGNORE INTO let_go_page VALUES (?)", [(p,) for p in pages if p != new])
        q("DELETE FROM room WHERE page LIKE ?", (f"page-{byte}%",))
        q("INSERT OR REPLACE INTO current VALUES (?, ?)", (byte, new))
    _move_the_count(book)
    say(f"  byte {byte}: {moved:,} tensors onto {new} ({at:,} bytes); {room:,} bytes of room given back")
    return {"byte": byte, "moved": moved, "room_given_back": room, "pages_left": [p for p in pages if p != new]}


def _move_the_count(book) -> None:
    """Intention: the book's count of upgrades moved once what was moved is written, so every process holding a place
    asks the index where its tensor is now (book.py _hand_on_left does the same for an upgrade)."""
    book.index.execute("BEGIN IMMEDIATE")
    try:
        book.turns[:8] = (book._turn() + 1).to_bytes(8, "little")
        book.turns.flush()
        book.index.execute("COMMIT")
    except BaseException:
        book.index.execute("ROLLBACK")
        raise
    book.asked = {}
    book.upgraded = {bytes(r[0]): tuple(r) for r in book.index.execute(
        "SELECT tag, page, place, bytes, dtype, shape, form, needs FROM tensor WHERE form != 0")}


def sweep(book, say=print) -> list:
    """Intention: the page files nothing in the index names any more - taken away; one still held open by another
    process is left and said, for the next sweep."""
    named, gone = _named(book), []
    for path in sorted(book.home.glob("page-*.bin")):
        if path.name in named:
            continue
        handle = book.open_pages.pop(path.name, None)
        if handle is not None:
            handle.close()
        try:
            path.unlink()
            gone.append(path.name)
        except OSError as held:  # fault: ok a page another process still has open is left for the next sweep, and said
            say(f"  {path.name} is still held open ({type(held).__name__}); the next sweep takes it")
    return gone


def compact(book, say=print) -> dict:
    """Intention: every byte's pages compacted, one byte at a time (the write lock is held for one byte only); what it
    came to."""
    began = time.monotonic()
    bytes_ = sorted({m.group(1) for n in _named(book) if (m := PAGE.match(n))})
    done = {"tensors_moved": 0, "room_given_back": 0, "pages_left": []}
    for byte in bytes_:
        got = _one_byte(book, byte, say)
        done["tensors_moved"] += got["moved"]
        done["room_given_back"] += got["room_given_back"]
        done["pages_left"] += got["pages_left"]
    done["seconds"] = round(time.monotonic() - began, 1)
    return done


def main(args: list) -> None:
    """Intention: `<book folder> [sweep] [keep_back]` - compacts it; with `sweep`, takes away the old pages nothing
    names instead. Each line said as it happens.

    `keep_back` says whether the book this opens keeps back what it lets go, and it must be "no" FOR A BOOK THAT
    IS ITSELF A KEPT-BACK BOOK (BUILD_LOG 2496), for the same reason smaller_pass takes it: a book that keeps
    back its own kept-back tensors writes the pile a second time instead of making it smaller. Left out, it is
    on, exactly as every existing caller has always had it.
    """
    from .book import TensorBook
    say = lambda line: print(time.strftime("%H:%M:%S"), line, flush=True)  # noqa: E731
    rest = [str(one).lower() for one in args[1:]]
    keep_back = not any(one in ("no", "0", "off", "false") for one in rest)
    say(f"the book at {args[0]}, keeping back what it lets go: {'yes' if keep_back else 'no'}")
    book = TensorBook(Path(args[0]), keep_back=keep_back)
    try:
        if "sweep" in rest:
            say(f"swept: {sweep(book, say)}")
        else:
            say(f"before: {sum(p.stat().st_size for p in book.home.glob('page-*.bin')):,} bytes of pages, "
                f"{book.room():,} of them room")
            say(f"done: {compact(book, say)}")
    finally:
        book.close()


if __name__ == "__main__":
    main(sys.argv[1:])
