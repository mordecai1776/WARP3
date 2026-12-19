# WARP3/warp2/work/side/tests/test_fresh_pile_shows_every_kind_of_why.py
# Pathway   : warp2/work/side/tests/test_fresh_pile_shows_every_kind_of_why.py
# Used by   : pytest, CHECK_FIXES.bat.
# Uses      : warp2/work/side/fresh_pile.py.
# Description: The fresh pile's not_read face always lists the four known kinds of why, 0 when not happened, names
#   them, lists any other why after them, and says "not counted" when the file holds no line (Muse 3961, BUILD_LOG 3054).
# User intention: Andrew (2026-11-22) "nothing is thrown away" - a kind that did not happen is shown as a counted 0.
"""Every known kind of why is on the face, zeros included; no zeros are shown before anything was counted."""
from warp2.work.side.fresh_pile import FreshPile, NotRead


def test_all_four_kinds_show_in_order_with_zeros(tmp_path):
    """Intention: one size-check turn; the other three kinds show as 0, in the named order. Fails on old code."""
    said = FreshPile(tmp_path).added({"frame": "ai_003_001 frame 0000", "read": False,
                                      "why": "size check: 900 >= 800"}, 10)["not_read"]
    assert list(said["by_why"])[:4] == list(NotRead.KINDS) == said["kinds"]
    assert said["by_why"]["size check"] == 1 and said["by_why"]["not had"] == 0
    assert said["by_why"]["these frames offer no fresh held room"] == 0 and said["measured"] is True


def test_an_unknown_why_is_its_own_kind_after_the_four(tmp_path):
    """Intention: a fifth why is shown as itself, after the four, never folded into one of them."""
    said = FreshPile(tmp_path).added({"read": False, "why": "a new why"}, 10)["not_read"]
    assert list(said["by_why"]) == list(NotRead.KINDS) + ["a new why"] and said["turns_not_read"] == 1


def test_no_line_means_not_counted_not_zeros():
    """Intention: with no line at all, the face says not counted and shows no zero counts."""
    said = NotRead.of([], 0, 0)
    assert said["measured"] is False and "by_why" not in said and "turns_not_read" not in said
