# WARP3/projects/behemoth_eye/eye/made_of/tests/test_the_smaller_things_are_chosen_smallest_first.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/made_of/tests/test_the_smaller_things_are_chosen_smallest_first.py
#  Used by   : pytest; bench/vm_tests.py; CHECK_FIXES.bat.
#  Uses      : eye/made_of/build_up.py (telling, concept_name), eye/made_of/web_tags.py (WebBook),
#              eye/made_of/spread.py; numpy.
#  Description:
#    The smaller things chosen from a lesson are web tags that are in some windows and not in others; the ones
#    already known come first; there are the whole root of them; they are given smallest first, each with the
#    windows it is in. A lesson where every web tag is everywhere has nothing to tell apart and chooses none.
#    A web tag's concept has the web tag's own name, the same in every clip.
#  User intention (Andrew, 2026-12-03 19:23): "does it still break concepts down into smaller ones and train up
#    to said concept" - "Then get it done".
# ============================================================================
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[5]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from projects.behemoth_eye.eye.made_of import build_up, spread, web_tags  # noqa: E402


def _two_halves() -> np.ndarray:
    """Intention: a sound whose first half is one wave and whose second half is another - so its windows differ."""
    low = np.tile(np.array([0, 1, 2, 3, 2, 1], dtype=np.int64), 300) * 256
    high = np.tile(np.array([9, 4, 9, 6], dtype=np.int64), 450) * 256
    noise = np.random.default_rng(0).integers(0, 256, low.size + high.size)
    return (np.concatenate([low, high]) + noise).astype(np.int16)


def _lesson():
    """Intention: the sound written against a book, and its lesson's windows as the book's own numbers."""
    book = web_tags.WebBook()
    written = book.write(_two_halves())
    return book.forms[written["form"]], spread.spread(spread.windows(written["entries"]))


def test_the_chosen_are_in_some_windows_and_not_others_root_many_and_smallest_first():
    """Intention: something to tell apart, no count set, and bottom up."""
    form, windows = _lesson()
    chosen = build_up.telling(form, windows)
    assert chosen
    for ref, present in chosen:
        assert ref >= 0 and len(present) == len(windows) and any(present) and not all(present)
        assert present == [ref in window for window in windows]
    sizes = [int(form.flat[ref].size) for ref, _present in chosen]
    assert sizes == sorted(sizes), "smallest first"
    both = {ref for window in windows for ref in window if ref >= 0
            and 0 < sum(ref in other for other in windows) < len(windows)}
    assert len(chosen) == max(1, math.isqrt(len(both)))


def test_a_web_tag_the_eye_already_knows_is_chosen_first():
    """Intention: the pieces that come back across clips are taught again, before new ones are added."""
    form, windows = _lesson()
    first = {ref for ref, _present in build_up.telling(form, windows)}
    both = [ref for window in windows for ref in window if ref >= 0
            and 0 < sum(ref in other for other in windows) < len(windows)]
    other = next(ref for ref in both if ref not in first)
    assert other in {ref for ref, _present in build_up.telling(form, windows, known=[other])}


def test_nothing_is_chosen_when_every_window_holds_the_same():
    """Intention: with nothing to tell apart there is no lesson to make."""
    form, windows = _lesson()
    assert build_up.telling(form, [windows[0], windows[0]]) == []
    assert build_up.telling(form, []) == []


def test_a_web_tags_concept_has_the_web_tags_own_name():
    """Intention: the same piece is the same concept in every clip."""
    form, windows = _lesson()
    ref = next(ref for ref in windows[0] if ref >= 0)
    assert build_up.concept_name(form, ref) == f"web tag: {form.name(ref)}"
