# WARP3/projects/behemoth_eye/eye/errors/tests/test_lens_bending.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/errors/tests/test_lens_bending.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/errors/lens_bending.py; numpy, PIL.
#  Description:
#    Lens bending is made exactly: strength nought changes nothing; the bend
#    grows with the square of the distance from the middle and points out
#    for pincushion, in for barrel; and the same strength bends a picture
#    the same way at any size (no set resolution).
#  User intention (Andrew, 2026-10-26): "start with image to image through
#    distortion as training"; "we just need to be able to adapt".
#    BUILD_LOG 680.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from behemoth_eye.eye.errors.lens_bending import Bender, LensBend  # noqa: E402


def _picture(high, wide):
    """Intention: a smooth picture with rings, so a bend shows."""
    yy, xx = np.mgrid[0:high, 0:wide] / np.array([high, wide])[:, None, None]
    rings = 0.5 + 0.5 * np.sin(18.0 * np.hypot(yy - 0.5, xx - 0.5))
    return np.stack([rings, yy, xx])


def test_strength_nought_changes_nothing():
    """Intention: no bend, no error."""
    true = _picture(40, 60)
    pair = Bender().bent(true, 0.0)
    assert np.allclose(pair.bent, true) and np.allclose(pair.bend, 0.0)


def test_the_bend_grows_with_the_square_of_the_distance_and_points_the_right_way():
    """Intention: twice as far from the middle, eight times the move (r * r^2); out for pincushion, in for barrel."""
    out = LensBend(0.2).bend(101, 101)
    inward = LensBend(-0.2).bend(101, 101)
    near, far = out[1, 50, 60], out[1, 50, 70]
    assert near > 0 and abs(far / near - 8.0) < 1e-6
    assert inward[1, 50, 70] < 0 and out[0, 50, 50] == 0.0


def test_the_same_strength_bends_the_same_way_at_any_size():
    """Intention: a bend made small and a bend made large, brought to one size, are nearly the same picture."""
    big = _picture(240, 320)
    small = np.stack([np.asarray(Image.fromarray(p.astype(np.float32)).resize((80, 60), Image.BILINEAR)) for p in big])
    bent_big = Bender().bent(big, 0.25).bent
    bent_small = Bender().bent(small, 0.25).bent
    big_down = np.stack([np.asarray(Image.fromarray(p.astype(np.float32)).resize((80, 60), Image.BILINEAR)) for p in bent_big])
    plain = float(np.abs(small - Bender().bent(small, 0.0).bent).mean())
    assert plain == 0.0
    assert float(np.abs(big_down - bent_small).mean()) < 0.02
