# WARP3/warp2/store/small_kg/tests/test_the_kg_opens_when_book_page_files_are_freed.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/small_kg/tests/
#              test_the_kg_opens_when_book_page_files_are_freed.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/store/small_kg/{names,book_tables}.py;
#              warp2/corpus/convert/kg_book.py; warp2/tags/dehydrated/book.py.
#  Description:
#    THE SMALL KG OPENS AND READS WHEN THE BOOK'S PAGE FILES ARE FREED. Once
#    a page's own files are taken out (BUILD_LOG 2474) only the pages' corpus
#    holds them. The small KG's book pages (its numbers, its signatures' text,
#    its web tags) must read the same from the corpus as from the files; on
#    2026-12-01 05:44Z they did not, and the warp could not start (2478).
#  User intention (Andrew, 2026-11-30, in chat): "free the page files".
# ============================================================================
"""The small KG reads the record's book from the pages' corpus once its page files are freed."""
import json
from pathlib import Path

from warp2.corpus.convert.kg_book import BESIDE, book_parts, keep_book_pages
from warp2.store.small_kg import book_tables
from warp2.store.small_kg.names import BookPages, book_bytes
from warp2.tags.dehydrated.book import Book


def _record(folder: Path) -> tuple:
    """Intention: a record of one finished page - its book, the page files' bytes, the record's done.json."""
    folder.mkdir(parents=True, exist_ok=True)
    book = Book()
    for at in range(400):
        book.signature(f"warp2/part_{at % 37}.py says status is built {at}")
    for at in range(6):
        book.form(f'[["j","tags"],["s",{at}]]')
    for at in range(20):
        book.web_tag(at % 6, ((0, at % 11),))
    path = folder / "book-0001.json"
    book.write_page(path)
    (folder / "done.json").write_text(json.dumps({"seg-0001": {"page": path.name}}), encoding="utf-8")
    held = {path.with_suffix(end).name: path.with_suffix(end).read_bytes()
            for end in BESIDE if path.with_suffix(end).is_file()}
    return book, held


def _free(folder: Path, held: dict, tmp_path: Path) -> list:
    """Intention: the page files the corpus holds taken out of the record's folder, as freeing does."""
    keep_book_pages(folder, say=lambda _line: None)
    parts, aside = book_parts(folder), tmp_path / "aside"
    aside.mkdir()
    freed = [name for name in held if parts.holds(name)]
    for name in freed:
        (folder / name).replace(aside / name)
    return freed


def test_the_books_pages_read_the_same_once_their_files_are_freed(tmp_path):
    folder = tmp_path / "web_tagged"
    book, held = _record(folder)
    before = BookPages(folder)
    words_before = before.read_from(0, 0, before.counts[0])
    tags_before = book_tables.web_tags_of(before)
    freed = _free(folder, held, tmp_path)
    assert "book-0001.json" in freed and "book-0001.signatures" in freed   # the case that stopped the warp
    after = BookPages(folder)                                             # opens with the page files gone
    assert (after.starts, after.counts, after.pieces) == (before.starts, before.counts, before.pieces)
    assert after.read_from(0, 0, after.counts[0]) == words_before == list(book.signatures)
    tags_after = book_tables.web_tags_of(after)
    for key, value in tags_before.items():
        assert list(tags_after[key]) == list(value)


def test_a_freed_page_file_reads_its_very_bytes_and_other_files_are_untouched(tmp_path):
    folder = tmp_path / "web_tagged"
    _book, held = _record(folder)
    freed = _free(folder, held, tmp_path)
    for name in freed:
        assert book_bytes(folder / name) == held[name]
    other = folder / "names.json"
    other.write_bytes(b'{"signatures": 3}')
    assert book_bytes(other) == b'{"signatures": 3}'                      # not a book page: read as it stands
