# WARP3/projects/behemoth_eye/eye/tests/test_training_leans_on_what_helps.py
#
# Intention (Andrew, 2026-11-08 14:55 / 15:03): training shows what made things
# better and trains more on it - "use the best of everything". A part's kept
# examples weigh as much as one step on each would lower its classes' held-back
# guide rows' loss (the "helps" measure); an example whose step would raise it
# weighs nothing; the total weight is kept. The held-back rows are split: every
# second row guides the weights, the others alone judge how a class is doing,
# so the measure is never judged on what steered it. Fails on the old code
# (no "helps" measure, no HeldHalves / AlignedWeights, judged on all held rows).

from __future__ import annotations

import copy
import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye  # noqa: E402
from behemoth_eye.eye.concepts import IS, IS_NOT  # noqa: E402
from behemoth_eye.eye.picture_measures import (OTHER_MEASURES, PICTURE_MEASURES, AlignedWeights,  # noqa: E402
                                                HeldHalves, PictureMeasures)
from behemoth_eye.pairs import targets  # noqa: E402
from behemoth_eye.pairs.fronts import VECTOR  # noqa: E402


class _Warp:
    def __init__(self):
        self.parts = {"vec": {}}


class _Part:
    def __init__(self, eye, classes=("a", "b")):
        self.warp, self.eye, self.name, self.classes, self.kind = _Warp(), eye, "vec", list(classes), VECTOR

    def concept(self, label):
        return f"{self.name}: {label}"


def _spread(pair, label):
    return targets.normal(torch.tensor([pair.index(label)]), len(pair.classes))[0]


def _setup(seed=0):
    torch.manual_seed(seed)
    eye = Eye(slots=4, device="cpu")
    part = _Part(eye)
    for c in part.classes:
        eye.define(part.concept(c), c, "test")
    concept = eye.concepts.pairs[part.concept("a")]
    width = next(concept.pair.normal.model.parameters()).size(1)
    pull = torch.randn(width)
    return eye, part, concept, width, pull


def _warm(net, width, steps=5):
    """Intention: give the optimizer the moments a working pair has."""
    for _ in range(steps):
        x = torch.randn(8, width)
        t = targets.normal(torch.randint(0, 2, (8,)), 2)
        net.optimizer.zero_grad()
        targets.soft_loss(net.model(x).float(), t).backward()
        net.optimizer.step()


def _hold(net, xs, ts):
    net.held_x.clear(), net.held_t.clear()
    for x, t in zip(xs, ts):
        net.held_x.append(x), net.held_t.append(t)


def test_every_part_has_the_helps_measure():
    assert "helps" in PICTURE_MEASURES and "helps" in OTHER_MEASURES


def test_held_rows_are_split_into_guide_and_judge_and_keep_their_side():
    eye, part, concept, width, pull = _setup()
    net = concept.pair.normal
    xs = [torch.randn(width) for _ in range(40)]
    _hold(net, xs, [_spread(concept.pair, IS)] * 40)
    halves = HeldHalves(net)
    guide = {id(x) for x in halves.guide[0]}
    assert 0 < len(guide) < 40 and len(halves.guide[0]) + len(halves.judge[0]) == 40
    net.held_x.popleft(), net.held_t.popleft()  # the oldest rolls off
    rolled = HeldHalves(net)
    assert {id(x) for x in rolled.guide[0]} == guide - {id(xs[0])}


def test_the_one_step_estimate_matches_a_real_step():
    eye, part, concept, width, pull = _setup(1)
    net, pair = concept.pair.normal, concept.pair
    _warm(net, width)
    gx = torch.stack([pull + 0.3 * torch.randn(width) for _ in range(8)])
    gt = torch.stack([_spread(pair, IS)] * 8)
    rows = torch.stack([(1 if i % 2 else -1) * pull * (0.2 * i) + torch.randn(width) for i in range(10)])
    spreads = torch.stack([_spread(pair, IS if i % 3 else IS_NOT) for i in range(10)])
    est = AlignedWeights._alignment(net, rows, spreads, gx, gt)
    real = []
    model_was = copy.deepcopy(net.model.state_dict())
    optim_was = copy.deepcopy(net.optimizer.state_dict())
    net.model.eval()
    with torch.no_grad():
        before = float(targets.soft_loss(net.model(gx).float(), gt))
    for i in range(10):
        net.model.load_state_dict(model_was)
        net.optimizer.load_state_dict(copy.deepcopy(optim_was))  # the step count is shared, not copied
        net.optimizer.zero_grad()
        targets.soft_loss(net.model(rows[i:i + 1]).float(), spreads[i:i + 1]).backward()
        net.optimizer.step()
        with torch.no_grad():
            real.append(before - float(targets.soft_loss(net.model(gx).float(), gt)))
    corr = np.corrcoef(est.numpy(), np.array(real))[0, 1]
    assert corr > 0.99, corr


