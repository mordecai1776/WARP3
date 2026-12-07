# WARP3/projects/behemoth_eye/eye/made_of/tests/test_a_form_is_called_dehydrated_only_when_it_is_smaller_than_the_raw_data.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/made_of/tests/test_a_form_is_called_dehydrated_only_when_it_is_smaller_than_the_raw_data.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/made_of/{web_tags,size_check}.py; warp2/work/side/web_tag_form.py (AsWebTags); numpy.
#  Description:
#    The size check (BUILD_LOG 2755): noise that nothing in the book fills is written LARGER than itself and is
#    refused by name, never handed to the Eye; data that comes back again and again is written smaller and
#    passes. On the old web_tag_form.py the noise went to the Eye as lessons - this test fails there.
#  User intention (Andrew, 2026-12-06 17:09): "Cut out anything that touched to malformed things you created. Then
#    we will work on actually dehydrated forms."
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[5]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from projects.behemoth_eye.eye.made_of import web_tags  # noqa: E402
from projects.behemoth_eye.eye.made_of.size_check import NotSmallerThanRaw, SizeCheck  # noqa: E402


def _noise() -> np.ndarray:
    """Intention: a picture of pure noise - nothing in it comes back, so no web tag can fill it."""
    return np.random.default_rng(7).integers(0, 256, size=(3, 32, 32), dtype=np.uint8)


def _repeats() -> np.ndarray:
    """Intention: a picture made of one small stripe over and over - most of it comes back."""
    stripe = np.asarray([0, 0, 64, 64, 128, 128, 255, 255], dtype=np.uint8)
    return np.tile(stripe, 3 * 64 * 8).reshape(3, 64, 64)


def test_noise_is_written_larger_than_itself_and_fails():
    """Intention: a form bigger than the raw data does not pass and is refused by name."""
    book = web_tags.WebBook()
    data = _noise()
    written = book.write(data)
    check = SizeCheck(data, written, book.forms[written["form"]])
    assert not check.smaller, check.said()
    with pytest.raises(NotSmallerThanRaw):
        check.require()


def test_data_that_comes_back_is_written_smaller_and_passes():
    """Intention: a form smaller than the raw data passes, its numbers said."""
    book = web_tags.WebBook()
    data = _repeats()
    written = book.write(data)
    check = SizeCheck(data, written, book.forms[written["form"]])
    said = check.require()
    assert said["smaller"] and said["ratio"] < 1.0, said


def test_no_clip_goes_to_the_eye_in_a_form_larger_than_itself(tmp_path):
    """Intention: the lessons the Eye is given come only from forms that passed; a refused clip is counted."""
    from warp2.work.side.web_tag_form import AsWebTags
    (tmp_path / "models" / "eye").mkdir(parents=True)
    form = AsWebTags(tmp_path)
    with pytest.raises(NotSmallerThanRaw):
        form.lessons(_noise())
    assert form.lessons(_repeats()), "a form that passed is given as lessons"
    said = form.keep()
    assert said["refused_not_smaller"] == 1, said
    assert said["form_to_raw"] is not None
