# WARP3/projects/behemoth_eye/eye/held_small/tests/test_a_kept_back_books_own_retired_pages_are_given_back.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/tests/test_a_kept_back_books_own_retired_pages_are_given_back.py
#  Used by   : CHECK_FIXES.bat; pytest.
#  Uses      : eye/held_small/{book,upkeep,compact}.py; numpy.
#  Description:
#    BUILD_LOG 2506: the kept-back book's OWN retired pages. A page the index names nothing of is given back - by
#    being put where the BOOK'S OWN SWEEP judges it, not by any new way of deleting a page. A page the index DOES
#    name stays retired. A page whose name is already taken beside the book stays retired, because moving it would
#    write over a live page. And an ordinary book's retired pages are never touched by this at all, because in an
#    ordinary book a page nothing names still holds the old versions of weights, which are what the kept-back book
#    is for.
#  User intention (Andrew, 2026-12-01): "Sweep, and clear pages_retired too" - and not by hand every night.
# ============================================================================
"""A kept-back book's own retired pages are given back by the book's own test."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[5]))
sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

import numpy as np

from behemoth_eye.eye.held_small.book import TensorBook
from behemoth_eye.eye.held_small.upkeep import RETIRED, GivingBackRetired, Measures, is_kept_back_book


def _values(seed: int) -> np.ndarray:
    """Intention: a small tensor of its own."""
    return np.random.default_rng(seed).standard_normal((16, 8)).astype(np.float32)


def _retired(book, name: str, bytes_: bytes) -> Path:
    """Intention: a page sitting retired beside a book, as a compaction leaves one."""
    folder = Path(book.home).parent / RETIRED
    folder.mkdir(parents=True, exist_ok=True)
    page = folder / name
    page.write_bytes(bytes_)
    return page


def _kept_back_book(home):
    """Intention: a real kept-back book - the book inside a folder that holds the kept-back index."""
    ordinary = TensorBook(home / "book")
    place = ordinary.place(_values(1))
    ordinary.hold([place[0]])
    ordinary.let_go([place[0]])          # makes the kept-back folder and its index
    kept = ordinary.kept_back().book
    assert is_kept_back_book(kept) and not is_kept_back_book(ordinary)
    return ordinary, kept


def test_a_page_the_index_names_nothing_of_is_given_back_by_the_books_own_sweep(tmp_path):
    ordinary, kept = _kept_back_book(tmp_path)
    said = []
    work = GivingBackRetired(kept, Measures(kept.home), said.append)
    page = _retired(kept, "page-ff.g9.bin", b"an old copy of what was already kept back")
    size = page.stat().st_size
    assert work.next(None) == page
    work.do(page, None)
    assert work.done["pages_given_back"] == 1 and work.done["page_bytes_given_back"] == size
    assert not page.exists() and not (Path(kept.home) / page.name).exists()   # the sweep took it
    assert work.next(None) is None
    ordinary.close()


def test_a_page_the_index_does_name_stays_retired(tmp_path):
    ordinary, kept = _kept_back_book(tmp_path)
    said = []
    work = GivingBackRetired(kept, Measures(kept.home), said.append)
    named = sorted(Path(kept.home).glob("page-*.bin"))[0].name     # a page the kept-back book really uses
    page = _retired(kept, named, b"not this one")
    work.do(page, None)
    assert work.done["pages_given_back"] == 0 and page.exists()
    assert any("IS named by the index" in line for line in said)
    ordinary.close()


def test_a_name_already_taken_beside_the_book_stays_retired_so_no_live_page_is_written_over(tmp_path):
    ordinary, kept = _kept_back_book(tmp_path)
    said = []
    work = GivingBackRetired(kept, Measures(kept.home), said.append)
    beside = Path(kept.home) / "page-ee.g1.bin"
    beside.write_bytes(b"a page beside the book the index does not name yet")
    page = _retired(kept, beside.name, b"a different page of the same name")
    work.do(page, None)
    assert work.done["pages_given_back"] == 0 and page.exists()
    assert beside.read_bytes() == b"a page beside the book the index does not name yet"
    assert any("already a page beside the book" in line for line in said)
    ordinary.close()


def test_an_ordinary_books_retired_pages_are_never_given_back_this_way(tmp_path):
    """Intention: the whole safety of it. In an ordinary book a page nothing names still holds the OLD VERSIONS of
    weights - exactly what the kept-back book exists to keep - so this path must not see them at all."""
    ordinary, _kept = _kept_back_book(tmp_path)
    work = GivingBackRetired(ordinary, Measures(ordinary.home), lambda line: None)
    page = _retired(ordinary, "page-aa.g1.bin", b"old versions of weights; never to be lost")
    assert work.next(None) is None and page.exists()
    ordinary.close()


def test_the_turn_builds_the_work_for_the_kept_back_book(tmp_path):
    """Intention: it is wired into the turn, and what it did is in what the turn says."""
    from behemoth_eye.eye.held_small.upkeep import one_turn
    ordinary, kept = _kept_back_book(tmp_path)
    page = _retired(kept, "page-fe.g7.bin", b"an old copy, retired")
    said = one_turn(ordinary, say=lambda line: None)
    assert "pages_given_back" in said and said["pages_given_back"] == 1 and not page.exists()
    ordinary.close()
