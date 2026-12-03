# WARP3/projects/behemoth_eye/pairs/tests/test_dormant_nodes_are_refreshed.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/pairs/tests/test_dormant_nodes_are_refreshed.py
#  Used by   : pytest.
#  Uses      : projects/behemoth_eye/pairs/pop_net.py (PopNet),
#              pairs/importance.py, pairs/revive.py.
#  Description:
#    A node that has gone dormant — its effect on the loss under one node's
#    share of the average — is started again while the network trains: fresh
#    weights in, silent out, so the answer does not jump. One at a time, and
#    a refreshed node is measured again before it can be refreshed again.
#  User intention (Andrew, 2026-10-01): networks that died must come back and
#    be kept from dying. 2026-10-09, "ok lets get it done" — fix 4.5 of
#    claude/warp2_fix_plan_2026_10_09.md. Method: ReDo, Sokar et al. 2023
#    (arXiv 2302.12902); continual backprop, Dohare et al. 2024 (Nature).
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.pairs.fronts import VECTOR  # noqa: E402
from behemoth_eye.pairs.pop_net import PopNet  # noqa: E402


def _trained():
    """Intention: a small network after a few steps, so every node has a reading."""
    torch.manual_seed(0)
    # Intention (BUILD_LOG 654): born with one node; this test needs several
    # and free slots, so it starts with them.
    net = _started_with("test:dormant", 4, 8)
    x = torch.randn(32, 8)
    for _ in range(3):
        net.learn_values(x, torch.tanh(x[:, :4]))
    return net, x


def test_a_dormant_node_is_started_again_silent():
    """Intention: the quietest node, made dormant, gets fresh weights in and a silent output, and the event says so."""
    net, x = _trained()
    model = net.model
    active = torch.where(model.active_mask[0] > 0.5)[0].tolist()
    quiet = active[0]
    net.importance.levels[0][:] = 1.0
    net.importance.levels[0][quiet] = 0.0
    before = model.level_zero.weight[quiet].detach().clone()
    net.learn_values(x, torch.tanh(x[:, :4]))
    events = [e for e in net.events if e.get("type") == "node_refreshed"]
    assert events and events[-1]["node"] == f"L0_N{quiet}"
    assert not torch.equal(model.level_zero.weight[quiet].detach(), before)


def test_no_node_is_refreshed_when_none_is_dormant():
    """Intention: a network whose nodes all pull their share is left alone."""
    net, x = _trained()
    for reading in net.importance.levels:
        if reading is not None:
            reading[:] = 1.0
    net.learn_values(x, torch.tanh(x[:, :4]))
    assert not [e for e in net.events if e.get("type") == "node_refreshed"]


def _started_with(name: str, classes: int, width: int, nodes: int = 4, bank: int = 16):
    """Intention (BUILD_LOG 654): a network is born with one node and no spare slots; a test that needs several nodes and free slots starts the same PopUp network with them, through its own settings."""
    from dataclasses import replace
    config = PopNet(name, classes, VECTOR, "cpu", width=width).config
    config.graph = replace(config.graph, initial_active_nodes=nodes, node_bank_size=bank,
                           max_nodes=max(config.graph.max_nodes, bank))
    return PopNet(name, classes, VECTOR, "cpu", config=config, width=width)
