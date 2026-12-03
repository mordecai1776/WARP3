# WARP3/warp2/work/side/tests/test_learning_steps_say_their_progress.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_learning_steps_say_their_progress.py
#  Used by   : pytest.
#  Uses      : warp2/work/side/{eye,pairs,chat,step,progress}.py.
#  Description:
#    Fix 6.1 (check E4), second half. The learning steps whose answers hold a
#    real measure say it: the Eye how much more of its sets it gets right
#    after a turn, the pairs and chat their held-back level. The turn book
#    turns a level into progress by how much it rose.
#  User intention (Andrew, 2026-10-09):
#    Fix plan 6.1: shares "from measured learning progress".
# ============================================================================
from __future__ import annotations

from warp2.work.side import progress
from warp2.work.side.chat import ChatStep
from warp2.work.side.eye import EyeStep
from warp2.work.side.pairs import PairsStep


def test_the_eye_says_how_much_more_it_gets_right():
    """Intention: the mean rise in right answers over the part sets trained;
    a master row (no before/after) is not counted, a drop counts as none."""
    value = {"parts": [{"right_before": 0.5, "right_after": 0.75},
                       {"right_before": 0.4, "right_after": 0.3},
                       {"master taught": 3, "of": 4}]}
    assert abs(EyeStep(None).progress(value) - 0.125) < 1e-9


def test_an_eye_turn_with_no_part_sets_measures_nothing():
    """Intention: no set trained is no measure, not a measure of zero."""
    assert EyeStep(None).progress({"parts": []}) is None
    assert EyeStep(None).progress({"why": "no eye"}) is None


def test_the_pairs_level_is_their_held_back_accuracy():
    """Intention: the mean accuracy of the normal networks on held-back blocks."""
    value = {"checked": {"code": {"normal": {"accuracy": 0.8}, "inverse": {"accuracy": 0.1}},
                         "math": {"normal": {"accuracy": 0.6}, "inverse": {"accuracy": 0.2}}}}
    assert abs(PairsStep(None).level(value) - 0.7) < 1e-9
    assert PairsStep(None).level({"checked": {}}) is None


def test_the_chat_level_is_the_eye_on_held_back_scenarios():
    """Intention: the Eye's mean judged score on scenarios it was never taught."""
    value = {"standing": {"eye": {"held": {"mean": 0.42, "count": 7}}}}
    assert abs(ChatStep(None).level(value) - 0.42) < 1e-9
    assert ChatStep(None).level({"standing": {"eye": {"held": {"count": 0}}}}) is None


def test_a_step_level_rise_is_its_progress():
    """Intention: the turn book reads the step's own level before the common score."""
    step = PairsStep(None)
    first = {"outcome": "ok", "value": {"checked": {"d": {"normal": {"accuracy": 0.5}}}}}
    second = {"outcome": "ok", "value": {"checked": {"d": {"normal": {"accuracy": 0.7}}}}}
    gain, level = progress.turn_progress(step, first, None)
    assert gain is None and level == 0.5
    gain, level = progress.turn_progress(step, second, level)
    assert abs(gain - 0.2) < 1e-9 and level == 0.7
