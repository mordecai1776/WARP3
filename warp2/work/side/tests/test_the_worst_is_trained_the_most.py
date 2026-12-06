# WARP3/warp2/work/side/tests/test_the_worst_is_trained_the_most.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_the_worst_is_trained_the_most.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/need.py (need_of, need_factors, by_need), warp2/train/front.py (Front),
#              warp2/work/side/media_lessons.py (held_level).
#  Description:
#    A learning step's need is one less how good it is (all the need there is while unmeasured); its share is its
#    need over the mean need, never under one step's even part; the round goes in order of need; the media lessons
#    say how good they are by their held-apart clips.
#  User intention (Andrew, 2026-12-05 22:57): "What is trained on should be a open system that dose what has the
#    most need and that includes how things are doing to where things that are mostly trained have less need. To
#    where the worst is done the most." BUILD_LOG 2719.
# ============================================================================
"""The worst is trained the most."""
from __future__ import annotations


def test_need_is_how_far_from_done_and_unmeasured_is_all_the_need_there_is():
    """Intention: one less the level; None, a non-number or nan is full need."""
    from warp2.work.side.need import need_of
    assert need_of(0.25) == 0.25 and need_of(None) == 1.0 and need_of("x") == 1.0 and need_of(float("nan")) == 1.0
    assert need_of(-1.0) == 0.0 and need_of(2.0) == 1.0


def test_the_worst_gets_the_biggest_share_and_nothing_gets_nothing():
    """Intention: shares follow need; a step nearly done keeps one step's even part."""
    from warp2.work.side.need import need_factors
    factors = need_factors({"worst": 0.9, "middle": 0.5, "done": 0.0, "never": None})
    assert factors["never"] > factors["worst"] > factors["middle"] > factors["done"]
    assert factors["done"] == 1.0 / 4
    assert need_factors({"a": 0.0, "b": 0.0}) == {"a": 0.5, "b": 0.5}
    assert need_factors({}) == {}


def test_the_round_goes_most_need_first():
    """Intention: with the same wait, the worse step goes first, whatever its place in the list it came in."""
    from warp2.train.front import Front
    from warp2.work.side.need import by_need
    names = ["mostly_trained", "worst", "half"]
    order = by_need(names, {"mostly_trained": 0.05, "worst": 0.95, "half": 0.5},
                    {n: 100.0 for n in names}, Front(names))
    assert order[0] == "worst" and order[-1] == "mostly_trained"


def test_a_media_lesson_says_how_good_it_is_by_its_held_clips():
    """Intention: the held-apart share is its level; none read yet is no level."""
    from warp2.work.side.media_lessons import held_level
    assert held_level({"held_right": 0.25}) == 0.25 and held_level({"held_right": None}) is None
    assert held_level(None) is None and held_level({"held_right": True}) is None
