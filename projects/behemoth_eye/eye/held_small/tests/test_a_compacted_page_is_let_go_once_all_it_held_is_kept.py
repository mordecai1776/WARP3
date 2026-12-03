# WARP3/projects/behemoth_eye/eye/held_small/tests/test_a_compacted_page_is_let_go_once_all_it_held_is_kept.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/tests/test_a_compacted_page_is_let_go_once_all_it_held_is_kept.py
#  Used by   : CHECK_FIXES.bat; pytest.
#  Uses      : eye/held_small/{book,compact,upkeep,room_cover,kept_back}.py; numpy; pytest.
#  Description:
#    BUILD_LOG 2244: a compaction makes sure of every place of room (already kept back, or kept back now as its bytes)
#    and the pages it leaves are let go, not kept again whole beside the book - nothing read back differently, nothing
#    lost, and the bytes on disk once, not twice.
#  User intention (Andrew, 2026-11-25 08:24: "what is holding on to useless data"; 08:32: "Get it done").
# ============================================================================
"""A compacted page is let go once every byte it held is held elsewhere."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[5]))
sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

import numpy as np

from behemoth_eye.eye.held_small.book import TensorBook
from behemoth_eye.eye.held_small.compact import compact
from behemoth_eye.eye.held_small.upkeep import RETIRED, _unnamed_pages


def _values(seed: int) -> np.ndarray:
    """Intention: a small tensor of its own."""
    return np.random.default_rng(seed).standard_normal((32, 16)).astype(np.float32)


def test_room_already_kept_back_is_not_kept_again_and_the_page_is_let_go(tmp_path):
    book = TensorBook(tmp_path / "book")
    tags = []
    for k in range(10):
        place = book.place(_values(k))
        book.hold([place[0]])
        tags.append((place[0], _values(k)))
    book.let_go([t for t, _ in tags[:5]])                       # kept back as they go (BUILD_LOG 2224)
    compact(book, say=lambda line: None)
    kept, gone = _unnamed_pages(book, lambda line: None)
    assert gone and not kept and not (tmp_path / RETIRED).exists()
    with book.kept_back().lock:
        assert book.kept_back().index.execute("SELECT COUNT(*) FROM span").fetchone()[0] == 0   # nothing kept twice
    for tag, values in tags[5:]:
        assert np.array_equal(book.get(tag), values)
    for tag, values in tags[:5]:
        assert np.array_equal(book.kept_back().read(tag, book), values)
    book.close()


def test_room_never_kept_back_is_kept_as_its_bytes_before_the_page_goes(tmp_path):
    home = tmp_path / "book"
    before = TensorBook(home, keep_back=False)                  # as books were before kept-back books existed
    tags = []
    for k in range(8):
        place = before.place(_values(20 + k))
        before.hold([place[0]])
        tags.append((place[0], _values(20 + k)))
    with before.one_at_a_time:
        old = {bytes(r[0]): (r[1], int(r[2])) for r in before.index.execute("SELECT tag, page, place FROM tensor")}
    before.let_go([t for t, _ in tags[:4]])                     # let go with nothing kept back
    before.close()
    book = TensorBook(home)
    compact(book, say=lambda line: None)
    kept, gone = _unnamed_pages(book, lambda line: None)
    assert gone and not kept
    for tag, values in tags[:4]:
        page, place = old[bytes(tag)]
        assert book.kept_back().span(page, place) == values.tobytes()
    for tag, values in tags[4:]:
        assert np.array_equal(book.get(tag), values)
    book.close()


def test_a_page_left_by_a_compaction_before_this_is_still_kept_beside_the_book(tmp_path):
    book = TensorBook(tmp_path / "book")
    place = book.place(_values(40))
    book.hold([place[0]])
    stray = tmp_path / "book" / "page-zz.g1.bin"                # not marked as held elsewhere
    stray.write_bytes(b"old bytes nothing names")
    kept, gone = _unnamed_pages(book, lambda line: None)
    assert kept == ["page-zz.g1.bin"] and not gone
    assert (tmp_path / RETIRED / "page-zz.g1.bin").read_bytes() == b"old bytes nothing names"
    book.close()
