# WARP3/projects/behemoth_eye/pairs/tests/test_node_lifetimes.py
# Pathway   : Eye / paired-node identity / committed growth events.
# Used by   : pytest.
# Uses      : pairs/node_lifetimes.py; stdlib json, copy; pytest.
# Description: identity and checkpoint safety before learned links are attached.
# User intention: learn hierarchical connections without conflating reused nodes.
"""Passive registry tests, separate from production neural training."""
from copy import deepcopy
import json

import pytest

from projects.behemoth_eye.pairs.node_lifetimes import NodeLifetimes


@pytest.mark.parametrize("action", ["prune_node", "pull_node", "merge_groups", "split_group", "swap_dead_node"])
def test_actual_retirement_event_shapes_cannot_reuse_a_birth(action):
    """Intention: model.py's two retirement payload shapes get distinct replacement identities."""
    registry = NodeLifetimes("pair-uuid")
    before = registry.birth("normal", "L1_N0")
    other = registry.birth("inverse", "L1_N0")
    field = "node_id" if action in {"prune_node", "pull_node"} else "retired_node_id"
    receipt = registry.apply_events("normal", [{"type": "edit_applied", "action": action, field: "L1_N0"}])
    assert receipt == {"born": [], "retired": [before]}
    assert registry.birth("normal", "L1_N0") != before
    assert before in registry.retired and registry.identity("inverse", "L1_N0") == other


@pytest.mark.parametrize("action", ["add_node", "push_node"])
def test_births_ignore_reviews_and_use_committed_effects(action):
    """Intention: a favorable review cannot create a node before the actual effect."""
    registry = NodeLifetimes("pair-uuid")
    event = {"type": "edit_reviewed", "accepted": True, "action": action, "node_id": "L2_N3"}
    assert registry.apply_events("normal", [event]) == {"born": [], "retired": []}
    assert not registry.active
    event["type"] = "edit_applied"
    changed = registry.apply_events("normal", [event])
    assert changed["born"] == [registry.identity("normal", "L2_N3")]


def test_bad_event_batch_does_not_partially_retire_or_create():
    """Intention: reject a stale stream of events without changing accepted identities."""
    registry = NodeLifetimes("pair-uuid")
    registry.birth("normal", "L0_N0")
    before = registry.kept()
    with pytest.raises(ValueError):
        registry.apply_events("normal", [
            {"type": "edit_applied", "action": "prune_node", "node_id": "L0_N0"},
            {"type": "edit_applied", "action": "pull_node", "node_id": "L9_N99"}])
    assert registry.kept() == before


def test_checkpoint_retains_stream_levels_tombstones_and_never_reuses_counter():
    """Intention: JSON restore preserves births independently from names and slot reuse."""
    registry = NodeLifetimes("pair-uuid")
    normal = registry.birth("normal", "L0_N0")
    inverse = registry.birth("inverse", "L2_N3")
    registry.retire("normal", "L0_N0")
    back = NodeLifetimes.restore(json.loads(json.dumps(registry.kept())))
    assert back.kept() == registry.kept()
    assert back.identity("inverse", "L2_N3") == inverse
    assert back.birth("normal", "L0_N0") not in {normal, inverse}


@pytest.mark.parametrize("mutation", ["duplicate", "foreign", "future", "counter", "address", "form", "module"])
def test_corrupt_checkpoint_refused(mutation):
    """Intention: no ambiguous registry can silently supply identities to learned weights."""
    registry = NodeLifetimes("pair-uuid")
    registry.birth("normal", "L0_N0")
    kept = deepcopy(registry.kept())
    if mutation == "duplicate":
        kept["retired"] = [kept["active"][0]["birth"]]
    elif mutation == "foreign":
        kept["active"][0]["birth"] = "other/birth/0"
    elif mutation == "future":
        kept["active"][0]["birth"] = "pair-uuid/birth/9"
    elif mutation == "counter":
        kept["next_birth"] = True
    elif mutation == "address":
        kept["active"][0]["node_id"] = "L-1_N0"
    elif mutation == "module":
        kept["module_id"] = None
    else:
        kept["form"] = "unknown"
    with pytest.raises(ValueError):
        NodeLifetimes.restore(kept)


def test_unknown_committed_edit_refused_without_changing_births():
    """Intention: a future edit schema needs an explicit adapter, not guessed effects."""
    registry = NodeLifetimes("pair-uuid")
    registry.birth("normal", "L0_N0")
    before = registry.kept()
    with pytest.raises(ValueError):
        registry.apply_events("normal", [{"type": "edit_applied", "action": "unknown", "retired_node_id": "L0_N0"}])
    assert registry.kept() == before


def test_registry_consumes_actual_native_model_add_and_prune_receipts():
    """Intention: exercise actual model edit payloads without deciding or enabling live growth."""
    import torch
    from projects.behemoth_eye.pairs.fronts import VECTOR
    from projects.behemoth_eye.pairs.pop_net import PopNet
    from adaptive_layers.group_graph import EditProposal

    torch.manual_seed(365)
    net = PopNet("test:lifetime-receipts", 2, VECTOR, "cpu", width=8)
    model = net.model
    registry = NodeLifetimes("fresh-test-pair")
    for level in range(model.max_levels):
        for slot in torch.where(model.active_mask[level] > .5)[0].tolist():
            registry.birth("normal", f"L{level}_N{slot}")
    model._build_graph_state()
    group = next(iter(model.last_graph_state.groups.values()))
    result = model.apply_edit(EditProposal("add_node", group.group_id, 0, 1., "test", {}))
    assert result is not None, "fresh fixture must have a free bank slot"
    registry.apply_events("normal", [{"type": "edit_applied", **result}])
    born = registry.identity("normal", result["node_id"])
    model._build_graph_state()
    retired = model.apply_edit(EditProposal("prune_node", "no-group", 0, 1., "test",
                                           {"target_node_id": result["node_id"]}))
    assert retired is not None and retired["node_id"] == result["node_id"]
    registry.apply_events("normal", [{"type": "edit_applied", **retired}])
    assert born in registry.retired
    assert registry.birth("normal", result["node_id"]) != born
