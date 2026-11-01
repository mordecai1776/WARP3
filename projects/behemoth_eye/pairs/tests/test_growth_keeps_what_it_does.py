# WARP2/projects/behemoth_eye/pairs/tests/test_growth_keeps_what_it_does.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/pairs/tests/test_growth_keeps_what_it_does.py
#  Used by   : pytest.
#  Uses      : projects/behemoth_eye/pairs/pop_net.py (PopNet._rebuild);
#              adaptive_layers group_graph.EditProposal.
#  Description:
#    A network grown wider (a bigger node bank with a new node) or deeper (a
#    new level with a pushed node) answers exactly as it did the moment
#    before: growth adds room, it does not change what was learned.
#  User intention: never lose what was learned. 2026-10-09, "ok lets get it
#    done" — fix 4.6 of claude/warp2_fix_plan_2026_10_09.md (measured: it
#    already holds; this keeps it held). Method: Net2Net, Chen et al. 2016
#    (arXiv 1511.05641) — function-preserving growth.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import pytest
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.pairs.fronts import VECTOR  # noqa: E402
from behemoth_eye.pairs.pop_net import PopNet  # noqa: E402


@pytest.mark.parametrize("action", ["add_node", "push_node"])
def test_a_rebuilt_network_answers_as_before(action):
    """Intention: wider for add_node, deeper for push_node; the answers do not move."""
    from adaptive_layers.group_graph import EditProposal
    torch.manual_seed(0)
    net = PopNet("test:grow", 4, VECTOR, "cpu", width=8)
    x = torch.randn(32, 8)
    for _ in range(5):
        net.learn_values(x, torch.tanh(x[:, :4]))
    net.model.eval()
    with torch.no_grad():
        before = net.model(x).clone()
    net.model._build_graph_state()
    group = next(iter(net.model.last_graph_state.groups.values()))
    graph = net.config.graph
    said = net._rebuild({"proposal": EditProposal(action=action, group_id=group.group_id, level=0, score=1.0,
                                                  reason="test", payload={}),
                         "plan": {"target_node_bank_size": graph.node_bank_size * 2,
                                  "target_max_levels": graph.max_levels + 1}})
    assert said["type"] == "model_rebuilt"
    net.model.eval()
    with torch.no_grad():
        assert torch.allclose(net.model(x), before, atol=1e-6)
