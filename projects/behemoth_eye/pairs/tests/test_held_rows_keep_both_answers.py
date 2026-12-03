# WARP3/projects/behemoth_eye/pairs/tests/test_held_rows_keep_both_answers.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/pairs/tests/test_held_rows_keep_both_answers.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : pairs/balanced_hold.py, pairs/pop_net.py, pairs/pop_pair.py, pairs/fronts.py.
#  Description:
#    When a two-answer network's hold is full, the oldest row of the commoner answer goes, so the rarer answer's
#    rows stay; with the answers level it is the oldest row, as before; no more rows are held than the limit; a
#    pair's two networks still hold the same rows; a network of more than two answers lets go its oldest, as before.
#  User intention (Andrew, 2026-11-28 12:15): "build the rest and fix it".
# ============================================================================
"""Held-back rows keep both answers."""
from __future__ import annotations

import pytest

torch = pytest.importorskip("torch")

from behemoth_eye.pairs.balanced_hold import place_to_drop
from behemoth_eye.pairs.fronts import VECTOR
from behemoth_eye.pairs.pop_net import HELD_BACK, PopNet
from behemoth_eye.pairs.pop_pair import PopPair

IS, NOT = torch.tensor([1.0, 0.0]), torch.tensor([0.0, 1.0])


def test_the_oldest_row_of_the_commoner_answer_is_the_one_let_go():
    assert place_to_drop([NOT, IS, IS, NOT, IS]) == 1            # "is" is commoner; its oldest is at 1
    assert place_to_drop([NOT, IS, IS, NOT]) == 0                # level: the oldest row of all, as before
    assert place_to_drop([IS, IS, IS]) == 0


def _rows(count: int, start: int) -> torch.Tensor:
    return torch.arange(start, start + count, dtype=torch.float32).reshape(-1, 1).repeat(1, 8)


def test_a_full_hold_keeps_the_rarer_answers_rows_and_never_holds_more_than_its_limit():
    net = PopNet("t:normal", 2, VECTOR, "cpu", width=8)
    net.hold(_rows(HELD_BACK, 0), IS.repeat(HELD_BACK, 1))                       # full of one answer
    net.hold(_rows(40, 1000), NOT.repeat(40, 1))                                 # the other answer arrives
    net.hold(_rows(60, 2000), IS.repeat(60, 1))                                  # then more of the commoner one
    assert len(net.held_x) == len(net.held_t) == HELD_BACK
    tops = [int(t.argmax()) for t in net.held_t]
    assert tops.count(1) == 40                                                   # every row of the rarer answer is still held
    firsts = sorted(float(x[0]) for x, t in zip(net.held_x, net.held_t) if int(t.argmax()) == 1)
    assert firsts == [float(v) for v in range(1000, 1040)]
    kept_is = sorted(float(x[0]) for x, t in zip(net.held_x, net.held_t) if int(t.argmax()) == 0)
    assert kept_is[-1] == 2059.0 and kept_is[0] == 100.0                         # the commoner answer lost its oldest hundred


def test_with_the_answers_level_the_oldest_row_goes_as_before_and_a_pairs_two_networks_hold_the_same_rows():
    pair = PopPair("concept:t", ["is", "is not"], VECTOR, "cpu", width=8)
    half = HELD_BACK // 2
    for net, flip in ((pair.normal, False), (pair.inverse, True)):
        a, b = (NOT, IS) if flip else (IS, NOT)
        net.hold(_rows(half, 0), a.repeat(half, 1))
        net.hold(_rows(half, 500), b.repeat(half, 1))
        net.hold(_rows(1, 900), b.repeat(1, 1))                                  # level: the oldest row (0) goes
    for net in (pair.normal, pair.inverse):
        assert float(net.held_x[0][0]) == 1.0 and float(net.held_x[-1][0]) == 900.0 and len(net.held_x) == HELD_BACK
    assert all(torch.equal(a, b) for a, b in zip(pair.normal.held_x, pair.inverse.held_x))


def test_a_network_of_more_than_two_answers_lets_go_its_oldest_row_as_before():
    net = PopNet("t3:normal", 3, VECTOR, "cpu", width=8)
    one = torch.tensor([1.0, 0.0, 0.0])
    net.hold(_rows(HELD_BACK, 0), one.repeat(HELD_BACK, 1))
    net.hold(_rows(1, 5000), torch.tensor([[0.0, 0.0, 1.0]]))
    net.hold(_rows(1, 6000), one.repeat(1, 1))
    assert len(net.held_x) == HELD_BACK and float(net.held_x[0][0]) == 2.0 and float(net.held_x[-1][0]) == 6000.0