def test_an_example_that_would_hurt_weighs_nothing_and_the_total_is_kept():
    eye, part, concept, width, pull = _setup(2)
    for c in part.classes:  # guide rows: near `pull` is "a", far is "b"
        other = eye.concepts.pairs[part.concept(c)]
        _warm(other.pair.normal, width)
        xs = [pull + 0.1 * torch.randn(width) for _ in range(8)]
        _hold(other.pair.normal, xs, [_spread(other.pair, IS if c == "a" else IS_NOT)] * 8)
    rows = torch.stack([pull, pull])
    factors = AlignedWeights(part).factors(rows, ["a", "b"])  # the second says `pull` is "b": wrong
    assert factors[1] == 0.0 and abs(sum(factors) - 2.0) < 1e-6


def test_a_class_is_judged_only_on_its_judge_rows():
    eye, part, concept, width, pull = _setup(3)
    net, pair = concept.pair.normal, concept.pair
    with torch.no_grad():
        said = net.logits(torch.stack([pull, -pull])).argmax(1)
    right = targets.normal(said, 2)
    wrong = targets.normal(1 - said, 2)
    # guide rows all wrong, judge rows all right
    xs, ts = [], []
    for i in range(40):
        x = (pull if i % 2 else -pull) + 0.01 * torch.randn(width)
        k = 0 if i % 2 else 1
        xs.append(x), ts.append(wrong[k] if HeldHalves.side(x) == 0 else right[k])
    _hold(net, xs, ts)
    other = eye.concepts.pairs[part.concept("b")].pair
    _hold(other.normal, [pull, pull], [_spread(other, IS), _spread(other, IS)])
    held = PictureMeasures(part).held_by_class()
    assert held["a"] == 1.0


def test_the_weights_pass_through_helps_only_when_it_is_on():
    eye, part, concept, width, pull = _setup(4)
    measures = PictureMeasures(part)
    measures.chooser()
    record = part.warp.parts["vec"]["measures"]
    record["trying"] = "own"
    record["on"]["balance"] = False
    per_row = [("a", 1.0), ("b", 1.0)]
    rows = torch.stack([pull, pull])
    record["on"]["helps"] = False
    assert measures.weighted(per_row, rows) == per_row
    record["on"]["helps"] = True
    calls = []
    original = AlignedWeights.factors
    AlignedWeights.factors = lambda self, r, labels: calls.append(labels) or [2.0, 0.0]
    try:
        assert measures.weighted(per_row, rows) == [("a", 2.0), ("b", 0.0)]
    finally:
        AlignedWeights.factors = original
    assert calls == [["a", "b"]]


def test_a_model_the_fast_way_cannot_carry_is_stepped_one_row_at_a_time_to_the_same_numbers():
    eye, part, concept, width, pull = _setup(5)
    net, pair = concept.pair.normal, concept.pair
    _warm(net, width)
    gx = torch.stack([pull + 0.3 * torch.randn(width) for _ in range(6)])
    gt = torch.stack([_spread(pair, IS)] * 6)
    rows = torch.randn(5, width)
    spreads = torch.stack([_spread(pair, IS if i % 2 else IS_NOT) for i in range(5)])
    fast = AlignedWeights._alignment(net, rows, spreads, gx, gt)
    import torch.func as func
    original = func.vmap
    func.vmap = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("no vmap"))
    try:
        slow = AlignedWeights._alignment(net, rows, spreads, gx, gt)
    finally:
        func.vmap = original
    assert torch.allclose(fast, slow, atol=1e-6)


def test_what_the_last_version_decided_is_kept_and_helps_is_added():
    from behemoth_eye.eye.picture_measures import STATE_VERSION, MeasureChooser
    old_list = [m for m in OTHER_MEASURES if m != "helps"]
    record = {"measures": {"version": STATE_VERSION - 1, "list": old_list,
                           "on": {m: m != "graded" for m in old_list}, "trying": "balance", "turn": 3,
                           "after": {"on": {"a": [0.1]}, "off": {"a": [0.0]}}, "last": {"a": 0.5},
                           "decided": [{"measure": "graded", "on": False}]}}
    chooser = MeasureChooser(record, OTHER_MEASURES)
    state = record["measures"]
    assert state["version"] == STATE_VERSION and tuple(state["list"]) == OTHER_MEASURES
    assert state["on"]["graded"] is False and state["on"]["helps"] is True
    assert state["trying"] == "balance" and state["turn"] == 0 and state["last"] is None
    assert state["decided"] == [{"measure": "graded", "on": False}]
    assert chooser.settings()["graded"] is False
