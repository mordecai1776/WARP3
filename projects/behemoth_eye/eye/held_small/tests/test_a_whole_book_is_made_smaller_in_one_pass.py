# WARP3/projects/behemoth_eye/eye/held_small/tests/test_a_whole_book_is_made_smaller_in_one_pass.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/tests/test_a_whole_book_is_made_smaller_in_one_pass.py
#  Used by   : CHECK_FIXES.bat; pytest.
#  Uses      : eye/held_small/{book,smaller_pass,rewrite}.py; numpy; Pillow; pytest.
#  Description:
#    BUILD_LOG 2252: the pictures' book gone over once - every PNG kept whole made into form 6 in helper processes,
#    each byte's pages written again once with those forms in place, every tensor read back the same, the pages
#    left behind let go, and a tensor the form cannot make smaller kept as it is.
#  User intention (Andrew, 2026-11-25 17:57: "Yes" - the pictures and the house models made smaller next).
# ============================================================================
"""A whole book made smaller in one pass, byte by byte of its pages."""
from __future__ import annotations

import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[5]))
sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

import numpy as np
from PIL import Image

from behemoth_eye.eye.held_small.book import TensorBook
from behemoth_eye.eye.held_small.rewrite import rewrite_byte
from behemoth_eye.eye.held_small.smaller_pass import SmallerPass
from behemoth_eye.eye.held_small.upkeep import RETIRED


def _png(seed: int) -> bytes:
    """Intention: a small real PNG with smooth pixels - what the picture form keeps smaller."""
    y, x = np.mgrid[0:48, 0:64]
    pixels = np.stack([(x * 3 + seed) % 256, (y * 5) % 256, ((x + y) * 2) % 256], axis=-1).astype(np.uint8)
    out = io.BytesIO()
    Image.fromarray(pixels).save(out, "PNG", compress_level=1)
    return out.getvalue()


def test_the_pictures_are_made_smaller_and_every_tensor_reads_back_the_same(tmp_path):
    book = TensorBook(tmp_path / "book")
    held = {}
    for k in range(12):
        raw = _png(k)
        place = book.place(np.frombuffer(raw, dtype=np.uint8))
        book.hold([place[0]])
        held[bytes(place[0])] = raw
    other = np.random.default_rng(3).integers(0, 256, 5000, dtype=np.uint8)   # not a picture: kept as it is
    other_place = book.place(other)
    book.hold([other_place[0]])
    before = sum(len(v) for v in held.values())
    said = SmallerPass(book, "pictures", say=lambda line: None).run()
    assert said["smaller"] > 0 and said["bytes_after"] < said["bytes_before"]
    with book.one_at_a_time:
        forms = {bytes(r[0]): int(r[1]) for r in book.index.execute("SELECT tag, form FROM tensor")}
        kept = int(book.index.execute("SELECT SUM(bytes) FROM tensor WHERE form = 6").fetchone()[0] or 0)
    assert any(forms[t] == 6 for t in held) and forms[bytes(other_place[0])] == 0
    assert kept < before
    for tag, raw in held.items():
        assert np.asarray(book.get(tag)).tobytes() == raw
    assert np.array_equal(book.get(other_place[0]), other)
    assert not list((tmp_path / RETIRED).glob("page-*.bin"))      # the pages left behind are let go, not kept twice
    book.close()


def test_a_form_made_for_a_tensor_that_moved_since_is_not_used(tmp_path):
    book = TensorBook(tmp_path / "book")
    raw = _png(40)
    place = book.place(np.frombuffer(raw, dtype=np.uint8))
    book.hold([place[0]])
    byte = book.where(place[0])[1][5:7]
    stale = {bytes(place[0]): (6, ("page-elsewhere.bin", 0, len(raw)), b"not the form")}
    got = rewrite_byte(book, byte, stale)
    assert got["smaller"] == 0
    assert np.asarray(book.get(place[0])).tobytes() == raw
    book.close()


def test_a_kept_back_book_is_passed_over_without_keeping_anything_back(tmp_path, monkeypatch):
    """Intention (BUILD_LOG 2495): a book that is ITSELF a kept-back book must be opened with keeping-back OFF,
    or the pass writes the pile a second time instead of making it smaller - and on the Eye's own kept-back book
    that pile is 69.8 GB. The third argument says so, and left out it is on as it always was."""
    import numpy as np

    from projects.behemoth_eye.eye.held_small import book as book_file
    from projects.behemoth_eye.eye.held_small import smaller_pass
    home = tmp_path / "book"
    first = book_file.TensorBook(home, keep_back=False)
    first.hold([first.place(np.arange(600, dtype=np.float32))[0]])
    first.close()
    asked = []
    real = book_file.TensorBook

    def watched(where, keep_back=True):
        """Intention: the book as the pass asked for it, with what it asked for written down."""
        asked.append(bool(keep_back))
        return real(where, keep_back=False)
    monkeypatch.setattr(book_file, "TensorBook", watched)
    smaller_pass.main([str(home), "weights", "no"])
    smaller_pass.main([str(home), "weights", "NO"])
    smaller_pass.main([str(home), "weights", "off"])
    assert asked == [False, False, False]
    # Intention: and left out it is on, as every other caller has always had it - the pass's behaviour for the
    # books it was written for does not change.
    smaller_pass.main([str(home), "weights"])
    assert asked[-1] is True
    # Intention: nothing of the pile was written a second time - with keeping-back off there is no folder for it.
    assert not (home / "book_kept_back").exists()
