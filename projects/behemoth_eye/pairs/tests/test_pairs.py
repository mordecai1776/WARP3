# WARP2/projects/behemoth_eye/pairs/tests/test_pairs.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/pairs/tests/test_pairs.py
#  Used by   : pytest.
#  Uses      : projects/behemoth_eye/pairs (PopPair, targets, fronts); torch.
#  Description:
#    The pairs that stand in the Eye's place: two separate pop networks per
#    task — one trained normally, one on the inverse — and one pair trained
#    on everything. Each claim here is checked by running them.
#  User intention (Andrew, 2026-09-19):
#    "There should be no gate between them they are two separate networks to
#    give a better resolution by having a network trained normally and one
#    it inverse." "For every task and one pair trained on everything."
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.pairs import PopPair  # noqa: E402
from behemoth_eye.pairs import targets  # noqa: E402
from behemoth_eye.pairs.fronts import VECTOR, named_vector  # noqa: E402


def _shapes(n: int, offset: int = 0):
    """Intention: two kinds of picture a small network can tell apart, made by count, not at random."""
    x = torch.full((n, 3, 32, 32), 0.15)
    labels = []
    for i in range(n):
        if (i + offset) % 2:
            x[i, 0, 8:24, 8:24] += 0.7
            labels.append("red")
        else:
            x[i, 2, 4:28, 12:20] += 0.7
            labels.append("blue")
    return x, labels


def test_the_inverse_target_is_everything_it_is_not():
    """Intention: with two classes the inverse is the other one; with three it is the other two, shared."""
    two = targets.inverse(torch.tensor([0]), 2)
    assert two.tolist() == [[0.0, 1.0]]
    three = targets.inverse(torch.tensor([1]), 3)
    assert three.tolist() == [[0.5, 0.0, 0.5]]


def test_a_pair_is_two_separate_networks_and_both_learn(tmp_path):
    """Intention: each network learns its own side; the readings come back apart, with no gate."""
    pair = PopPair("shapes", ["red", "blue"])
    assert pair.normal.model is not pair.inverse.model
    # (BUILD_LOG 654: born tiny with no fixed front, a network takes more
    # steps — measured 80-120 — where the old 115,000-weight front took 40.)
    for step in range(160):
        pair.learn(*_shapes(16, step))
    checked = pair.check()
    assert checked["normal"]["accuracy"] > 0.9 and checked["inverse"]["accuracy"] > 0.9
    x, labels = _shapes(2)
    right = labels[0]
    wrong = "red" if right == "blue" else "blue"
    assert pair.read(x)[0][right] > 0.5
    assert float(pair.inverse.read(x)[0][pair.index(wrong)]) > 0.5


def test_the_output_is_the_normal_network_and_the_inverse_is_set_aside():
    """Intention: Andrew — the negative's output is ignored and kept for later self-training."""
    pair = PopPair("aside", ["red", "blue"])
    x, _ = _shapes(3)
    said = pair.read(x)
    assert set(said[0]) == {"red", "blue"}
    assert len(pair.set_aside) == 3 and set(pair.set_aside[0]) == {"input", "inverse"}
    back = PopPair.restore(pair.kept())
    assert len(back.set_aside) == 3


def test_the_same_name_starts_the_same_network():
    """Intention: no randomness in how a pair starts — the same name reads the same before learning."""
    x = named_vector({"a": 1.0, "b": -2.0}).unsqueeze(0)
    one = PopPair("worth: same", ["low", "high"], VECTOR).read(x)
    two = PopPair("worth: same", ["low", "high"], VECTOR).read(x)
    assert one == two


def test_widening_keeps_what_was_learned():
    """Intention: a new class goes on the end and the old classes keep their weights exactly."""
    pair = PopPair("grow", ["a", "b"], VECTOR)
    before = pair.normal.model.classifier.weight.detach().clone()
    pair.widen(["a", "b", "c"])
    after = pair.normal.model.classifier.weight.detach()
    assert after.shape[0] == 3 and torch.equal(after[:2], before)
    pair.learn(named_vector({"x": 1.0}).unsqueeze(0).repeat(3, 1), ["a", "b", "c"])


def test_every_node_runs_from_minus_one_to_one():
    """Intention: Andrew — "the pop network should be made out of -1 to 1 nodes"."""
    pair = PopPair("signed", ["a", "b"], VECTOR)
    seen = []
    model = pair.normal.model
    original = model._classify
    model._classify = lambda f, acts, idx: (seen.extend(acts), original(f, acts, idx))[1]
    pair.normal.logits(named_vector({"x": 50.0, "y": -50.0}).unsqueeze(0))
    assert seen and all(float(a.min()) >= -1.0 and float(a.max()) <= 1.0 for a in seen)
    assert any(float(a.min()) < 0.0 for a in seen)


def test_the_negative_share_is_tested_and_moves_as_it_trains():
    """Intention: several amounts are scored every batch before learning, and the share follows their records."""
    from behemoth_eye.pairs.inverse_share import START, TRIED
    pair = PopPair("share", ["red", "blue"])
    assert pair.share.share == START
    said = {}
    for step in range(20):
        said = pair.learn(*_shapes(16, step))
    assert len(said["share"]["tried"]) == len(TRIED) and len(said["share"]["losses"]) == len(TRIED)
    assert pair.share.batches == 20 and pair.share.share != START
    back = PopPair.restore(pair.kept())
    assert back.share.share == pair.share.share and back.share.records == pair.share.records
