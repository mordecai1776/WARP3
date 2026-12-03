# WARP3/projects/pop_growth_lab/tests/test_the_lab_refines_a_kept_pair_and_holds_the_current_best.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/tests/test_the_lab_refines_a_kept_pair_and_holds_the_current_best.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : pop_growth_lab/lab (refine, best, real, tasks, stuck).
#  Description:
#    Better means more right with less and nothing is allowed for "close"; a pair is tried every way on copies
#    and the pair itself is left as it was; a proposal is given only when a way is better; the current best is
#    kept in one file, empty meaning the Eye's own, and a replaced value goes into its history.
#  User intention (Andrew, 2026-11-27 22:51): "have the internals of the eyes concept pairs update with the
#    current best from the lab and have the lab as a way to refine concept pairs."
# ============================================================================
"""Refining a pair on copies, and the lab's current best in one file."""
from __future__ import annotations

import copy

import pytest

torch = pytest.importorskip("torch")

from pop_growth_lab.lab import best
from pop_growth_lab.lab.refine import Refined, better


def test_better_is_more_right_with_less_and_close_does_not_count():
    own = {"right": 0.90, "weights": 100}
    assert better({"right": 0.91, "weights": 100}, own) and better({"right": 0.90, "weights": 99}, own)
    assert not better({"right": 0.90, "weights": 100}, own)            # the same is not better
    assert not better({"right": 0.95, "weights": 101}, own)            # more right with more is not "with less"
    assert not better({"right": 0.899, "weights": 10}, own)            # close is not as right
    assert not better({"right": 0.93, "weights": 50}, own, strongest=0.93)      # as right as the strongest yardstick is not better than it
    assert better({"right": 0.94, "weights": 100}, own, strongest=0.93) and not better({"right": 0.94, "weights": 101}, own, strongest=0.93)


class _Real:
    """A stand-in for one of the Eye's kept pairs: a lab task with taught rows and rows never shown, and a
    network already taught a little."""

    def __init__(self):
        from pop_growth_lab.lab.path_run import task_named
        from pop_growth_lab.lab.real import HeldLessons
        from pop_growth_lab.lab.shapes import build
        made = task_named("2_corner")
        x, t = made.batch(64, 5)
        self.task = HeldLessons("eye:stand-in", list(x), list(t))
        self.device = "cpu"
        net, _number = build(self.task, 1, (1,), "cpu")
        self.kept = net.kept()

    def again(self):
        from behemoth_eye.pairs.pop_net import PopNet
        net = PopNet.restore(copy.deepcopy(self.kept), "cpu")
        net.growth_held = True
        return net


def test_a_pair_is_tried_every_way_on_copies_and_proposed_only_when_a_way_is_better():
    real = _Real()
    before = copy.deepcopy(real.kept)
    refined = Refined(real, 1, 3.0)
    assert set(refined.ways) == {"taught on", "fresh from one node"} and refined.rows == 32
    for got in refined.ways.values():
        assert 0.0 <= got["right"] <= 1.0 and got["weights"] > 0 and isinstance(got["better"], bool) and isinstance(got["past_noise"], bool)
    assert (refined.proposal() is None) == (refined.best is None)
    if refined.best is not None:
        assert refined.ways[refined.best]["better"] and isinstance(refined.proposal(), dict)
    assert refined.strongest >= max(refined.one_answer, refined.own["right"]) and 0.5 <= refined.one_answer <= 1.0
    assert all(got["better"] == (got["right"] > refined.strongest and got["weights"] <= refined.own["weights"]) for got in refined.ways.values())
    row = refined.row()
    assert row["pair"] == "eye:stand-in" and row["as_it_is"]["weights"] > 0
    same = lambda a, b: all(torch.equal(a[k], b[k]) if isinstance(a[k], torch.Tensor) else True for k in a)
    assert same(before.get("model", before), real.kept.get("model", real.kept))     # the pair itself was not changed


def test_the_current_best_is_one_file_empty_means_the_eyes_own_and_a_replaced_value_is_kept(tmp_path):
    where = tmp_path / "BEST.json"
    assert best.read(where) == {"settings": {}, "history": []} and best.config(None, where) is None
    best.put("some.setting", 2, "run A, 2 seeds", where)
    held = best.put("some.setting", 3, "run B, 4 seeds", where)
    assert held["settings"]["some.setting"]["value"] == 3 and held["settings"]["some.setting"]["shown_by"] == "run B, 4 seeds"
    assert [h["value"] for h in held["history"]] == [2] and best.read(where) == held
