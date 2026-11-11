# WARP2/projects/behemoth_eye/pairs/tests/test_the_guard_checks_its_own_network.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/pairs/tests/test_the_guard_checks_its_own_network.py
#  Used by   : pytest; WARP2/CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/pairs (PopNet, task_guard); torch;
#              (stdlib) weakref.
#  Description:
#    A pop network whose edit guard was left pointing at a network that is
#    gone (a let-go checkpoint copy) points it back at itself before its own
#    turns, so its edits are checked and the step does not crash.
#  User intention (Andrew, 2026-10-01): "the ability should be the measure";
#    every edit is tried against the task. BUILD_LOG 1057 (live train_eye
#    child 14040, 2026-11-01: "'NoneType' object has no attribute 'probe'").
# ============================================================================
from __future__ import annotations

import sys
import weakref
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.pairs.fronts import VECTOR  # noqa: E402
from behemoth_eye.pairs.pop_net import PopNet  # noqa: E402
from behemoth_eye.pairs.task_guard import TaskEffectGuard  # noqa: E402


class _Gone:
    """Intention: a stand-in for a let-go copy of the network, so a weak hold on it reads None."""


def _dead_hold():
    """Intention: a weak reference whose object is already gone, as the live guard had."""
    gone = _Gone()
    hold = weakref.ref(gone)
    del gone
    assert hold() is None
    return hold


def test_a_guard_left_on_a_gone_network_is_pointed_back_and_learning_goes_on():
    """Intention: past the first epoch, with the guard's network gone, batches still learn and the guard checks this network."""
    torch.manual_seed(0)
    net = PopNet("test:guard_follows", 4, VECTOR, "cpu", width=8)
    x = torch.randn(64, 8)
    for _ in range(4):
        net.learn_values(x, torch.tanh(x[:, :4]))
    net.epoch = 2
    guard = net.controller.bundle.validation
    assert isinstance(guard, TaskEffectGuard)
    guard._net = _dead_hold()
    for _ in range(6):
        net.learn_values(x, torch.tanh(x[:, :4]))
    assert net.controller.bundle.validation.net is net


def test_the_epoch_turn_points_the_guard_back_too():
    """Intention: the epoch pass (removals and growth asked through the guard) also checks this network."""
    torch.manual_seed(1)
    net = PopNet("test:guard_follows_epoch", 4, VECTOR, "cpu", width=8)
    x = torch.randn(64, 8)
    for _ in range(4):
        net.learn_values(x, torch.tanh(x[:, :4]))
    net.controller.bundle.validation._net = _dead_hold()
    net._epoch_turn()
    assert net.controller.bundle.validation.net is net
