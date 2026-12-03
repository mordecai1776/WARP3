# WARP3/projects/behemoth_eye/eye/held_small/rewrite.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/rewrite.py
#  Used by   : eye/held_small/smaller_pass.py (SmallerPass - each byte's pages written again with its smaller forms);
#              eye/held_small/tests/test_a_whole_book_is_made_smaller_in_one_pass.py.
#  Uses      : eye/held_small/compact.py (PAGE, LET_GO, _generation, _move_the_count), eye/held_small/room_cover.py
#              (RoomCover), eye/held_small/book.py (TensorBook - its write lock, pages, index); (stdlib) json.
#  Description:
#    ONE BYTE'S PAGES WRITTEN AGAIN, SMALLER. A compaction (compact.py) and the upgrades of many tensors done as one:
#    every tensor on that byte's pages is copied, end to end, onto a new page - in the smaller form made for it (made
#    outside the book's lock and read back the same before it came here) where there is one, as it was where there is
#    not. Each is read back from its new place and checked byte for byte before the index is told. The room of those
#    pages is made sure of first (kept back, or already kept back - room_cover.py), so the pages left hold nothing
#    that is not held elsewhere and are let go (compact.LET_GO). Only then does the book's count of upgrades move, so
#    every process holding a place asks the index where the tensor is now.
#    Before this, a smaller form was an upgrade of one tensor at a time: written at a page's end, its old place left
#    as room - and past the size of the book's largest tensor in room, no upgrade was let through until a compaction
#    (book.py _write_upgrade, BUILD_LOG 1602c). With 45,041 pictures to make smaller that is one upgrade and a
#    compaction over and over; here each byte's pages are written once.
#    A form made for a tensor that has moved or changed since (another process upgraded it meanwhile) is not used.
#  User intention (Andrew, 2026-11-25 08:24: "We need to make space and figure out what is not dehydrated and
#    compressing right or what is holding on to useless data"; 17:57: "Yes" - the pictures and the house models next).
# ============================================================================
"""One byte's pages of a tensor book written again with the smaller forms made for its tensors."""
from __future__ import annotations

from .compact import LET_GO, _generation, _move_the_count


def rewrite_byte(book, byte: str, made: dict, say=lambda line: None) -> dict:
    """Intention: byte `byte`'s tensors onto a new page - in the form made for each in `made` ({tag: (form, the place
    it was made from (page, place, bytes), the kept bytes)}) when the tensor is still at that place, else as it is.
    {"byte", "moved", "smaller", "bytes_before", "bytes_after", "room_given_back", "pages_left"}."""
    q = book.index.execute
    like = (f"page-{byte}%",)
    with book.writing():
        pages = sorted({r[0] for r in q("SELECT DISTINCT page FROM tensor WHERE page LIKE ?", like)}
                       | {r[0] for r in q("SELECT DISTINCT page FROM room WHERE page LIKE ?", like)})
        rows = q("SELECT tag, page, place, bytes, form, needs FROM tensor WHERE page LIKE ? ORDER BY page, place",
                 like).fetchall()
        room = int(q("SELECT COALESCE(SUM(bytes), 0) FROM room WHERE page LIKE ?", like).fetchone()[0])
        if not rows and not room:
            return {"byte": byte, "moved": 0, "smaller": 0, "bytes_before": 0, "bytes_after": 0,
                    "room_given_back": 0, "pages_left": []}
        new = f"page-{byte}.g{_generation(book, byte)}.bin"
        out = book._page(new)
        at, moved, smaller, before, after, changes = 0, 0, 0, 0, 0, []
        for tag, page, place, size, form, needs in rows:
            tag, size = bytes(tag), int(size)
            offer = made.get(tag)
            use = offer is not None and tuple(offer[1]) == (page, int(place), size) and not needs \
                and len(offer[2]) < size
            kept = bytes(offer[2]) if use else bytes(book._kept_bytes(page, int(place), size))
            out.seek(at)
            view = memoryview(kept)
            while len(view):
                view = view[out.write(view):]
            if bytes(book._kept_bytes(new, at, len(kept))) != kept:
                raise OSError(f"the tensor book's new page {new} did not give back what was written at {at}")
            changes.append((new, at, len(kept), int(offer[0]) if use else int(form), tag))
            before += size
            after += len(kept)
            at += len(kept)
            moved += 1
            smaller += bool(use)
        book.touched.add(new)
        if book.keep_back:
            from .room_cover import RoomCover
            cover = getattr(book, "room_cover", None) or RoomCover(book)
            book.room_cover = cover
            cover.cover(q("SELECT page, place, bytes FROM room WHERE page LIKE ?", like).fetchall())
            q(LET_GO)
            book.index.executemany("INSERT OR IGNORE INTO let_go_page VALUES (?)", [(p,) for p in pages if p != new])
        book.index.executemany("UPDATE tensor SET page = ?, place = ?, bytes = ?, form = ? WHERE tag = ?", changes)
        q("DELETE FROM room WHERE page LIKE ?", like)
        q("INSERT OR REPLACE INTO current VALUES (?, ?)", (byte, new))
        if smaller:
            q("INSERT OR REPLACE INTO mark VALUES ('upgraded', 'by the smaller pass')")
    _move_the_count(book)
    say(f"  byte {byte}: {moved:,} tensors onto {new}, {smaller:,} of them smaller; "
        f"{before / 1e6:,.1f} MB -> {after / 1e6:,.1f} MB; {room / 1e6:,.1f} MB of room given back")
    return {"byte": byte, "moved": moved, "smaller": smaller, "bytes_before": before, "bytes_after": after,
            "room_given_back": room, "pages_left": [p for p in pages if p != new]}
