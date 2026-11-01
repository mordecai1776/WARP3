# WARP2/projects/behemoth_eye/pairs/tests/test_removal_event_identity.py
# Pathway   : Eye / task-driven removal / applied node identity reporting.
# Used by   : pytest.
# Uses      : pairs/pop_net.py, fronts.py; torch, types; native EditProposal.
# Description: a native prune's node_id must survive in removal diagnostics.
# User intention: keep learned node connections traceable through real edits.
"""A real native edit supplies its identity under node_id, not retired_node_id."""
from types import SimpleNamespace

import torch

from projects.behemoth_eye.pairs import pop_net as module
from projects.behemoth_eye.pairs.fronts import VECTOR
from projects.behemoth_eye.pairs.pop_net import PopNet


def test_task_removal_report_preserves_native_prune_node_id(monkeypatch):
    """Intention: the actual model's retired slot is named in the task-removal event."""
    from adaptive_layers.group_graph import EditProposal

    torch.manual_seed(367)
    net = PopNet("test:removal-receipt", 2, VECTOR, "cpu", width=8)
    model = net.model
    model._build_graph_state()
    group = next(iter(model.last_graph_state.groups.values()))
    added = model.apply_edit(EditProposal("add_node", group.group_id, 0, 1., "test", {}))
    assert added is not None
    node_id = added["node_id"]
    level, slot = (int(p) for p in node_id.replace("L", "").split("_N"))
    model._build_graph_state()
    monkeypatch.setattr(net.importance, "least", lambda model: [(0., level, slot)])
    monkeypatch.setattr(module, "removal", lambda *args: EditProposal(
        "prune_node", "no-group", level, 1., "test", {"target_node_id": node_id}))
    monkeypatch.setattr(net.controller.bundle, "validation", SimpleNamespace(
        validate=lambda *args: SimpleNamespace(accepted=True)))
    net._offer_removals()
    assert float(model.active_mask[level, slot]) == 0.
    report = [r for r in net.events if r.get("type") == "removed_as_least_needed"][-1]
    assert report["count"] == 1 and report["nodes"] == [node_id]
