# WARP3/projects/behemoth_eye/eye/tests/test_the_map_is_worked_out_not_trained_out.py
#
# Intention (Andrew, 2026-11-08 14:55 / 15:03): tensegrity's map - what training
# each unit does to every example - is worked out on copies of the weights (the
# optimizer's own steps, the share's own moves) instead of training and putting
# back the pair once per unit; one unit is always trained for real and compared,
# and a table that does not agree is measured the real way. Measured: the same
# numbers, a train_set about three times faster. Fails on the old code (no
# tensegrity/simulated.py; measure always trains for real).

from __future__ import annotations

import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.concepts import CONCEPT_INPUT, IS, IS_NOT  # noqa: E402
from behemoth_eye.eye.tensegrity import PairTrainable, influence, simulated  # noqa: E402
from behemoth_eye.pairs import PopPair, targets  # noqa: E402
from behemoth_eye.pairs.fronts import VECTOR  # noqa: E402


def _trainable(seed=0, n=24, w=8, warm=12):
    torch.manual_seed(seed)
    pair = PopPair("probe", [IS, IS_NOT], VECTOR, "cpu", width=CONCEPT_INPUT)
    labels = torch.tensor([i % 2 for i in range(n)])
    shift = torch.randn(CONCEPT_INPUT) * 0.6
    x = torch.randn(n, CONCEPT_INPUT) + labels[:, None].float() * shift
    wl = torch.tensor([i % 2 for i in range(w)])
    wx = torch.randn(w, CONCEPT_INPUT) + wl[:, None].float() * shift
    tr = PairTrainable(pair, x, targets.normal(labels, 2), wx, targets.normal(wl, 2))
    for _ in range(warm):
        tr.train(list(range(n)), [1.0] * n)
    return tr


def _real(tr, base, units, count):
    kept = influence._worked_out
    influence._worked_out = lambda *a, **k: None
    try:
        return influence.measure(tr, base, units, count)
    finally:
        influence._worked_out = kept


def _same(a, b):
    return float((a - b).norm()) <= 1e-4 * max(1.0, float(b.norm()))


def test_worked_out_tables_are_the_real_tables():
    for units_of in (lambda n: [[i] for i in range(n)],                      # every example on its own
                     lambda n: [list(range(i, i + 4)) for i in range(0, n, 4)],  # groups of one size
                     lambda n: [[0], [1, 2], [3, 4, 5], [6, 7, 8, 9]]):         # groups of different sizes
        for count in (1, 2.5, 6):
            tr = _trainable(1)
            base = tr.checkpoint()
            units = units_of(len(tr))
            real = _real(tr, base, units, count)
            worked = influence.measure(tr, base, units, count)
            assert getattr(tr, "worked_out", 0) == 1
            assert _same(worked[0], real[0]) and _same(worked[1], real[1]), (count, units[:2])


def test_the_pair_is_left_as_it_was():
    tr = _trainable(2)
    base = tr.checkpoint()
    before = [p.detach().clone() for p in tr.pair.normal.model.parameters()]
    share = float(tr.pair.share.share)
    influence.measure(tr, base, [[i] for i in range(len(tr))], 3)
    assert all(torch.equal(a, b.detach()) for a, b in zip(before, tr.pair.normal.model.parameters()))
    assert float(tr.pair.share.share) == share


def test_a_table_that_does_not_agree_is_measured_the_real_way():
    tr = _trainable(3)
    base = tr.checkpoint()
    units = [[i] for i in range(len(tr))]
    real = _real(tr, base, units, 2)
    kept = simulated.simulated
    simulated.simulated = lambda trainable, units, count, s, w: (torch.zeros(len(units), len(trainable)),
                                                                 torch.zeros(len(units), 8))
    try:
        got = influence.measure(tr, base, units, 2)
    finally:
        simulated.simulated = kept
    assert getattr(tr, "worked_out_missed", 0) == 1
    assert _same(got[0], real[0]) and _same(got[1], real[1])


def test_each_table_checks_a_different_unit_for_real():
    tr = _trainable(4)
    base = tr.checkpoint()
    trained = []
    kept = tr.train
    tr.train = lambda which, weights: (trained.append(list(which)), kept(which, weights))
    units = [[i] for i in range(5)]
    for _ in range(3):
        influence.measure(tr, base, units, 1)
    assert trained == [[0], [1], [2]]
