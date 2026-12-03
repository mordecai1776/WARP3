# WARP3/projects/behemoth_eye/eye/recreate/tests/test_a_restored_book_leaves_a_mark.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/recreate/tests/test_a_restored_book_leaves_a_mark.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/recreate/pattern_book.py (PatternBook, STAMP, UnstampedBook); numpy.
#  Description:
#    A kept book carries the stamp and comes back with a "taken" mark; a book without the stamp is refused when
#    nobody is named, and the refusal leaves its own mark first; named, it is taken and the mark says who asked.
#    The marks are in a kept file, so they outlive anything said on the screen. BUILD_LOG 2314 (Grok 811, Muse 2528).
#  User intention (Andrew, 2026-11-26 15:31): "a way to get all of the smaller concepts in the image that we have
#    not labeled yet".
# ============================================================================
"""A restored book is stamped or refused, and every restore leaves a kept mark."""
import json

import numpy as np
import pytest

from behemoth_eye.eye.recreate.pattern_book import STAMP, PatternBook, UnstampedBook


def _book() -> PatternBook:
    """Intention: a book holding one found concept."""
    book = PatternBook()
    book.add(np.array([1.0, 0.0, 0.0, 0.0]), ["a picture"])
    return book


def test_a_kept_book_is_stamped_and_its_restore_is_marked(tmp_path):
    kept, marks = _book().kept(), tmp_path / "restores.json"
    assert kept["stamp"] == STAMP
    back = PatternBook.restore(kept, source=tmp_path / "book.pt", marks=marks)
    assert back.names == ["found 1"]
    lines = json.loads(marks.read_text(encoding="utf-8"))
    assert [(m["stamped"], m["outcome"]) for m in lines] == [(True, "taken")]


def test_an_unstamped_book_is_refused_with_a_mark_unless_someone_is_named(tmp_path):
    kept, marks = _book().kept(), tmp_path / "restores.json"
    kept.pop("stamp")
    with pytest.raises(UnstampedBook):
        PatternBook.restore(kept, source=tmp_path / "book.pt", marks=marks)
    back = PatternBook.restore(kept, source=tmp_path / "book.pt", asked_by="Andrew", marks=marks)
    assert len(back) == 1
    lines = json.loads(marks.read_text(encoding="utf-8"))
    assert [(m["stamped"], m["asked_by"], m["outcome"]) for m in lines] == [(False, "", "refused"),
                                                                           (False, "Andrew", "taken")]
