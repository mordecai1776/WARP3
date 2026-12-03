# WARP3/projects/behemoth_eye/pairs/tests/test_edits_keep_ability.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/pairs/tests/test_edits_keep_ability.py
#  Used by   : pytest.
#  Uses      : projects/behemoth_eye/pairs (PopNet, task_guard, ability_probe); torch.
#  Description:
#    The pop network's edits are judged by ability: an edit that makes the
#    task worse is refused, one that costs nothing goes through (so the
#    network can get smaller), and ability is measured on old batches too.
#  User intention (Andrew, 2026-10-01): "the ability should be the measure ...
#    it should prefer when smaller models do better." "The point of the pop
#    networks are to have the smallest networks for the job."
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.pairs.ability_probe import AbilityProbe  # noqa: E402
from behemoth_eye.pairs.fronts import VECTOR  # noqa: E402
from behemoth_eye.pairs.pop_net import PopNet  # noqa: E402
from behemoth_eye.pairs.task_guard import TaskEffectGuard  # noqa: E402


class _Edit:
    """Intention: a stand-in proposal — not growth, so the tested check passes it and the task decides."""
    action = "prune_node"
    group_id = "test"
    level = 0


def _taught() -> PopNet:
    """Intention: a small value network taught a plain rule long enough to have something to lose."""
    torch.manual_seed(0)
    net = PopNet("test:ability", 4, VECTOR, "cpu", width=8)
    x = torch.randn(64, 8)
    for _ in range(30):
        net.learn_values(x, torch.tanh(x[:, :4]))
    return net


def _guard(net) -> TaskEffectGuard:
    """Intention: the guard every PopNet now carries."""
    guard = net.controller.bundle.validation
    assert isinstance(guard, TaskEffectGuard)
    return guard


def test_an_edit_that_costs_ability_is_refused_and_the_network_is_put_back():
    """Intention: an 'edit' that silences the output is tried, refused, and leaves the weights exactly as they were."""
    net = _taught()
    before = net.model.classifier.weight.detach().clone()

    def hurt(_proposal):
        with torch.no_grad():
            net.model.classifier.weight.mul_(0.0)
        return {"action": "prune_node"}
    net.model.apply_edit = hurt
    decision = _guard(net).validate(_Edit(), _context())
    assert not decision.accepted
    assert torch.equal(net.model.classifier.weight.detach(), before)


def test_an_edit_that_costs_nothing_goes_through():
    """Intention: an edit with no effect on the task is accepted — smaller is preferred when it does as well."""
    net = _taught()
    net.model.apply_edit = lambda _proposal: {"action": "prune_node"}
    assert _guard(net).validate(_Edit(), _context()).accepted


def test_ability_is_measured_on_old_batches_as_well_as_recent_ones():
    """Intention: after many batches the probe still holds some from long ago (reservoir), not only the last few."""
    probe = AbilityProbe(each=4, seed=1)
    for step in range(200):
        probe.add(("batch", step))
    held = [entry[1] for entry in probe.batches()]
    assert {196, 197, 198, 199} <= set(held)
    assert any(step < 150 for step in held)


def _context():
    """Intention: the controller's context for a check, with no train/validation gap."""
    from adaptive_layers.automation import ControllerContext
    return ControllerContext(epoch=2, train_loss=0.1, val_loss=0.1, train_accuracy=0.5, val_accuracy=0.5)
