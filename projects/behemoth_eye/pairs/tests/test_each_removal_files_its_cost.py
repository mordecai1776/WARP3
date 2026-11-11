# WARP2/projects/behemoth_eye/pairs/tests/test_each_removal_files_its_cost.py
# Pathway   : Eye / task-driven removal / the cost of each removal filed.
# Used by   : pytest; CHECK_FIXES.bat.
# Uses      : pairs/pop_net.py, fronts.py; torch, types; native EditProposal.
# Description: the removal pass files, beside each removed node, the probe-loss
#              change the guard measured ("harm"), the node it stopped at with
#              that node's cost, and how many nodes are left (BUILD_LOG 1096).
# User intention: keep everything, and judge by measurement — so a claim that a
#              network grew more than it needed can be checked node by node
#              (Muse-1071's question; the guard already measures it).
"""The removal record carries each node's measured cost, where it stopped, and the count left."""
from types import SimpleNamespace

import torch

from projects.behemoth_eye.pairs import pop_net as module
from projects.behemoth_eye.pairs.fronts import VECTOR
from projects.behemoth_eye.pairs.pop_net import PopNet


def _net_with_one_extra():
    """Intention: a small vector network with one added node beside the one it was born with (level 0 holds two slots)."""
    from adaptive_layers.group_graph import EditProposal
    torch.manual_seed(1096)
    net = PopNet("test:removal-cost", 2, VECTOR, "cpu", width=8)
    model = net.model
    model._build_graph_state()
    group = next(iter(model.last_graph_state.groups.values()))
    added = model.apply_edit(EditProposal("add_node", group.group_id, 0, 1., "test", {}))
    assert added is not None
    model._build_graph_state()
    born = "L0_N0" if added["node_id"] != "L0_N0" else "L0_N1"
    return net, [added["node_id"], born]


def _slot(node_id):
    """Intention: (level, slot) from a native node id like L0_N3."""
    return tuple(int(p) for p in node_id.replace("L", "").split("_N"))


def test_each_removed_node_files_its_harm_and_the_stop(monkeypatch):
    """Intention: the first node passes with harm 0.0 and is removed; the second is refused with harm 0.25 — both numbers filed."""
    from adaptive_layers.group_graph import EditProposal
    net, ids = _net_with_one_extra()
    offers = [(0., *_slot(ids[0])), (0., *_slot(ids[1]))]
    monkeypatch.setattr(net.importance, "least", lambda model: offers)
    monkeypatch.setattr(module, "removal", lambda model, level, index: EditProposal(
        "prune_node", "no-group", level, 1., "test", {"target_node_id": "L%d_N%d" % (level, index)}))
    answers = iter([SimpleNamespace(accepted=True, metrics={"harm": 0.0}, reason="ok"),
                    SimpleNamespace(accepted=False, metrics={"harm": 0.25}, reason="task_effect_guard_made_the_task_worse")])
    monkeypatch.setattr(net.controller.bundle, "validation", SimpleNamespace(validate=lambda *a: next(answers)))
    # Intention: the count read as more than one, so the pass reaches the second offer (the last-node rule is not under test here).
    monkeypatch.setattr(module, "active_count", lambda model: 5)
    net._offer_removals()
    report = [r for r in net.events if r.get("type") == "removed_as_least_needed"][-1]
    assert report["nodes"] == [ids[0]]
    assert report["harm"] == [0.0]
    assert report["stopped_at"] == {"node": ids[1], "harm": 0.25, "reason": "task_effect_guard_made_the_task_worse"}
    assert report["left"] == 5


def test_an_untried_removal_files_no_number(monkeypatch):
    """Intention: when the guard could not try the edit on the task, the cost is filed as unknown (None), never invented."""
    from adaptive_layers.group_graph import EditProposal
    net, ids = _net_with_one_extra()
    monkeypatch.setattr(net.importance, "least", lambda model: [(0., *_slot(ids[0]))])
    monkeypatch.setattr(module, "removal", lambda model, level, index: EditProposal(
        "prune_node", "no-group", level, 1., "test", {"target_node_id": "L%d_N%d" % (level, index)}))
    monkeypatch.setattr(net.controller.bundle, "validation", SimpleNamespace(
        validate=lambda *a: SimpleNamespace(accepted=True)))
    net._offer_removals()
    report = [r for r in net.events if r.get("type") == "removed_as_least_needed"][-1]
    assert report["nodes"] == [ids[0]] and report["harm"] == [None] and report["stopped_at"] is None


def test_nothing_removed_files_nothing(monkeypatch):
    """Intention: a pass that removes nothing adds no record (unchanged), so the events do not fill with empty turns."""
    from adaptive_layers.group_graph import EditProposal
    net, ids = _net_with_one_extra()
    monkeypatch.setattr(net.importance, "least", lambda model: [(0., *_slot(ids[0]))])
    monkeypatch.setattr(module, "removal", lambda model, level, index: EditProposal(
        "prune_node", "no-group", level, 1., "test", {"target_node_id": "L%d_N%d" % (level, index)}))
    monkeypatch.setattr(net.controller.bundle, "validation", SimpleNamespace(
        validate=lambda *a: SimpleNamespace(accepted=False, metrics={"harm": 1.0}, reason="worse")))
    before = len([r for r in net.events if r.get("type") == "removed_as_least_needed"])
    net._offer_removals()
    assert len([r for r in net.events if r.get("type") == "removed_as_least_needed"]) == before
