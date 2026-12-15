# WARP3/projects/behemoth_eye/eye/made_of/tests/test_a_new_form_only_when_no_form_the_book_has_makes_the_array_smaller.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/made_of/tests/test_a_new_form_only_when_no_form_the_book_has_makes_the_array_smaller.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : eye/made_of/web_tags.py (WebBook - _choose, write, read); numpy.
#  Description:
#    BUILD_LOG 2960: an array took a form of its own cut whenever its own cut was cheaper than the book's forms,
#    which was nearly always, and a web tag's name carries its form - so two sounds cut at different places shared
#    no web tag (12 real clips: 6 cuts, 0.145 of a clip's web tags in another clip of its label). Now an array is
#    written in the cheapest form the book has while that is smaller than its raw data, and makes a new form only
#    when none is. Fails on the old code: the louder wave takes a form of its own and shares nothing.
#  User intention (Andrew, 2026-09-24): web tags "form new web forms only when needed and the rest are existing
#    web tags with alterations noted". (2026-12-14 23:01): "The tags and web tags are the tokens".
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[5]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from projects.behemoth_eye.eye.made_of import web_tags  # noqa: E402


def _wave(noise_bits: int, seed: int) -> np.ndarray:
    """Intention: the same slow wave in big steps, under fine noise `noise_bits` wide - so its own cheapest cut
    is at a different place for a different width of noise."""
    rng = np.random.default_rng(seed)
    steps = np.tile(np.array([0, 1, 2, 3, 2, 1], dtype=np.int64), 300) * 4096
    return (steps + rng.integers(0, 1 << noise_bits, steps.size)).astype(np.int16)


def _tags(book, written) -> set:
    """Intention: the names of the web tags an array was written with."""
    form = book.forms[written["form"]]
    return {form.name(ref) for ref in written["entries"] if ref >= 0}


def test_two_arrays_whose_own_cuts_differ_are_written_in_one_form_and_share_their_web_tags():
    """Intention: the second array's own cut is elsewhere, but the book's form makes it smaller than raw - so it
    is written in that form, with web tags the first one has, and both come back exactly."""
    alone_a, alone_b = web_tags.WebBook(), web_tags.WebBook()
    first_alone, second_alone = alone_a.write(_wave(11, 1)), alone_b.write(_wave(6, 2))
    assert first_alone["form"] != second_alone["form"], "each alone cuts at its own place"
    book = web_tags.WebBook()
    first, second = book.write(_wave(11, 1)), book.write(_wave(6, 2))
    assert second["form"] == first["form"] and len(book.forms) == 1
    assert _tags(book, first) & _tags(book, second)
    assert book.read(first).tobytes() == _wave(11, 1).tobytes()
    assert book.read(second).tobytes() == _wave(6, 2).tobytes()


def test_an_array_no_form_of_the_book_makes_smaller_gets_a_form_of_its_own():
    """Intention: where the book's only form would cost the array its raw size or more, the array's own cut
    makes a new form - a new form when it is needed - and it comes back exactly."""
    book = web_tags.WebBook()
    quiet = (np.tile(np.array([0, 1, 2, 3, 2, 1], dtype=np.int64), 300)).astype(np.int16)
    book.write(quiet)
    loud = np.random.default_rng(3).integers(-30000, 30000, 1800).astype(np.int16)
    had = dict(book.forms)
    whole = book._stretch(web_tags.layers.Whole(loud, kind_floor=True))
    assert all(book._price(whole, form.shift, form) >= book._raw_bits(whole) for form in had.values())
    written = book.write(loud)
    assert written["form"] not in had and len(book.forms) == len(had) + 1
    assert book.read(written).tobytes() == loud.tobytes()
