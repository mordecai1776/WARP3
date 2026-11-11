# WARP2/warp2/work/side/tests/test_a_bend_across_two_heads_is_not_a_number.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/tests/test_a_bend_across_two_heads_is_not_a_number.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/true_image_lessons.py (BlenderRouted,
#              HeadsDiffer).
#  Description:
#    When the reality gate sends the bent picture to one head and the clean
#    truth to the other, bend_moved stays empty (no subtraction across two
#    heads) and the row names both heads and says why in plain words. When
#    both go to the same head, the bend number is kept as before.
#  User intention: Muse-1046 and Antigravity-279 answering Claude-259
#    (2026-11-02): "Leave bend_moved empty, and name both heads on the row."
#    BUILD_LOG 1064.
# ============================================================================
from __future__ import annotations

from warp2.work.side.true_image_lessons import BlenderRouted, HeadsDiffer


def _route(head: str, lens: float) -> dict:
    """Intention: one route with one first-step row asked by the named head."""
    return {"rows": [{"head": head, "kinds": [{"kind": "lens", "share": lens}, {"kind": "noise", "share": 1 - lens}]}]}


def test_two_heads_give_no_bend_number():
    """Intention: bent by the not-real head, clean by the real head: no number."""
    assert BlenderRouted().moved(_route("not real", 0.2), _route("real", 0.6)) is None


def test_two_heads_are_named_with_why():
    """Intention: the row carries both heads, bent first, and a plain-words reason."""
    said = HeadsDiffer().of(_route("not real", 0.2), _route("real", 0.6))
    assert said["heads_differ"] == ["not real", "real"]
    assert "no bend number" in said["no_bend_why"]


def test_one_head_keeps_the_bend_number():
    """Intention: same head both times: bent share minus clean share, and nothing about heads."""
    moved = BlenderRouted().moved(_route("real", 0.2), _route("real", 0.6))
    assert moved == {"lens": -0.4, "noise": 0.4}
    assert HeadsDiffer().of(_route("real", 0.2), _route("real", 0.6)) == {}


def test_a_route_with_no_step_names_no_heads():
    """Intention: when a route never asked a layer, nothing is said about heads."""
    assert HeadsDiffer().of({"rows": []}, _route("real", 0.6)) == {}
