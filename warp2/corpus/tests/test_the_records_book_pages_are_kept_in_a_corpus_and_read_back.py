# WARP3/warp2/corpus/tests/test_the_records_book_pages_are_kept_in_a_corpus_and_read_back.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/corpus/tests/
#              test_the_records_book_pages_are_kept_in_a_corpus_and_read_back.py
#  Used by   : pytest.
#  Uses      : warp2/corpus/convert/kg_book.py; warp2/tags/dehydrated/book.py.
#  Description:
#    THE RECORD'S BOOK PAGES IN A CORPUS. A page's three files are kept as
#    things in parts of their own, each read back from its part as the very
#    same bytes. A page is then read from the corpus when its own file is not
#    there, and the book it builds is the same book. A page whose corpus form
#    would be no smaller than the file is left in its own form. Nothing is
#    freed by the keeping itself.
#  User intention (Andrew, 2026-11-13 21:03): "hide higher forms in each
#    things corpus of tags"; 2026-11-15 13:59: "All of its files should be
#    stored through ... compression by function". BUILD_LOG 2418.
# ============================================================================
"""The record's book pages kept in a corpus of their own, and read back from it."""
from pathlib import Path

from warp2.corpus.convert.kg_book import (BESIDE, book_parts, free_book_pages, keep_book_pages, page_bytes,
                                          waiting)
from warp2.tags.dehydrated.book import Book


def _page(folder: Path, number: int = 1, how_many: int = 400) -> tuple:
    """Intention: one page of a record's book on disk - signatures, forms and web tags enough to be worth keeping;
    the book it was written from and the three files' bytes."""
    folder.mkdir(parents=True, exist_ok=True)
    book = Book()
    for at in range(how_many):
        book.signature(f"warp2/part_{at % 37}.py says status is built {at}")
    for at in range(6):
        book.form(f'[["j","tags"],["s",{at}]]')
    for at in range(20):
        book.web_tag(at % 6, ((0, at % 11),))
    path = folder / f"book-{number:04d}.json"
    book.write_page(path)
    held = {}
    for end in BESIDE:
        beside = path.with_suffix(end)
        if beside.is_file():
            held[beside.name] = beside.read_bytes()
    return book, held


def test_every_page_file_is_kept_as_its_own_part_and_reads_back_the_same(tmp_path):
    folder = tmp_path / "web_tagged"
    _book, held = _page(folder)
    assert sorted(waiting(folder)) == sorted(held)                   # all three waiting, none held yet
    said = keep_book_pages(folder, say=lambda _line: None)
    parts = book_parts(folder)
    kept = [name for name in held if parts.holds(name)]
    assert said["files"] == len(kept) and kept                       # what it says it kept, it holds
    for name in kept:
        assert bytes(parts.read(name)) == held[name]                 # the very same bytes back
    assert said["bytes_now"] < said["bytes_were"]                    # smaller than the files as they stood
    assert waiting(folder) == [name for name in waiting(folder) if name not in kept]
    for name in held:                                                # nothing is freed by the keeping
        assert (folder / name).is_file()


def test_a_page_is_read_from_the_corpus_when_its_own_file_is_not_there(tmp_path):
    folder = tmp_path / "web_tagged"
    book, held = _page(folder)
    keep_book_pages(folder, say=lambda _line: None)
    parts = book_parts(folder)
    kept = [name for name in held if parts.holds(name)]
    aside = tmp_path / "aside"
    aside.mkdir()
    for name in kept:
        (folder / name).replace(aside / name)                        # the page's own file is away
    for name in kept:
        assert page_bytes(folder, name) == held[name]                # the same bytes, from the corpus
    if "book-0001.json" in kept:
        again = Book(reading=True)
        again.read_page(folder / "book-0001.json")                   # the page read with its file gone
        assert again.signatures == book.signatures and again.forms == book.forms
        assert again.web_tags == book.web_tags


def test_a_page_whose_corpus_form_is_no_smaller_stays_in_its_own_form(tmp_path):
    folder = tmp_path / "web_tagged"
    folder.mkdir(parents=True)
    # Intention: a page as small as it can be - a corpus part's own head and tables cost more than it holds.
    (folder / "book-0002.json").write_bytes(b'{"signatures_from":0,"signatures":0,"forms_from":0,"forms":[]}')
    said = keep_book_pages(folder, say=lambda _line: None)
    assert said["files"] == 0 and said["left_as_they_are"] == ["book-0002.json"]
    assert not book_parts(folder).holds("book-0002.json")
    assert (folder / "book-0002.json").is_file()


