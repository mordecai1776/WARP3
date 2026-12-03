# WARP3/projects/pop_growth_lab/lab/grow.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/grow.py
#  Used by   : lab/run.py, tests.
#  Uses      : behemoth_eye/pairs/pop_net.py (the network's own guard, edit and rebuild), pairs/pop_source.py
#              (reset_for_edits); adaptive_layers.automation (ControllerContext), adaptive_layers.model (_parse_node_id).
#  Description:
#    ONE NODE GROWN A WAY'S WAY, THROUGH THE NETWORK'S OWN DOOR. The steps are pop_net's own
#    (_grow_where_it_helps): the edit is asked of the network's guard, applied (or the network rebuilt bigger
#    when the edit needs it), the new node's optimizer memory cleared - and then, where pop_net would start the
#    node its one way, the way under test starts it.
#  User intention (Andrew, 2026-11-27 00:50): every idea tried on the real network, the real way.
# ============================================================================
"""A node added to a real PopNet as it adds one itself, started by the way under test."""
from __future__ import annotations

from collections import Counter

from behemoth_eye.pairs import pop_source as pop

# Intention (Andrew 2026-11-27 15:13: "do them all" - why the guard said no): every reason the network's guard
# gave for refusing a move, counted over the run, so it can be seen whether the guard is what keeps networks small.
REFUSED: Counter = Counter()


def grow(net, way, judged: bool = True) -> dict:
    """Intention: one node grown this way; {"grown": bool, "level", "index", "node", "why"}. `judged` False is for
    making a network to a shape before it is taught (lab/shapes.py): that is building, not an edit to a taught
    network, so the guard - which refuses growth by the gap between taught and held-back right answers, and lets
    one grow a step - is not asked. Every edit a way or a rule makes to a taught network is judged."""
    from adaptive_layers.automation import ControllerContext
    from adaptive_layers.model import _parse_node_id
    entries = net.probe.batches()
    if not entries:
        return {"grown": False, "why": "the probe holds no batches"}
    # the network's picture of its own nodes and groups is made at its epoch turn; a copy just given back has none,
    # so it is made now, from the network as it is (the same call the controller makes)
    net.logits(entries[0][0])
    net.model._build_graph_state()
    level = way.level(net.model, entries)
    proposal = way.proposal(net.model, level)
    if proposal is None:
        return {"grown": False, "why": "no edit can be asked for that level"}
    context = ControllerContext(epoch=net.epoch, train_loss=float(net.running["loss"]),
                                val_loss=float(net.last_val.get("loss", 0.0)),
                                train_accuracy=float(net.running["accuracy"]),
                                val_accuracy=float(net.last_val.get("accuracy", 0.0)))
    # the copy is held from growing so nothing but the way's one node changes it; the hold is lifted for this one
    # edit only, so the network's own guard judges it as it judges every edit
    net.growth_held = False
    try:
        decision = net.controller.bundle.validation.validate(proposal, context) if judged else None
    finally:
        net.growth_held = True
    if decision is not None and not decision.accepted:
        REFUSED[f"{proposal.action}: {getattr(decision, 'reason', '')}"] += 1
        return {"grown": False, "why": f"the network's guard refused the edit ({getattr(decision, 'reason', '')})"}
    born = []
    net._start_grown = lambda events: born.extend(str(e.get("node_id", "")) for e in events or [])   # the way starts it, not pop_net
    if net.model.requires_external_rebuild(proposal):
        said = net._rebuild({"proposal": proposal, "plan": net.model.plan_external_rebuild(proposal)})
        if said.get("type") != "model_rebuilt" or not born:
            return {"grown": False, "why": str(said.get("type") or said.get("reason"))}
        node = born[-1]
    else:
        result = net.model.apply_edit(proposal)
        if result is None:
            return {"grown": False, "why": "the edit was not applied"}
        pop.reset_for_edits(net.model, net.optimizer, [result])
        node = str(result.get("node_id", ""))
    at_level, index = _parse_node_id(node)
    way.start(net.model, at_level, index, entries)
    return {"grown": True, "level": at_level, "index": index, "node": node, "action": proposal.action}
