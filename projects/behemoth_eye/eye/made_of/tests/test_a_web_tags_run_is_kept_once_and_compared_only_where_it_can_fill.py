# WARP3/projects/behemoth_eye/eye/made_of/tests/test_a_web_tags_run_is_kept_once_and_compared_only_where_it_can_fill.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/made_of/tests/test_a_web_tags_run_is_kept_once_and_compared_only_where_it_can_fill.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/made_of/web_tags.py (Form, WebBook); archive/2026-12-05_web_tag_runs_once_and_checked_cheap
#              (the writing before 2692, to show the same entries); numpy; (stdlib) importlib.
#  Description:
#    BUILD_LOG 2692. A web tag's run is kept once - the array a web tag stands for is read from the very bytes the
#    book finds it by, not a second copy. Writing an array compares a place whole only against the web tags whose
#    length fits and whose last value is there: a book with 500 lengths at one start compares each place once, not
#    500 times. And the entries written are the very ones the writing before 2692 wrote.
#  User intention (Andrew, 2026-12-03 18:04): "is there a web tag equilvent" - "Then get that in there".
#    His standing job: a picture step should take minutes; if it slows, find out why.
# ============================================================================
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[5]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from projects.behemoth_eye.eye.made_of import web_tags  # noqa: E402

BEFORE = ROOT / "archive" / "2026-12-05_web_tag_runs_once_and_checked_cheap" / "web_tags.py"


def _before():
    """Intention: the web-tag writing as it was before 2692, read from its archived copy."""
    spec = importlib.util.spec_from_file_location("projects.behemoth_eye.eye.made_of.web_tags_before_2692", BEFORE)
    module = importlib.util.module_from_spec(spec)
    module.__package__ = "projects.behemoth_eye.eye.made_of"
    spec.loader.exec_module(module)
    return module


def _many_lengths(module):
    """Intention: a form with 500 web tags that all start 7, 8 - one of every length from 2 to 501."""
    form = module.Form("uint64", 0)
    ref = module._ref_of_value
    tag = form.add(ref(7), ref(8))
    for value in range(500):
        tag = form.add(tag, ref(1000 + value))
    return form


def test_a_web_tags_run_is_read_from_the_bytes_it_is_found_by():
    """Intention: no second copy of a run - each web tag's array is a view on its own key in the book."""
    form = _many_lengths(web_tags)
    keys = {number: said for said, number in form._number_of.items()}
    for number, run in enumerate(form.flat):
        assert run.base is keys[number]
        assert not run.flags.writeable


def test_a_place_is_compared_whole_only_where_a_web_tag_can_fill_it():
    """Intention: 5,000 places that each start 7, 8 under 500 lengths - one whole comparison a place, not 500."""
    form = _many_lengths(web_tags)
    coarse = np.array([7, 8, 9, 9] * 5000, dtype=np.uint64)
    entries = form.written(coarse)
    assert form.compared == 5000
    assert form.read(entries).tolist() == coarse.tolist()


def test_the_entries_are_the_ones_written_before():
    """Intention: the same arrays written against the same book give the very entries the old writing gave."""
    old = _before()
    rng = np.random.default_rng(5)
    arrays = [(np.tile(np.array([0, 1, 2, 3, 2, 1], dtype=np.int64), 200) * 256
               + rng.integers(0, 256, 1200)).astype(np.int16) for _ in range(4)]
    arrays.append(rng.integers(0, 4, (3, 20, 20)).astype(np.uint8))
    new_book, old_book = web_tags.WebBook(), old.WebBook()
    for array in arrays:
        new, was = new_book.write(array), old_book.write(array)
        assert new["entries"] == was["entries"] and new["form"] == was["form"]
        assert np.array_equal(new_book.read(new), array)
    for coarse in (np.array([7, 8, 9, 9, 7, 8] + list(range(1000, 1300)) + [7, 8], dtype=np.uint64),):
        assert _many_lengths(web_tags).written(coarse) == _many_lengths(old).written(coarse)


def test_a_kept_book_opened_again_writes_the_same():
    """Intention: a book restored from what was kept finds its web tags by the same last values."""
    book = web_tags.WebBook()
    array = (np.tile(np.arange(40, dtype=np.int64), 30) * 64).astype(np.int16)
    first = book.write(array)
    again = web_tags.WebBook.restore(book.kept()).write(array)
    assert again["entries"] == first["entries"]
