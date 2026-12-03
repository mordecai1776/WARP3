# WARP3/projects/pop_growth_lab/tests/test_concepts_are_merged_and_each_keeps_its_name.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/tests/test_concepts_are_merged_and_each_keeps_its_name.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : pop_growth_lab/lab (merge, merge_run, concept_world, plug_run).
#  Description:
#    Two concepts are merged only when one pair says both for fewer bits (straight or turned over); merges are
#    taken biggest saving first with no chain of carriers; a merged-away name is still a concept of its own
#    name, answered by the carrying pair, and fires where that pair says "is not" when it is the opposite; the
#    run teaches, weighs, merges and tries the merged names plugged in.
#  User intention (Andrew, 2026-11-27 20:11): "should try to merge concepts when possible, but keep a level of
#    separation down to the concept level."
# ============================================================================
"""Merging by description length; the concept level stays."""
from __future__ import annotations

import pytest

torch = pytest.importorskip("torch")

from pop_growth_lab.lab.merge import cheapest, merged


def test_two_concepts_are_merged_only_when_one_pair_says_both_for_fewer_bits():
    weights, own = {"a": 100, "b": 120}, {"a": 0.1, "b": 0.1}
    same = cheapest(own, {("a", False): 0.1, ("a", True): 3.0, ("b", False): 0.12, ("b", True): 3.0}, weights, 1024)
    assert same["saving"] > 0 and same["carrier"] == "a" and same["opposite"] is False        # the lighter pair carries
    turned = cheapest(own, {("a", False): 3.0, ("a", True): 0.1, ("b", False): 3.0, ("b", True): 0.2}, weights, 1024)
    assert turned["saving"] > 0 and turned["opposite"] is True
    near = cheapest(own, {("a", False): 1.2, ("a", True): 2.0, ("b", False): 1.2, ("b", True): 2.0}, weights, 1024)
    assert near["saving"] < 0                                                                  # only near: the answers cost too much
    few = cheapest(own, {("a", False): 1.2, ("a", True): 2.0, ("b", False): 1.2, ("b", True): 2.0}, weights, 16)
    assert few["saving"] > 0                                                                   # on few pieces the weights weigh more than the answers


def test_merges_are_taken_biggest_saving_first_and_no_carrier_is_itself_carried():
    p = lambda a, b, carrier, saving, opposite=False: {"a": a, "b": b, "carrier": carrier, "opposite": opposite, "saving": saving, "merge": saving > 0}
    away = merged([p("x", "y", "x", 50.0), p("y", "z", "y", 80.0), p("x", "w", "x", 10.0, True), p("w", "v", "w", -5.0)])
    assert away == {"z": ("y", False), "w": ("x", True)}       # y carries z, so y is not then merged into x; a loss is never taken


def test_a_merged_away_name_is_still_its_own_concept_and_an_opposite_fires_where_the_pair_says_is_not():
    from behemoth_eye.eye.space import names_vector
    from pop_growth_lab.lab.concept_world import Learned
    from pop_growth_lab.lab.merge import agree, bits_under, concept, proposal, under
    from pop_growth_lab.lab.plug_run import taught
    task = concept("a_high", pool=16)
    net, got = taught(task, 1, 6.0)
    learned = {"a_high": Learned("a_high", task, net), "a_low": Learned("a_low", concept("a_low", pool=16), net)}
    low = under("a_low", learned, {"a_low": ("a_high", True)})
    assert low.name == "a_low" and low.net is net and low.opposite and under("a_high", learned, {"a_low": ("a_high", True)}) is learned["a_high"]
    rows, spread, _by = task.pieces(1, True)
    straight, turned = learned["a_high"].tags_for(rows), low.tags_for(rows)
    fires, fires_turned = straight.abs().sum(1) > 0, turned.abs().sum(1) > 0
    assert not bool((fires & fires_turned).any())                                               # never both on one piece
    was = net.model.training
    assert agree(net, net, rows) == 1.0 and net.model.training == was                           # the network is left as it was found
    if bool(fires_turned.any()):
        at = int(torch.where(fires_turned)[0][0])
        assert float((turned[at] * names_vector({"a_low": 1.0})).sum()) != 0.0                 # its own name is on the place
    low_rows, low_spread, _by = learned["a_low"].task.pieces(1, False)
    assert torch.equal(low_rows, task.pieces(1, False)[0]) and torch.equal(low_spread, task.pieces(1, False)[1].flip(1))
    assert bits_under(net, low_rows, low_spread, True) == pytest.approx(bits_under(net, low_rows, low_spread.flip(1), False))
    own_right = 1.0 - float((torch.as_tensor(task.pieces(1, False)[1].argmax(1)) != __import__("pop_growth_lab.lab.merge", fromlist=["said"]).said(net, low_rows).argmax(1)).float().mean())
    weighed = proposal(learned["a_high"], learned["a_low"], {name: {"bits": 0.5, "weights": 30, "right": own_right} for name in learned}, 1, 16)
    assert weighed["merge"] and weighed["saving"] == 30 and weighed["apart_bits"] > 0          # one pair says both, as right
    assert weighed["carrier"] in learned and weighed["carrier_right_on_the_other"] >= 0.0      # (both names are the same network here, so either may carry)


def test_the_run_teaches_weighs_merges_and_tries_the_merged_names_plugged_in():
    from pop_growth_lab.lab import merge_run
    said = []
    rows = merge_run.main(50.0, 1, say=said.append, pool=16)
    kinds = [row["kind"] for row in rows]
    assert kinds.count("alone") == 6 and kinds.count("weighed") == 15 and kinds.count("whole") == 1 and kinds.count("user") == 4
    whole = next(row for row in rows if row["kind"] == "whole")
    assert whole["pairs_merged"] == 6 - len(whole["away"]) and whole["weights_merged"] <= whole["weights_apart"]
    text = "\n".join(str(line) for line in said)
    assert "a_high + a_up" in text and "a_high under another name" in text and "up_corner" in text
