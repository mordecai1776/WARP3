# WARP3/projects/behemoth_eye/eye/tests/test_a_drawing_too_big_to_read_still_finishes.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_drawing_too_big_to_read_still_finishes.py
#  Used by   : CHECK_FIXES.bat; pytest.
#  Uses      : eye/warp_pictures.py (EyePictures._drawn_reading, _drawn_taken, generate), eye/heads (Heads),
#              eye/made_of/picture_changes.py; numpy.
#  Description:
#    BUILD_LOG 3042: a drawing whose change form was not smaller than its pixels raised NotSmallerThanRaw after it
#    was drawn and saved, and the whole practice step failed, so the practice count was never kept. These hold:
#    such a drawing gets its reading left out by name (the Eye is never given it); a smooth drawing is still read;
#    generate reads through _drawn_reading.
#  User intention (Andrew, 2026-12-03 16:45): the Eye must "TAKE IN AND GIVE DEHYDRATED FORMS".
# ============================================================================
"""A drawing too big as a change form keeps its practice step; it is only not read."""
from __future__ import annotations

import inspect
from types import SimpleNamespace

import numpy as np

from projects.behemoth_eye.eye.heads import Heads
from projects.behemoth_eye.eye.warp_pictures import EyePictures


def _me() -> SimpleNamespace:
    """Intention: an Eye that refuses the raw picture head and reads every subject at strength 0.5, and is told so."""
    heads = Heads()
    heads.refused = {"picture"}
    given = []
    eye = SimpleNamespace(heads=heads, readings=lambda taken, names: (given.append(taken) or [{n: 0.5 for n in names}]))
    me = SimpleNamespace(eye=eye, given=given)
    me._drawn_taken = lambda pixels: EyePictures._drawn_taken(me, pixels)
    return me


def test_a_noisy_drawing_is_not_read_and_not_given() -> None:
    """Intention: random pixels make a change form bigger than raw: named, not raised, never given (fails on the old code)."""
    me = _me()
    noisy = np.random.default_rng(0).integers(0, 256, size=(32, 32, 3), dtype=np.uint8)
    reading = EyePictures._drawn_reading(me, "cat", noisy)
    assert "NotSmallerThanRaw" in reading["not read"]
    assert me.given == []


def test_a_smooth_drawing_is_still_read() -> None:
    """Intention: a drawing that dehydrates is read as before."""
    me = _me()
    smooth = np.broadcast_to((np.arange(32, dtype=np.uint8) * 4)[:, None, None], (32, 32, 3)).copy()
    assert EyePictures._drawn_reading(me, "cat", smooth) == {"cat": 0.75, "not cat": 0.25}
    assert len(me.given) == 1


def test_generate_reads_through_the_named_refusal() -> None:
    """Intention: generate's reading goes through _drawn_reading, so a refusal cannot end the step."""
    assert "self._drawn_reading(subject, pixels)" in inspect.getsource(EyePictures.generate)
