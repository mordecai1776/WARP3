# WARP3/projects/behemoth_eye/pairs/tests/test_held_rows_can_rest_and_come_back.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/pairs/tests/test_held_rows_can_rest_and_come_back.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : pairs/resting_rows.py, pairs/pop_net.py; torch.
#  Description:
#    A network's held-back examples act as the deque they replaced, rest in a file only when not touched since
#    the last look, and come back the very same numbers in the same order; a real network checks itself the same
#    after its rows have rested.
#  User intention (Andrew, 2026-11-27 03:27): "Get it done". BUILD_LOG 2320.
# ============================================================================
"""Held rows: a deque in use, a file at rest, the same numbers after."""
from __future__ import annotations

import pytest

torch = pytest.importorskip("torch")

from behemoth_eye.pairs import resting_rows
from behemoth_eye.pairs.resting_rows import RestingRows


def test_it_is_used_as_the_deque_it_replaced():
    rows = RestingRows(3)
    assert not rows and len(rows) == 0 and rows.maxlen == 3
    for n in range(5):
        rows.append(torch.full((4,), float(n)))
    assert len(rows) == 3 and [float(r[0]) for r in rows] == [2.0, 3.0, 4.0] and float(rows[-1][0]) == 4.0
    rows.clear()
    assert not rows and list(rows) == []


def test_rows_rest_only_when_idle_and_come_back_exactly():
    rows = RestingRows(8)
    made = [torch.randn(5), torch.arange(6, dtype=torch.int64).reshape(2, 3), torch.randn(5).double()]
    for row in made:
        rows.append(row)
    assert rows.idle_bytes() == 0                          # touched since the last look
    held = rows.idle_bytes()
    assert held == sum(r.element_size() * r.nelement() for r in made)
    rows.append(torch.zeros(1))                            # touched after the look: it is not rested
    resting_rows._ALL.rest()
    assert rows._where is None
    made.append(torch.zeros(1))
    rows.idle_bytes()
    assert rows.idle_bytes() > 0
    resting_rows._ALL.rest()
    assert rows._where is not None and len(rows._rows) == 0 and len(rows) == 4 and bool(rows)
    back = list(rows)                                      # any touch reads them back
    assert rows._where is None and len(back) == 4
    for was, now in zip(made, back):
        assert was.dtype == now.dtype and was.shape == now.shape and torch.equal(was, now)


def test_a_real_network_checks_itself_the_same_after_its_rows_rested():
    from behemoth_eye.pairs.fronts import VECTOR
    from behemoth_eye.pairs.pop_net import PopNet
    net = PopNet("rows_rest_test", 2, kind=VECTOR, device="cpu", width=8)
    draw = torch.Generator().manual_seed(3)
    for _ in range(6):
        x = torch.randn(16, 8, generator=draw)
        spread = torch.nn.functional.one_hot((x[:, 0] > 0).long(), 2).float()
        net.learn(x, spread)
        net.hold(x, spread)                                    # held back to check itself on, as the Eye holds them
    assert isinstance(net.held_x, RestingRows) and len(net.held_x) > 0
    before, count = net.check(), len(net.held_x)
    for rows in (net.held_x, net.held_t):
        rows.idle_bytes()
        rows.idle_bytes()
        assert rows.rest() > 0
    assert len(net.held_x) == count and net.check() == before
