# WARP3/projects/behemoth_eye/eye/tests/test_settling_ends_at_its_turn.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_settling_ends_at_its_turn.py
#  Used by   : pytest.
#  Uses      : projects/behemoth_eye/eye (activation.ActivationLayer.settle, Eye._settle, turn_clock).
#  Description:
#    Teaching a new hidden pair (Eye._settle) and teaching the activation
#    layer to activate it (ActivationLayer.settle) stop at the turn's end,
#    keeping what they taught: each takes its first step, and with the turn
#    over takes no more however its loss or share still moves (the layer is
#    tested here; Eye._settle reads the same clock). Outside a
#    turn they go on as before. Measured 2026-11-01: train_eye's master sat
#    14+ minutes inside one look, every stack sample in these two loops.
#    BUILD_LOG 1001 (the turn's one clock).
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.activation import ActivationLayer  # noqa: E402
from behemoth_eye.eye.turn_clock import TurnClock  # noqa: E402


class _Creeping:
    """Intention: a layer whose share for "new" rises a little with every step and never reaches the even share."""

    def __init__(self, limit: int) -> None:
        self.classes = ["(rest)", "a", "b", "new"]
        self.steps, self.limit = 0, limit

    def read(self, rows):
        share = 0.01 + 0.0001 * min(self.steps, self.limit)
        return [{"(rest)": 0.9 - share, "a": 0.05, "b": 0.05, "new": share}]

    def learn_soft(self, state, spread, holdable=None):
        self.steps += 1


def _layer(limit: int) -> ActivationLayer:
    layer = ActivationLayer.__new__(ActivationLayer)
    layer.pair, layer.retired = _Creeping(limit), set()
    return layer


def test_activation_settle_stops_when_the_turn_is_over():
    layer = _layer(limit=10_000)
    ended = TurnClock(1e-9)
    while not ended.over():
        pass
    assert layer.settle(torch.zeros(4), "new", 1.0, clock=ended) == 1


def test_activation_settle_outside_a_turn_goes_on_while_it_rises():
    layer = _layer(limit=30)
    assert layer.settle(torch.zeros(4), "new", 1.0) == 31
