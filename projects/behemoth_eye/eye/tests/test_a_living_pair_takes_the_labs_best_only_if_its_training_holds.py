# WARP3/projects/behemoth_eye/eye/tests/test_a_living_pair_takes_the_labs_best_only_if_its_training_holds.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_living_pair_takes_the_labs_best_only_if_its_training_holds.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/live_best.py, eye/keep_if_better.py (snapshot, restore), pairs/pop_pair.py.
#  Description:
#    With nothing proven nothing happens; proven settings a pair lacks are set on both its networks and the
#    learning rate on the optimizer too; settings that shape how a network is built are not set live; a copy
#    taken before goes back with the old settings when the training is rolled back; a pair tries a best once,
#    also across a fresh process (the ledger); a new best is tried again.
#  User intention (Andrew, 2026-11-27 22:51): "have the internals of the eyes concept pairs update with the
#    current best from the lab".
# ============================================================================
"""A living pair is offered the lab's best for one judged training."""
from __future__ import annotations

import json

import pytest

torch = pytest.importorskip("torch")

from behemoth_eye.eye import live_best
from behemoth_eye.eye.keep_if_better import restore, snapshot
from behemoth_eye.pairs.fronts import VECTOR
from behemoth_eye.pairs.pop_pair import PopPair


def _pair(name: str = "concept:alive") -> PopPair:
    return PopPair(name, ["is", "is not"], VECTOR, "cpu", width=8)


def test_with_nothing_proven_or_only_built_in_settings_nothing_happens(tmp_path):
    pair = _pair()
    assert live_best.offer(tmp_path, pair, {}) is None
    assert live_best.offer(tmp_path, pair, {"graph.max_levels": 9, "train.optimizer": "sgd", "data.image_size": 64}) is None
    assert not (tmp_path / live_best.LEDGER).exists()


def test_settings_a_pair_lacks_are_set_on_both_networks_and_the_learning_rate_on_the_optimizer(tmp_path):
    pair = _pair()
    lr = pair.normal.config.train.learning_rate
    fanout = pair.normal.config.grouping.level_fanout
    rates = [group["lr"] for group in pair.normal.optimizer.param_groups]
    offered = live_best.offer(tmp_path, pair, {"train.learning_rate": lr / 2, "grouping.level_fanout": fanout + 1, "graph.max_levels": 9})
    assert offered["pair"] == "concept:alive" and set(offered["set"]) == {"train.learning_rate", "grouping.level_fanout"}
    for net in (pair.normal, pair.inverse):
        assert net.config.train.learning_rate == lr / 2 and net.config.grouping.level_fanout == fanout + 1
    assert [group["lr"] for group in pair.normal.optimizer.param_groups] == pytest.approx([rate / 2 for rate in rates])


def test_a_rolled_back_training_takes_the_old_settings_back_and_a_best_is_tried_once(tmp_path, monkeypatch):
    pair = _pair()
    fanout = pair.normal.config.grouping.level_fanout
    best = {"grouping.level_fanout": fanout + 1}
    start = snapshot(pair)                                          # the training's own copy, taken first
    offered = live_best.offer(tmp_path, pair, best)
    assert pair.normal.config.grouping.level_fanout == fanout + 1
    assert restore(pair, start) and pair.normal.config.grouping.level_fanout == fanout     # rolled back: the old settings with it
    line = live_best.settle(tmp_path, offered, "rolled_back")
    assert line["done"].startswith("undone") and json.loads((tmp_path / live_best.LEDGER).read_text(encoding="utf-8"))["pair"] == "concept:alive"
    assert live_best.offer(tmp_path, pair, best) is None                                    # tried once
    monkeypatch.setattr(live_best, "_TRIED", {})                                            # a fresh process reads the ledger
    assert live_best.offer(tmp_path, pair, best) is None
    again = live_best.offer(tmp_path, pair, {"grouping.level_fanout": fanout + 2})          # the lab proved something new
    assert again is not None and live_best.settle(tmp_path, again, "kept")["done"] == "kept"
    assert pair.normal.config.grouping.level_fanout == fanout + 2


def test_a_pair_born_with_the_best_has_nothing_to_try(tmp_path):
    fanout = _pair().normal.config.grouping.level_fanout
    born_with = PopPair("concept:new", ["is", "is not"], VECTOR, "cpu", width=8, settings={"grouping.level_fanout": fanout + 1})
    assert live_best.offer(tmp_path, born_with, {"grouping.level_fanout": fanout + 1}) is None
