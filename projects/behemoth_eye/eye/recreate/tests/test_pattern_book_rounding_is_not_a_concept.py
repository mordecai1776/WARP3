# WARP3/projects/behemoth_eye/eye/recreate/tests/test_pattern_book_rounding_is_not_a_concept.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/recreate/tests/test_pattern_book_rounding_is_not_a_concept.py
#  Used by   : pytest, CHECK_FIXES.bat.
#  Uses      : recreate/pattern_book.py (loaded by its path, so no torch is needed), numpy.
#  Description:
#    (BUILD_LOG 2287) A pattern the book already holds fully must not become a new concept from rounding dust;
#    a pattern with a real new part still must. Fails on the old pattern_book.py (200 of 200 false concepts).
#    (BUILD_LOG 2289, Codex 634) The seeing bar named and checked on its own: a weak part no held concept holds,
#    laid on top of a much stronger held pattern, is a new concept when it is above ROUNDING of the whole pattern's
#    size, and not when it is below; an empty pattern is never a concept.
#  User intention (Andrew, 2026-11-26 15:31): "a way to get all of the smaller concepts in the image that we have
#    not labeled yet".
# ============================================================================
"""Rounding left after taking off held concepts is not a new concept."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent


def _book_class():
    """Intention: the PatternBook class, loaded straight from its file."""
    spec = importlib.util.spec_from_file_location("pattern_book_under_test", HERE.parent / "pattern_book.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.PatternBook


def _book(seed: int):
    """Intention: a book of "even" and three found concepts over a look of eight points."""
    rng = np.random.default_rng(seed)
    book = _book_class()()
    book.given("even", np.ones(8) / np.sqrt(8))
    for _ in range(3):
        book.add(rng.normal(size=8), [])
    return book, rng


def test_a_mix_of_held_concepts_makes_no_new_concept():
    """Intention: a pattern made only of held concepts adds nothing, at any strength."""
    made = 0
    for seed in range(200):
        book, rng = _book(seed)
        held = len(book)
        mix = (rng.normal(size=held) * 10.0 ** rng.integers(-3, 4)) @ book.patterns
        made += bool(book.add(mix, []))
    assert made == 0


def test_a_real_new_part_is_still_a_concept():
    """Intention: a pattern with a part no held concept holds still becomes a concept, even a weak one."""
    for seed in range(50):
        book, rng = _book(seed)
        fresh = book.new_part(rng.normal(size=8))
        assert book.add(1e-6 * fresh, []) != ""


def test_a_weak_new_part_on_a_strong_held_pattern_is_seen_above_the_bar():
    """Intention: Codex 634's case. A held pattern 1000 strong with a new part laid on top: a part a millionth
    of the whole (far above the bar, far below anything a picture shows) is a concept; a part a hundred times
    under the bar (ROUNDING of the whole size) is not. The bar is the one named in pattern_book.py."""
    spec = importlib.util.spec_from_file_location("pattern_book_bar", HERE.parent / "pattern_book.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for seed in range(50):
        book, rng = _book(seed)
        strong = 1000.0 * ((rng.normal(size=len(book))) @ book.patterns)
        weak = book.new_part(rng.normal(size=8))
        weak = weak / np.abs(weak).max()
        whole = float(np.linalg.norm(strong))
        held = len(book)
        assert book.add(strong + 1e-6 * whole * weak, []) != ""
        book, rng = _book(seed)
        assert book.add(strong + 1e-2 * module.ROUNDING * whole * weak, []) == ""
        assert len(book) == held


def test_an_empty_pattern_is_never_a_concept():
    """Intention: Grok 807's edge. A pattern of all noughts adds nothing, to an empty book or a held one."""
    assert _book_class()().add(np.zeros(8), []) == ""
    book, _ = _book(0)
    assert book.add(np.zeros(8), []) == ""
