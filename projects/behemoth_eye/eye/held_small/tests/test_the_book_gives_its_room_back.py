# WARP3/projects/behemoth_eye/eye/held_small/tests/test_the_book_gives_its_room_back.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/tests/test_the_book_gives_its_room_back.py
#  Used by   : pytest.
#  Uses      : eye/held_small/book.py (TensorBook), eye/held_small/compact.py (compact, sweep); numpy.
#  Description:
#    A book with room nothing can use is compacted: every tensor reads back the same - by its tag, and by the place a
#    reader opened earlier still holds - the room is gone, the pages are smaller, a new tensor goes on the new page,
#    and the sweep takes away the old pages once nothing names them. A reader that opened the book before lets go
#    of the pages compaction retired the next time it reads (2026-11-22), so a sweep can take them on Windows too.
#  User intention (Andrew, 2026-11-21 19:10): "then do so" - the Eye's book compacted so its freed room is given back.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
sys.path.insert(0, str(Path(__file__).resolve().parents[5]))

import numpy as np

from behemoth_eye.eye.held_small.book import TensorBook, tag_of
from behemoth_eye.eye.held_small.compact import compact, sweep


def _pages(home: Path) -> int:
    """Intention: the bytes of every page on disk."""
    return sum(p.stat().st_size for p in home.glob("page-*.bin"))


def test_a_compacted_book_reads_back_the_same_with_its_room_given_back(tmp_path):
    home = tmp_path / "book"
    rng = np.random.default_rng(7)
    writer = TensorBook(home)
    kept = {}
    for k in range(40):
        values = rng.standard_normal((16 + k % 9, 8)).astype(np.float32)
        place = writer.place(values)
        writer.hold([place[0]])
        kept[place[0]] = (values, place)
    gone = list(kept)[::2]
    writer.let_go(gone)
    for tag in gone:
        del kept[tag]
    assert writer.room() > 0
    reader = TensorBook(home)          # another process, which opened the book before it was compacted
    before = _pages(home)
    done = compact(writer, say=lambda _line: None)
    # only the pages that held room are written again; every byte of room is given back
    assert 0 < done["tensors_moved"] <= len(kept) and done["room_given_back"] > 0 and writer.room() == 0
    for tag, (values, place) in kept.items():
        assert np.array_equal(writer.get(tag), values)
        assert np.array_equal(reader.at(place), values)       # an old place still gives the tensor, from where it is now
    moved = {r[0] for r in writer.index.execute("SELECT byte FROM current")}
    fresh = next(v for v in (rng.standard_normal((5, 5)).astype(np.float32) for _ in range(5000))
                 if tag_of(v)[:1].hex() in moved)
    row = writer.place(fresh)
    assert ".g" in row[1] and np.array_equal(writer.get(row[0]), fresh)   # a new tensor of a compacted byte: the new page
    reader.close()
    assert sweep(writer, say=lambda _line: None)               # the old pages nothing names are taken away
    assert _pages(home) < before
    for tag, (values, _place) in kept.items():
        assert np.array_equal(writer.get(tag), values)
    writer.close()


def test_a_reader_lets_go_of_the_pages_compaction_retired(tmp_path):
    """Intention (2026-11-22): a process that had the book open before it was compacted lets go of the old pages
    the next time it reads - on Windows a page still held open could not be swept away (3.2 GB was left)."""
    home = tmp_path / "book"
    rng = np.random.default_rng(11)
    writer = TensorBook(home)
    kept = {}
    for k in range(30):
        values = rng.standard_normal((12 + k % 7, 6)).astype(np.float32)
        place = writer.place(values)
        writer.hold([place[0]])
        kept[place[0]] = (values, place)
    writer.let_go(list(kept)[::3])
    for tag in list(kept)[::3]:
        del kept[tag]
    reader = TensorBook(home)
    for _tag, (values, place) in kept.items():
        assert np.array_equal(reader.at(place), values)       # the reader now holds the old pages open
    held_before = set(reader.open_pages)
    compact(writer, say=lambda _line: None)
    for _tag, (values, place) in kept.items():
        assert np.array_equal(reader.at(place), values)
    retired = {name for name in held_before if reader._retired(name)}
    assert retired and not retired & set(reader.open_pages)
    reader.close()
    writer.close()
    print(f"\n  [OK] the reader let go of {len(retired)} retired pages once it read after the compaction")


def test_a_kept_back_book_is_compacted_without_keeping_anything_back(tmp_path, monkeypatch):
    """Intention (BUILD_LOG 2496): the same rule compact needs that smaller_pass needed - a book that IS a
    kept-back book must be opened with keeping-back OFF, or compacting it writes the pile a second time instead
    of giving its room back. "no" in any position turns it off, with or without "sweep"; left out it is on, as
    every existing caller has always had it."""
    import numpy as np

    from projects.behemoth_eye.eye.held_small import book as book_file
    from projects.behemoth_eye.eye.held_small import compact as compact_file
    home = tmp_path / "book"
    first = book_file.TensorBook(home, keep_back=False)
    first.hold([first.place(np.arange(400, dtype=np.float32))[0]])
    first.close()
    asked = []
    real = book_file.TensorBook

    def watched(where, keep_back=True):
        """Intention: the book as compact asked for it, with what it asked for written down."""
        asked.append(bool(keep_back))
        return real(where, keep_back=False)
    monkeypatch.setattr(book_file, "TensorBook", watched)
    compact_file.main([str(home), "no"])
    compact_file.main([str(home), "sweep", "no"])
    compact_file.main([str(home), "no", "sweep"])
    assert asked == [False, False, False]
    compact_file.main([str(home)])
    compact_file.main([str(home), "sweep"])
    assert asked[-2:] == [True, True]
    assert not (home / "book_kept_back").exists()
