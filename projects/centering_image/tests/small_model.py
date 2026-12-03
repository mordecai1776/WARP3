# WARP3/projects/centering_image/tests/small_model.py
#
# ============================================================================
#  Pathway   : WARP3/projects/centering_image/tests/small_model.py
#  Used by   : the centering_image tests that need a picture model.
#  Uses      : projects/behemoth_eye/eye/warp_pictures.py (EyePictures);
#              (stdlib) tempfile, pathlib.
#  Description:
#    A picture model at 4 pixels a side, with its Eye in a folder of its
#    own, for tests.
#  User intention (Andrew, 2026-09-19):
#    "get the eye in place of the pop network in all places" — in the
#    project's tests as everywhere else.
# ============================================================================
from __future__ import annotations

import tempfile
from pathlib import Path

from behemoth_eye.eye.warp_pictures import EyePictures


def small_picture_model() -> EyePictures:
    """Intention: a fresh model whose Eye cannot touch any other test's."""
    return EyePictures(Path(tempfile.mkdtemp()), longest=4)


# Intention: `small_picture_model.load(path)` reads back what a test saved.
small_picture_model.load = EyePictures.load
