# WARP2/projects/behemoth_eye/pairs/tests/test_the_stop_files_its_probe_loss.py
# Pathway   : Eye / task-driven removal / the probe loss filed beside the harm.
# Used by   : pytest; CHECK_FIXES.bat.
# Uses      : pairs/task_guard.py (probe_loss, TaskEffectGuard), pairs/pop_net.py,
#             fronts.py; torch, types; native EditProposal, ValidationDecision.
# Description: the guard files, beside the harm it measured, the probe's own
#              loss before the edit; the removal pass carries that loss on the
#              node it stopped at, so harm and loss read off one row
#              (BUILD_LOG 1098, Muse-1073's question).
# User intention: keep everything, and judge by measurement — a number the
#              guard measured is filed, not thrown away or made up.
"""The stopped node's row carries the probe loss beside its harm."""
from types import SimpleNamespace

import torch

from projects.behemoth_eye.pairs import pop_net as module
from projects.behemoth_eye.pairs import task_guard
from projects.behemoth_eye.pairs.fronts import VECTOR
from projects.behemoth_eye.pairs.pop_net import PopNet


class _Net:
    """Intention: the least a guard reads from its network — a probe with two batches and a batch count."""

    def __init__(self):
        self.probe = [0, 1]
        self.batches = 10


def test_probe_loss_is_the_mean_of_what_was_read():
    """Intention: the mean of the losses read; an unread batch (None) is left out; nothing read gives None."""
    assert task_guard.probe_loss([1.0, 2.0, None]) == 1.5
    assert task_guard.probe_loss([None]) is None


def test_the_guard_files_the_probe_loss_beside_the_harm(monkeypatch):
    """Intention: both a refused and a passed edit carry "probe_loss" (the loss before) beside "harm"."""
    from adaptive_layers.group_graph import EditProposal, ValidationDecision
    net = _Net()
    tested = SimpleNamespace(validate=lambda p, c: ValidationDecision(validation_score=1.0, reason="ok"))
    guard = task_guard.TaskEffectGuard(net, tested)
    proposal = EditProposal("prune_node", "g", 0, 1., "test", {"target_node_id": "L0_N1"})
    monkeypatch.setattr(guard, "_tried", lambda p: ([1.0, 2.0], [1.1, 2.2]))
    worse = guard._judged(proposal, None)
    assert not worse.accepted
    assert abs(worse.metrics["harm"] - 0.1) < 1e-9 and worse.metrics["probe_loss"] == 1.5
    guard.held_back.clear()
    monkeypatch.setattr(guard, "_tried", lambda p: ([1.0, 2.0], [1.0, 2.0]))
    same = guard._judged(proposal, None)
    assert same.accepted and same.metrics["probe_loss"] == 1.5


def test_the_stopped_node_carries_its_probe_loss(monkeypatch):
    """Intention: the node the removal pass stopped at files the probe loss the guard gave, beside its harm."""
    from adaptive_layers.group_graph import EditProposal
    torch.manual_seed(1098)
    net = PopNet("test:stop-loss", 2, VECTOR, "cpu", width=8)
    model = net.model
    model._build_graph_state()
    group = next(iter(model.last_graph_state.groups.values()))
    added = model.apply_edit(EditProposal("add_node", group.group_id, 0, 1., "test", {}))
    model._build_graph_state()
    born = "L0_N0" if added["node_id"] != "L0_N0" else "L0_N1"
    slot = lambda n: tuple(int(p) for p in n.replace("L", "").split("_N"))
    monkeypatch.setattr(net.importance, "least", lambda m: [(0., *slot(added["node_id"])), (0., *slot(born))])
    monkeypatch.setattr(module, "removal", lambda m, level, index: EditProposal(
        "prune_node", "no-group", level, 1., "test", {"target_node_id": "L%d_N%d" % (level, index)}))
    answers = iter([SimpleNamespace(accepted=True, metrics={"harm": 0.0, "probe_loss": 1.4}, reason="ok"),
                    SimpleNamespace(accepted=False, metrics={"harm": 0.001, "probe_loss": 1.4}, reason="worse")])
    monkeypatch.setattr(net.controller.bundle, "validation", SimpleNamespace(validate=lambda *a: next(answers)))
    monkeypatch.setattr(module, "active_count", lambda m: 5)
    net._offer_removals()
    report = [r for r in net.events if r.get("type") == "removed_as_least_needed"][-1]
    assert report["stopped_at"] == {"node": born, "harm": 0.001, "probe_loss": 1.4, "reason": "worse"}
