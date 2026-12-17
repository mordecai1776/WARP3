# WARP3/projects/behemoth_eye/eye/tests/test_a_drawing_is_read_in_its_dehydrated_form.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_drawing_is_read_in_its_dehydrated_form.py
#  Used by   : CHECK_FIXES.bat; pytest.
#  Uses      : eye/warp_pictures.py (EyePictures._drawn_taken), eye/heads (Heads),
#              eye/heads/picture_changes_reader.py (PICTURE_CHANGES), eye/made_of/picture_changes.py; numpy.
#  Description:
#    BUILD_LOG 3036: every drawing ended in "a piece of 'picture' is refused" after it was drawn, because the
#    reading of how sure the subject's concept is went through the raw picture head the warp's Eye refuses.
#    These hold: on an Eye that refuses the picture head, a drawing is read as its exact change form; on an
#    Eye that does not, it still goes in by the picture head.
#  User intention (Andrew, 2026-12-03 16:45): the Eye must "TAKE IN AND GIVE DEHYDRATED FORMS".
# ============================================================================
"""A drawing is read by the Eye in the form the Eye takes."""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np

from projects.behemoth_eye.eye.heads import Heads
from projects.behemoth_eye.eye.heads.picture_changes_reader import PICTURE_CHANGES
from projects.behemoth_eye.eye.warp_pictures import EyePictures


def _drawing() -> np.ndarray:
    """Intention: a small smooth drawing whose change form is smaller than its pixels."""
    rows = np.arange(32, dtype=np.uint8)[:, None, None]
    return np.broadcast_to(rows * 4, (32, 32, 3)).astype(np.uint8).copy()


def test_a_dehydrated_only_eye_reads_a_drawing_as_its_changes() -> None:
    """Intention: the refused picture head is never asked; the change form comes in (fails on the old code)."""
    heads = Heads()
    heads.refused = {"picture"}
    me = SimpleNamespace(eye=SimpleNamespace(heads=heads))
    taken = EyePictures._drawn_taken(me, _drawing())
    assert taken.modality == PICTURE_CHANGES
    assert list(np.asarray(taken.data).shape[1:]) == [32, 32]


def test_an_eye_that_takes_pictures_still_reads_the_picture() -> None:
    """Intention: an Eye made without the refusal keeps the picture head, channels first."""
    me = SimpleNamespace(eye=SimpleNamespace(heads=Heads()))
    taken = EyePictures._drawn_taken(me, _drawing())
    assert taken.modality == "picture"
    assert np.asarray(taken.data).shape == (3, 32, 32)
