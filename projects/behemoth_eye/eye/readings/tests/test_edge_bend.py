# WARP2/projects/behemoth_eye/eye/readings/tests/test_edge_bend.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/readings/tests/test_edge_bend.py
#  Used by   : CHECK_FIXES.bat, pytest.
#  Uses      : eye/readings/edge_bend.py, eye/errors/makers.py (the lens),
#              eye/errors/unexplained.py (_blurred), eye/picture_head/;
#              numpy.
#  Description:
#    Edges in the lower form (BUILD_LOG 892): long straight edges bent by a
#    lens are followed, and the sub-equation over all of them gives the
#    lens's main bend back — the faint -0.05 and +0.05 included, the way
#    and size right; unbent edges say no bend and are not claimed known; a
#    picture with no long edges says unknown; it is on the shared shelf.
#  User intention (Andrew, 2026-10-28): "some sort of sub-equation that we can
#    use with the current structure"; "edges might need to be brought in to
#    the lower form as well". These fail on the old code (no edge_bend.py).
# ============================================================================
"""Tests for the lens read from long edges by the sub-equation."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from behemoth_eye.eye.errors.makers import BY_NAME  # noqa: E402
from behemoth_eye.eye.errors.unexplained import _blurred  # noqa: E402
from behemoth_eye.eye.picture_head import PictureHead  # noqa: E402
from behemoth_eye.eye.readings.edge_bend import SCALES, EdgeBend  # noqa: E402


def _stripes():
    """Intention: long straight dark bars, level above and upright below, softened a pixel."""
    g = np.full((384, 512), 0.85)
    for r in range(20, 192, 30):
        g[r:r + 8] = 0.15
    for c in range(20, 512, 36):
        g[200:, c:c + 8] = 0.15
    return np.stack([_blurred(g, 1)] * 3)


def test_the_sub_equation_gives_a_faint_lens_back_from_long_edges():
    """Intention: at -0.05 and +0.05 the main bend is read the right way and within 0.01; at -0.2 within 0.05."""
    lens = BY_NAME["lens bending"]
    for strength, within in ((-0.05, 0.01), (0.05, 0.01), (-0.2, 0.05)):
        said = EdgeBend().read(lens.make(_stripes(), strength))
        assert said["main bend"]["known"], strength
        read = said["main bend"]["value"] * SCALES[0]
        assert np.sign(read) == np.sign(strength) and abs(read - strength) < within, (strength, read)


def test_straight_edges_say_no_bend_and_no_edges_say_unknown():
    """Intention: unbent edges are not claimed as a lens; a picture with no long edges says unknown."""
    said = EdgeBend().read(_stripes())
    assert not said["main bend"]["known"] or abs(said["main bend"]["value"] * SCALES[0]) < 0.005
    assert EdgeBend().read(np.full((3, 96, 128), 0.5))["main bend"]["known"] is False


def test_the_edge_bend_is_on_the_shared_shelf():
    """Intention: any network the head has can be given it."""
    head = PictureHead()
    head.readings.offer_all()
    assert "edge bend" in head.readings.shelf.producers
