# WARP3/warp2/house/tests/test_web_tag_lessons_read_a_kept_record.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/tests/test_web_tag_lessons_read_a_kept_record.py
#  Used by   : pytest (run_tests.py), CHECK_FIXES.bat.
#  Uses      : warp2/house/web_tag_lessons.py; warp2/tags/dehydrated/book.py;
#              warp2/equation_book/kept_files.py.
#  Description:
#    The house models' web-tag lessons read the small KG's record and pages
#    whether they are kept by function or not yet kept. Before this, a
#    done.json kept by function (it starts with the book's mark, not text)
#    stopped teach_house_tags with a UnicodeDecodeError (live, 2026-11-16
#    10:44 UTC, late_teach_house_tags_1794825869.txt).
#  User intention (Andrew, 2026-11-15 13:59): "The KG should be the
#    dehydrated tag one. All of its files should be stored through ...
#    compression by function. All of that needs to go into the models in
#    dehydrated forms when it's used." BUILD_LOG 1656c, 1696.
# ============================================================================
"""Web-tag lessons come the same from a record kept by function."""
from __future__ import annotations

import json

from warp2.equation_book import kept_files
from warp2.house.web_tag_lessons import WebTagLessons
from warp2.tags.dehydrated.book import Book


def _small_form(state):
    """Intention: one page of the small form with two web tags, and its record, written plain."""
    home = state / "store" / "tags" / "dehydrated" / "web_tagged"
    home.mkdir(parents=True)
    book = Book()
    form = book.form(json.dumps([["s", ["attr", "status"]], "assert", 0]))
    book.web_tag(form, ((0, book.signature("part_1")),))
    book.web_tag(form, ())
    book.write_page(home / "book-0001.json")
    (home / "done.json").write_text(json.dumps({"tags-0001.jsonl": {"page": "book-0001.json"}}), encoding="utf-8")
    return home


def test_lessons_are_the_same_from_a_record_kept_by_function(tmp_path, monkeypatch):
    """Intention: done.json and the page kept by function give the same lessons as the plain files."""
    monkeypatch.setattr(WebTagLessons, "_alteration_lessons", lambda self, name, first, last: [])
    state = tmp_path / "state"
    home = _small_form(state)
    plain = WebTagLessons(state).lessons()
    assert len(plain) == 4 and any("part_1" in one["answer"] for one in plain)
    for name in ("done.json", "book-0001.json"):
        kept_files.write(home / name, (home / name).read_bytes())
        assert kept_files.is_kept((home / name).read_bytes())
    assert WebTagLessons(state).lessons() == plain