# Intention (BUILD_LOG 2474, 2418's named next build): 2418 proved the smaller form on the real record - 420 page
# files, 45,039,274 -> 29,583,392 bytes - and freed nothing, so the 45 MB stayed on disk. These hold the freeing:
# a FINISHED page's file goes only when the corpus gives back its very bytes, and one that differs stays.

def _record(folder: Path, pages: list) -> None:
    """Intention: the record's done.json saying which pages are finished - what free_book_pages goes by."""
    from warp2.record.kept_file import write_kept
    write_kept(folder / "done.json",
               {f"facts-{at:04d}.jsonl": {"page": name, "small": f"entries-{at:04d}.bin", "entries": 1}
                for at, name in enumerate(pages, start=1)})


def test_a_finished_page_s_files_are_freed_once_the_corpus_gives_back_the_same_bytes(tmp_path):
    folder = tmp_path / "web_tagged"
    _book, held = _page(folder)
    _record(folder, ["book-0001.json"])
    keep_book_pages(folder, say=lambda _line: None)
    parts = book_parts(folder)
    kept = [name for name in held if parts.holds(name)]
    assert kept                                                      # something is in the corpus to free
    said = free_book_pages(folder, say=lambda _line: None, allowed=True)
    assert said["freed"] == len(kept) and said["bytes"] > 0 and not said["why"]
    for name in kept:
        assert not (folder / name).is_file()                         # the file is gone
        assert page_bytes(folder, name) == held[name]                # and the bytes are still had, from the corpus
    for name in held:                                                # one the corpus never held keeps its own file
        if name not in kept:
            assert (folder / name).is_file()


def test_a_page_the_corpus_does_not_give_back_the_same_stays(tmp_path):
    folder = tmp_path / "web_tagged"
    _book, held = _page(folder)
    _record(folder, ["book-0001.json"])
    keep_book_pages(folder, say=lambda _line: None)
    parts = book_parts(folder)
    kept = [name for name in held if parts.holds(name)]
    (folder / kept[0]).write_bytes(held[kept[0]] + b"one byte more")  # the file is no longer what the corpus holds
    said = free_book_pages(folder, say=lambda _line: None, allowed=True)
    assert (folder / kept[0]).is_file() and kept[0] in said["why"]
    assert said["freed"] == len(kept) - 1


def test_a_page_whose_segment_is_not_done_is_left_alone(tmp_path):
    """Intention: a page is written once, when its segment is done; one the record does not call finished is never
    taken, so freeing can never take a file a writer still has to fill."""
    folder = tmp_path / "web_tagged"
    _book, held = _page(folder)
    _record(folder, [])                                              # nothing finished
    keep_book_pages(folder, say=lambda _line: None)
    said = free_book_pages(folder, say=lambda _line: None, allowed=True)
    assert said["freed"] == 0
    for name in held:
        assert (folder / name).is_file()


def test_the_freeing_stops_when_its_time_is_up_and_says_what_is_left(tmp_path):
    import time
    folder = tmp_path / "web_tagged"
    _book, held = _page(folder)
    _record(folder, ["book-0001.json"])
    keep_book_pages(folder, say=lambda _line: None)
    parts = book_parts(folder)
    kept = [name for name in held if parts.holds(name)]
    said = free_book_pages(folder, say=lambda _line: None, until=time.monotonic() - 1.0, allowed=True)
    assert said["freed"] == 0 and said["left"] == len(kept)
    for name in held:
        assert (folder / name).is_file()


def test_nothing_is_freed_without_his_word_but_what_could_be_is_measured(tmp_path):
    """Intention (BUILD_LOG 2474): freeing is PERMANENT - the file is gone and only the corpus has it. So the warp
    counts and measures what it has PROVED it could free and frees nothing until the word is there."""
    from warp2.corpus.convert.kg_book import SAY_SO, said_so
    folder = tmp_path / "web_tagged"
    _book, held = _page(folder)
    _record(folder, ["book-0001.json"])
    keep_book_pages(folder, say=lambda _line: None)
    parts = book_parts(folder)
    kept = [name for name in held if parts.holds(name)]
    assert not said_so(folder)
    said = free_book_pages(folder, say=lambda _line: None)           # no word: nothing goes
    assert said["freed"] == 0 and said["bytes"] == 0 and said["allowed"] is False
    assert said["would_free"] == len(kept) and said["would_free_bytes"] > 0
    for name in held:
        assert (folder / name).is_file()
    (folder / SAY_SO).write_text("yes", encoding="utf-8")            # his word
    assert said_so(folder)
    then = free_book_pages(folder, say=lambda _line: None)
    assert then["allowed"] is True and then["freed"] == len(kept)
    for name in kept:
        assert not (folder / name).is_file() and page_bytes(folder, name) == held[name]
