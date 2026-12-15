# WARP3/projects/behemoth_eye/eye/tests/test_actions_are_taught_their_choice.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_actions_are_taught_their_choice.py
#  Used by   : pytest.
#  Uses      : projects/behemoth_eye/eye/warp_eye.py (WarpEye.answer_with_actions, answer_a_photo, act),
#              projects/behemoth_eye/eye/activation.py (REST).
#  Description:
#    The Eye's action side, checked with a stand-in Eye: a done action is taught its own choice ("pixels",
#    "depth map"), an action not done is taught rest, a match is counted when the Eye chose what it was taught,
#    a photo the WARP made a depth map of teaches the depth action, and act() reports an action that chose
#    anything but rest.
#  User intention (Andrew, 2026-11-22): "do they form pairs and we need to get the action side fixed".
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.activation import REST  # noqa: E402
from behemoth_eye.eye.actions import ActionPair  # noqa: E402
from behemoth_eye.eye.warp_eye import WarpEye, taught_again  # noqa: E402


class _StandInEye:
    """Intention: just enough of an Eye - its actions, what it chose when it saw, and what it was taught."""

    def __init__(self, chose: dict):
        self.actions = SimpleNamespace(pairs={"draw": SimpleNamespace(choices=["pixels"]),
                                              "depth": SimpleNamespace(choices=["depth map"])})
        self.chose = chose
        self.taught = []

    def see(self, piece, quiet=False):
        """Intention: every look returns the same chosen actions, as a real Eye's seen result carries them."""
        return SimpleNamespace(actions=[{"action": n, "choice": c, "strength": 0.7} for n, c in self.chose.items()])

    def teach_action(self, name, seen, wanted, again=0):
        """Intention: remember what each action was taught, so the test can read it (and how many steps again)."""
        self.taught.append((name, wanted))
        self.again = getattr(self, "again", {})
        self.again[name] = again


def _warp(chose: dict) -> WarpEye:
    """Intention: a WarpEye around the stand-in, without loading any real model."""
    warp = object.__new__(WarpEye)
    warp.eye = _StandInEye(chose)
    warp.answers = {}
    return warp


def test_a_done_action_is_taught_its_choice_and_the_others_rest():
    warp = _warp({"draw": "pixels", "depth": REST})
    warp.answer_with_actions(warp.eye.see(None), "draw")
    assert dict(warp.eye.taught) == {"draw": "pixels", "depth": REST}
    # Intention (BUILD_LOG 2464): the two sides are counted apart, so a done action that was right carries
    # did_same and a resting one that was right carries rest_same.
    assert warp.answers["draw"] == {"times": 1, "same": 1, "did": 1, "did_same": 1}
    assert warp.answers["depth"] == {"times": 1, "same": 1, "did": 0, "rest_same": 1}


def test_nothing_done_teaches_every_action_rest():
    warp = _warp({"draw": "pixels", "depth": REST})
    warp.answer_with_actions(warp.eye.see(None), "")
    assert dict(warp.eye.taught) == {"draw": REST, "depth": REST}
    assert warp.answers["draw"]["same"] == 0


def test_a_photo_given_a_depth_map_teaches_the_depth_action():
    warp = _warp({"draw": REST, "depth": REST})
    warp.answer_a_photo("a photo", "depth")
    assert dict(warp.eye.taught) == {"draw": REST, "depth": "depth map"}
    assert warp.answers["depth"]["same"] == 0


def test_act_reports_an_action_that_chose_anything_but_rest():
    warp = _warp({"draw": "pixels", "depth": REST})
    # Intention (BUILD_LOG 2967): the stand-in takes what the real WarpEye.piece takes (`not_dehydrated`), so
    # the test checks act() and not the stand-in's old shape.
    warp.piece = lambda array, modality, **how: array
    assert warp.act("words", ["draw", "depth"]) == {"draw": 0.7}


# Intention (BUILD_LOG 2384): measured 2026-11-28, depth did 24 of 1,412 and draw 27, and the Eye missed every one
# (times - same = did) - one step of its choice to ~58 of rest. A done action is now taught as often as rest.

def test_a_seldom_done_action_is_taught_its_choice_as_often_as_rest():
    warp = _warp({"draw": REST, "depth": REST})
    warp.answers = {"depth": {"times": 59, "same": 58, "did": 1}, "draw": {"times": 59, "same": 59, "did": 0}}
    warp.answer_a_photo("a photo", "depth")
    assert warp.answers["depth"] == {"times": 60, "same": 58, "did": 2, "did_same": 0}
    assert warp.eye.again["depth"] == 28
    assert warp.eye.again["draw"] == 0


def test_how_many_more_steps_comes_from_the_actions_own_count():
    assert taught_again({"times": 0, "did": 0}) == 0
    assert taught_again({"times": 1, "did": 1}) == 0
    assert taught_again({"times": 1412, "did": 24}) == 57
    assert taught_again({"times": 10, "did": 5}) == 0


def test_learn_again_teaches_the_pair_more_steps_none_held_back():
    calls = []

    class _Pair:
        def learn(self, inputs, labels, weights=None, holdable=None, rate=1.0):
            calls.append((list(labels), list(holdable)))
            return {}
    import torch
    action = ActionPair("depth", ["depth map"], _Pair(), None)
    assert action.learn_again(torch.zeros(1, 4), ["depth map"], 3) == 3
    assert calls == [(["depth map"], [False])] * 3


def test_an_action_is_proven_by_recognising_the_doing_not_by_staying_quiet():
    """Intention (Andrew, 2026-11-30 16:25; BUILD_LOG 2464): both sides count the same. Measured on the live Eye
    that day: the WARP did "depth" 31 times in 1,444 and "draw" 36 in 1,444, so never doing either was right
    97.9% of the time - "draw" passed the old rule by 0.001 and "depth" failed it, and the 62 actions the WARP has
    never been seen to do could never pass it at all (their quiet side is the whole of it). Now an action is proven
    by how well it answers on BOTH sides, averaged, against half - by recognising the doing."""
    from projects.behemoth_eye.eye.warp_eye import WarpEye
    warp = WarpEye.__new__(WarpEye)
    # it stays quiet perfectly and recognises nothing: right 97.9% of the time, and proven by nothing
    warp.answers = {"depth": {"times": 1444, "same": 1413, "did": 31, "did_same": 0, "rest_same": 1413}}
    assert warp.proven("depth") is False
    # it recognises two thirds of the doings and keeps the quiet: proven
    warp.answers = {"depth": {"times": 1444, "same": 1400, "did": 31, "did_same": 20, "rest_same": 1380}}
    assert warp.proven("depth") is True
    # a count kept before the two sides were counted apart is judged the old way, exactly as it was
    warp.answers = {"draw": {"times": 1444, "same": 1415, "did": 36}}
    assert warp.proven("draw") is True                    # the live "draw", which passed the old rule by 0.001
    warp.answers = {"depth": {"times": 1444, "same": 1411, "did": 31}}
    assert warp.proven("depth") is False                  # and the live "depth", which failed it
    # an action the WARP has never been seen to do has only its quiet side, and is still judged the old way
    warp.answers = {"hidden action 1": {"times": 80, "same": 80, "did": 0}}
    assert warp.proven("hidden action 1") is False
    # too few answers to say anything
    warp.answers = {"draw": {"times": 1, "same": 1, "did": 1, "did_same": 1, "rest_same": 0}}
    assert warp.proven("draw") is False
