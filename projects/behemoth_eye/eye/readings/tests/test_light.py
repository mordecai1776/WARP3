# WARP2/projects/behemoth_eye/eye/readings/tests/test_light.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/readings/tests/test_light.py
#  Used by   : CHECK_FIXES.bat, pytest.
#  Uses      : eye/readings/light.py, eye/errors/makers.py (LightHalo),
#              eye/picture_head/, warp2/work/side/picture_needs.py; numpy.
#  Description:
#    Light sources and halos (BUILD_LOG 893): a light halo is its own kind
#    (after flare, in the order light travels), trained like every kind;
#    the light sources are found where they are; a halo's width and
#    strength rise with the halo; nothing bright says unknown; both are on
#    the shared shelf and unknown in the head for pictures that are not
#    real; the picture needs ask for pictures with lights for it.
#  User intention (Andrew, 2026-10-28): "We need to add light sources and
#    halos, and those need to be trained as well". These fail on the old
#    code (no light.py, no light halo kind).
# ============================================================================
"""Tests for light sources and halos."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from behemoth_eye.eye.errors.makers import BY_NAME, MAKERS  # noqa: E402
from behemoth_eye.eye.picture_head import PictureHead  # noqa: E402
from behemoth_eye.eye.readings.light import Halos, LightSources  # noqa: E402


def _lamp(down=90, across=40):
    """Intention: a dull picture with one bright square lamp."""
    p = np.full((3, 200, 300), 0.3)
    p[:, down:down + 20, across:across + 20] = 1.0
    return p


def test_the_light_halo_is_its_own_kind_after_flare():
    """Intention: in the order light travels, trained like every kind; it brightens round the lamp, not the lamp."""
    names = [m.name for m in MAKERS]
    assert names[names.index("flare") + 1] == "light halo"
    made = BY_NAME["light halo"].make(_lamp(), 0.4)
    assert made[:, 88, 50].mean() > 0.32 and abs(made[:, 20, 250].mean() - 0.3) < 1e-9


def test_the_light_sources_are_found_where_they_are():
    """Intention: a lamp at the top left reads its middle up and to the left; nothing bright says unknown."""
    said = LightSources().read(_lamp(10, 10))
    assert said["middle down"]["value"] < -0.5 and said["middle across"]["value"] < -0.5
    assert LightSources().read(np.full((3, 50, 50), 0.3))["share"]["known"] is False


def test_a_halos_width_and_strength_rise_with_the_halo():
    """Intention: a plain lamp has none; a stronger halo reads wider and stronger."""
    widths, strengths = [], []
    for strength in (0.1, 0.4, 0.8):
        said = Halos().read(BY_NAME["light halo"].make(_lamp(), strength))
        widths.append(said["width"]["value"])
        strengths.append(said["strength"]["value"])
    assert widths == sorted(widths) and strengths == sorted(strengths) and strengths[0] < strengths[-1]
    assert Halos().read(_lamp())["strength"]["value"] == -1.0


def test_light_is_on_the_shelf_and_unknown_for_what_is_not_real():
    """Intention: on the shared shelf; in the not-real head, unknown; the picture needs ask for lights for the halo."""
    head = PictureHead()
    head.readings.offer_all()
    assert {"light sources", "halos"} <= set(head.readings.shelf.producers)
    other = head.other
    other.readings.offer_all()
    assert other.readings.record(_lamp())["halos"]["width"]["why"] == "not a real picture"
    from warp2.work.side.picture_needs import NEEDS
    assert "light halo" in NEEDS
