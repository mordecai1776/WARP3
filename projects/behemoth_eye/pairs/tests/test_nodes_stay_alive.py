# WARP2/projects/behemoth_eye/pairs/tests/test_nodes_stay_alive.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/pairs/tests/test_nodes_stay_alive.py
#  Used by   : pytest.
#  Uses      : projects/behemoth_eye/pairs (PopNet, node_birth, revive); torch.
#  Description:
#    A node the growth controller adds or pushes must be able to learn, and a
#    network saved with dead-born nodes must come back alive when loaded.
#  User intention (Andrew, 2026-10-01): the pictures came out grey and the
#    master did not work because the pop networks had died; fix it and build
#    the prevention in so it cannot happen again.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.pairs.fronts import VECTOR  # noqa: E402
from behemoth_eye.pairs.node_birth import reset_for_edits  # noqa: E402
from behemoth_eye.pairs.pop_net import PopNet  # noqa: E402
from behemoth_eye.pairs.revive import dead_nodes  # noqa: E402


def _net() -> PopNet:
    """Intention: a small value network, named so it starts the same every run."""
    # Intention (BUILD_LOG 654): born with one node; this test needs several
    # and free slots, so it starts with them.
    net = _started_with("test:alive", 4, 8)
    return net


def _free_slot(model, level: int) -> int:
    """Intention: an inactive node slot on a level, to grow into.

    (BUILD_LOG 654: a network is born with no spare slot, so a test that
    needs one starts its network with them — _started_with.)
    """
    free = torch.where(model.active_mask[level] <= 0.5)[0]
    if free.numel():
        return int(free[0])
    raise LookupError("no free slot: start the network with free slots (_started_with)")


def _with_a_free_slot(net) -> None:
    """Intention: the test's network is started with free slots (_started_with), so this only checks one is there."""
    _free_slot(net.model, 0)


def test_a_grown_node_keeps_the_weights_the_edit_gave_it():
    """Intention: after an add_node event, the node's incoming row is not zero (it was, before 2026-10-01)."""
    net = _net()
    _with_a_free_slot(net)
    model = net.model
    index = _free_slot(model, 0)
    model._activate_node(0, index)
    with torch.no_grad():
        model.level_zero.weight[index].fill_(0.25)
    reset_for_edits(model, net.optimizer, [{"action": "add_node", "node_id": f"L0_N{index}"}])
    assert float(model.level_zero.weight[index].abs().sum()) > 0.0
    assert dead_nodes(model) == []


def test_a_grown_node_starts_silent_and_then_learns():
    """Intention: its output column starts at zero (no jump), and training moves it."""
    net = _net()
    _with_a_free_slot(net)
    model = net.model
    index = _free_slot(model, 0)
    model._activate_node(0, index)
    with torch.no_grad():
        model.level_zero.weight[index].normal_(0.0, 0.5)
    reset_for_edits(model, net.optimizer, [{"action": "add_node", "node_id": f"L0_N{index}"}])
    column = model.classifier.weight[:, index]
    assert float(column.abs().sum()) == 0.0
    torch.manual_seed(0)
    x = torch.randn(32, 8)
    for _ in range(20):
        net.learn_values(x, torch.tanh(x[:, :4]))
    assert float(net.model.classifier.weight[:, index].abs().sum()) > 0.0


def test_a_network_saved_with_dead_nodes_comes_back_alive():
    """Intention: restore finds nodes with nothing coming in and nothing going out (no gradient can reach them) and starts them again, and says so."""
    net = _net()
    model = net.model
    alive = torch.where(model.active_mask[0] > 0.5)[0][:3].tolist()
    with torch.no_grad():
        for index in alive:
            model.level_zero.weight[index].zero_()
            model.level_zero.bias[index].zero_()
            model.classifier.weight[:, index].zero_()
    assert len(dead_nodes(model)) == 3
    back = PopNet.restore(net.kept(), "cpu")
    assert dead_nodes(back.model) == []
    said = [e for e in back.events if e.get("type") == "nodes_revived"]
    assert said and said[0]["count"] == 3


def test_a_network_left_with_no_nodes_gets_one_and_learns_again():
    """Intention (measured 2026-10-03): the live master's inverse network had 0 active nodes and every learn failed ("does not require grad"); it gets one entry node back and learns."""
    net = _net()
    for level in range(int(net.model.max_levels)):
        for index in torch.where(net.model.active_mask[level] > 0.5)[0].tolist():
            net.model._deactivate_node(level, index)
    assert int((net.model.active_mask > 0.5).sum()) == 0
    x = torch.randn(6, 8)
    targets = torch.softmax(torch.randn(6, 4), dim=1)
    net.learn(x, targets)
    assert int((net.model.active_mask > 0.5).sum()) == 1
    assert any(e.get("type") == "started_from_no_nodes" for e in net.events)
    for level in range(int(net.model.max_levels)):
        for index in torch.where(net.model.active_mask[level] > 0.5)[0].tolist():
            net.model._deactivate_node(level, index)
    back = PopNet.restore(net.kept(), "cpu")
    assert int((back.model.active_mask > 0.5).sum()) == 1


def test_removal_never_takes_the_last_node(monkeypatch):
    """Intention: the least-needed nodes may go, but never the last one."""
    net = _net()
    active = [(level, index) for level in range(int(net.model.max_levels))
              for index in torch.where(net.model.active_mask[level] > 0.5)[0].tolist()]
    monkeypatch.setattr(net.importance, "least", lambda model: [(0.0, level, index) for level, index in active])
    monkeypatch.setattr(net.controller.bundle.validation, "validate",
                        lambda proposal, context: type("Accepted", (), {"accepted": True})())
    net._offer_removals()
    assert int((net.model.active_mask > 0.5).sum()) >= 1


def _started_with(name: str, classes: int, width: int, nodes: int = 4, bank: int = 16):
    """Intention (BUILD_LOG 654): a network is born with one node and no spare slots; a test that needs several nodes and free slots starts the same PopUp network with them, through its own settings."""
    from dataclasses import replace
    config = PopNet(name, classes, VECTOR, "cpu", width=width).config
    config.graph = replace(config.graph, initial_active_nodes=nodes, node_bank_size=bank,
                           max_nodes=max(config.graph.max_nodes, bank))
    return PopNet(name, classes, VECTOR, "cpu", config=config, width=width)
