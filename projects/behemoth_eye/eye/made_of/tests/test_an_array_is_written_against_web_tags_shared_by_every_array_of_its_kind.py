# WARP3/projects/behemoth_eye/eye/made_of/tests/test_an_array_is_written_against_web_tags_shared_by_every_array_of_its_kind.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/made_of/tests/test_an_array_is_written_against_web_tags_shared_by_every_array_of_its_kind.py
#  Used by   : pytest; bench/vm_tests.py; CHECK_FIXES.bat.
#  Uses      : eye/made_of/web_tags.py (WebBook); eye/heads/tag_tokens.py (the web head's own reader - no torch); numpy.
#  Description:
#    Arrays of every kind of number and shape, written one after another against one book, each come back
#    exactly. A second array with the same coarse shape under different noise is filled by the web tags the first
#    one made, in the same form, with no new form and no new web tag. A web tag is made only when a piece comes
#    back: an array where nothing comes back makes none. The book kept and opened again reads what was written
#    and writes the same entries. Every web tag is a formed tag of two parts the web head's reader takes, with
#    its parts before it.
#  User intention (Andrew, 2026-12-03 18:04): "is there a web tag equilvent" - "Then get that in there".
# ============================================================================
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[5]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from projects.behemoth_eye.eye.made_of import web_tags  # noqa: E402

KINDS = (np.int8, np.uint8, np.int16, np.int64, np.uint64, np.float32, np.float64)
SHAPES = ((200,), (2, 90), (3, 8, 8))


def _shape_under_noise(seed: int) -> np.ndarray:
    """Intention: the same slow wave in big steps every time, under fine noise that differs by seed."""
    rng = np.random.default_rng(seed)
    steps = np.tile(np.array([0, 1, 2, 3, 2, 1], dtype=np.int64), 300) * 256
    return (steps + rng.integers(0, 256, steps.size)).astype(np.int16)


def test_every_kind_and_shape_written_against_one_book_comes_back_exactly():
    """Intention: nothing is lost, whatever was written to the book before."""
    book = web_tags.WebBook()
    kept = []
    for kind in KINDS:
        for shape in SHAPES:
            data = np.random.default_rng(len(shape)).normal(0.0, 40.0, shape).astype(kind)
            kept.append((data, book.write(data)))
    for data, written in kept:
        back = book.read(written)
        assert back.dtype == data.dtype and back.shape == data.shape and back.tobytes() == data.tobytes()


def test_a_second_array_of_the_same_shape_is_filled_by_the_first_ones_web_tags():
    """Intention: the same piece is the same web tag in every array of the kind - the second array needs no new
    form and no new web tag, and the book had filled nearly all of it before it was read."""
    book = web_tags.WebBook()
    first = book.write(_shape_under_noise(1))
    second = book.write(_shape_under_noise(2))
    assert first["filled_before"] == 0.0 and first["new_web_tags"] > 0
    assert second["form"] == first["form"] and len(book.forms) == 1
    assert second["new_web_tags"] == 0 and second["filled_before"] > 0.99, second["filled_before"]   # fault: ok the same wave again is all known
    assert second["entries"] == first["entries"], "the same coarse shape is the same web tags"
    assert not np.array_equal(second["rest"], first["rest"]), "each one's own noise is its own alterations"
    assert book.read(second).tobytes() == _shape_under_noise(2).tobytes()


def test_a_web_tag_is_made_only_when_a_piece_comes_back():
    """Intention: only when needed - in a few values that are all different nothing comes back, so no web tag is
    made and every entry is the value itself."""
    book = web_tags.WebBook()
    climb = np.array([-30000, -9000, 12, 7000, 31000], dtype=np.int16)
    written = book.write(climb)
    assert written["new_web_tags"] == 0 and all(ref < 0 for ref in written["entries"])
    assert book.read(written).tobytes() == climb.tobytes()


def test_the_book_kept_and_opened_again_reads_and_writes_the_same():
    """Intention: the book is plain numbers that can be kept beside the Eye; opened again, every web tag has the
    number it had."""
    book = web_tags.WebBook()
    data = _shape_under_noise(3)
    written = book.write(data)
    again = web_tags.WebBook.restore(json.loads(json.dumps(book.kept())))
    assert again.read(written).tobytes() == data.tobytes()
    assert again.write(_shape_under_noise(4))["entries"] == written["entries"]


def test_every_web_tag_is_a_formed_tag_of_two_parts_the_web_head_reads():
    """Intention: the web tags go through the warp's door as tags, each part taught before what holds it."""
    from projects.behemoth_eye.eye.heads.tag_tokens import token_of
    book = web_tags.WebBook()
    lessons = book.lessons(book.write(_shape_under_noise(5)))
    assert lessons
    seen = set()
    for tag in lessons:
        assert tag["made_of"] == "web tag" and len(tag["holds"]) == 2
        for held in tag["holds"]:
            assert held["name"] in seen or held["name"].startswith("<ly:"), "a part is a value or a web tag made before"
        seen.add(tag["name"])
        token = token_of(tag)
        assert token.name == tag["name"] and len(token.holds) == 2
