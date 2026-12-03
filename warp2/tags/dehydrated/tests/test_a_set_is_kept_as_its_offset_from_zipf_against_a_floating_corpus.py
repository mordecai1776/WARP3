# WARP3/warp2/tags/dehydrated/tests/test_a_set_is_kept_as_its_offset_from_zipf_against_a_floating_corpus.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/dehydrated/tests/test_a_set_is_kept_as_its_offset_from_zipf_against_a_floating_corpus.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/tags/dehydrated/floating.py (Corpus, kept, back, medians_of, shares, BANDS, STEP).
#  Description:
#    A set of whole numbers is kept as the shortest codes for its numbers' places in a corpus that floats, priced
#    by the set's own offset from Zipf's law. Every set reads back exactly. A set keeps only the numbers the
#    corpus has not met, so nothing about a place is written again when the corpus moves. The form is smaller than
#    the numbers written plainly on data shaped like the warp's own. A form that would not read back is refused,
#    and making a form leaves the corpus as it was.
#  User intention (Andrew, 2026-11-28 18:02): "the corpus should float and the web tags should be stored to a
#    ratio of the sets offset form ziffs law"; 18:03: "just for dehydration". BUILD_LOG 2394.
# ============================================================================
"""A set kept against a floating corpus by its own offset from Zipf's law, and read back exactly."""
from __future__ import annotations

import random

import numpy as np
import pytest

from warp2.tags.dehydrated import floating
from warp2.tags.dehydrated.floating import BANDS, Corpus, back, kept, medians_of, shares


def _like_the_warps(seed: int, how_many: int = 4000) -> list:
    """Intention: numbers shaped as the KG's own are - a few stand very often, a long tail stands once."""
    rng = random.Random(seed)
    return [int(rng.paretovariate(1.2)) for _ in range(how_many)]


def test_a_set_reads_back_exactly_and_is_smaller_than_the_numbers_written_plainly():
    numbers = _like_the_warps(1)
    corpus = Corpus()
    form = kept(corpus, numbers)
    assert back(corpus, form)[0] == numbers
    plain = bytearray()
    floating._numbers(numbers, plain)
    assert len(form) < len(plain)


def test_a_later_set_keeps_only_what_the_corpus_has_not_met():
    first, second = _like_the_warps(1), _like_the_warps(1)[:2000] + _like_the_warps(2)[:500]
    corpus = Corpus()
    kept(corpus, first)
    corpus.moved_on(first)
    form = kept(corpus, second)
    got, new = back(corpus, form)
    assert got == second
    assert new and all(number not in corpus.counts for number in new)
    assert set(new) == {number for number in second if number not in corpus.counts}


def test_the_corpus_floats_and_a_place_is_never_written_again():
    sets = [_like_the_warps(seed) for seed in (1, 2, 3)]
    corpus, forms = Corpus(), []
    for numbers in sets:
        forms.append(kept(corpus, numbers))
        corpus.moved_on(numbers)
    # Intention: reading again walks the corpus forward the same way, so each form reads back as it went in.
    reading = Corpus()
    for numbers, form in zip(sets, forms):
        assert back(reading, form)[0] == numbers
        reading.moved_on(numbers)
    assert reading.counts == corpus.counts


def test_making_a_form_leaves_the_corpus_as_it_was():
    numbers = _like_the_warps(1)
    corpus = Corpus()
    kept(corpus, numbers)
    assert corpus.counts == {} and corpus.order() == []
    corpus.moved_on(numbers)
    assert sum(corpus.counts.values()) == len(numbers)


def test_a_set_that_would_not_read_back_the_same_is_refused(monkeypatch):
    numbers = _like_the_warps(1)
    monkeypatch.setattr(floating, "back", lambda corpus, form: ([0], []))
    with pytest.raises(ValueError):
        kept(Corpus(), numbers)


def test_the_offset_is_a_median_a_band_and_bands_cut_each_doubling():
    counts = np.asarray([64, 32, 16, 8, 4, 2, 1, 1], dtype=np.int64)
    medians = medians_of(counts)
    assert len(medians) == len(medians_of(counts))
    r = np.arange(1, counts.size + 1, dtype=np.float64)
    assert len(medians) == int(np.floor(np.log2(r[-1]) * BANDS)) + 1
    curve = shares(counts.size, medians)
    assert abs(float(curve.sum()) - 1.0) < 1e-12 and curve[0] > curve[-1]


def test_one_number_and_an_empty_set_hold():
    corpus = Corpus()
    form = kept(corpus, [7])
    assert back(corpus, form) == ([7], [7])
    assert kept(Corpus({1: 1}), []) and back(Corpus({1: 1}), kept(Corpus({1: 1}), []))[0] == []
