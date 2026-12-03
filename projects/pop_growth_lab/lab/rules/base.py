# WARP3/projects/pop_growth_lab/lab/rules/base.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/rules/base.py
#  Used by   : every rule in lab/rules/, lab/long_run.py, tests.
#  Uses      : lab/grow.py (grow), lab/ways/born_reading_and_heard.py (probe_loss), behemoth_eye/pairs/importance.py
#              (removal), pairs/pop_source.py (reset_for_edits), pairs/node_reading.py (active, node_outputs),
#              pairs/revive.py (active_count); adaptive_layers.automation (ControllerContext); torch.
#  Description:
#    WHAT A RULE IS: a way of running a network over a long stretch of teaching - when it grows a node, how, and
#    when it takes one out. The first bench tries one node; this one tries a rule. After every stretch of batches
#    the rule has its turn (`turn`) and may grow or remove, always through the network's own guard and edits.
#    Helpers here: the loss on the probe, each node's share of the answer, what silencing a node costs, how hard
#    the loss pulls on the nodes it has against a new one, and one node taken out.
#  User intention (Andrew, 2026-11-27 13:11): "all of it"; 13:45: "then keep building".
# ============================================================================
"""The shape of a rule over time, and what rules measure and do."""
from __future__ import annotations

import torch

from behemoth_eye.pairs import pop_source as pop
from behemoth_eye.pairs.importance import removal
from behemoth_eye.pairs.node_reading import active, node_outputs
from behemoth_eye.pairs.revive import active_count

from ..grow import grow
from ..ways.base import next_level, pulls
from ..ways.born_reading_and_heard import probe_loss


def shares(net) -> dict:
    """Intention: each active node's share of what the answer hears, on the probe's batches - {(level, index): share}."""
    entries = net.probe.batches()
    if not entries:
        return {}
    _features, levels, _logits = node_outputs(net.model, entries[0][0])
    bank, weight, parts = int(net.model.node_bank_size), net.model.classifier.weight.detach(), {}
    for at in range(int(net.model.max_levels)):
        for node in active(net.model, at):
            column = at * bank + node
            if column < weight.shape[1]:
                parts[(at, node)] = float(weight[:, column].norm()) * float(levels[at][:, node].detach().abs().mean())
    whole = sum(parts.values())
    return {key: value / whole for key, value in parts.items()} if whole > 0 else parts


def silence_cost(net, level: int, index: int) -> float:
    """Intention: how much the probe's loss rises with this node's outgoing weights at nought (put back after)."""
    entries = net.probe.batches()
    weight = net.model.classifier.weight
    column = level * int(net.model.node_bank_size) + index
    before = probe_loss(net.model, entries)
    with torch.no_grad():
        was = weight[:, column].clone()
        weight[:, column].zero_()
        cost = probe_loss(net.model, entries) - before
        weight[:, column] = was
    return cost


def pull_on_new_against_old(net) -> tuple:
    """Intention: (how hard the loss pulls on a new node of the next level, the hardest it pulls on the incoming
    weights of any node it has) - both from the probe's batches."""
    entries = net.probe.batches()
    values, _left, _right = pulls(net.model, entries, next_level(net.model))
    new = float(values[0]) if values is not None and values.numel() else 0.0
    model, was = net.model, net.model.training
    model.train(False)
    model.zero_grad(set_to_none=True)
    try:
        with torch.enable_grad():
            for inputs, loss_of, *_ in entries:
                loss_of(model(inputs)).backward()
        old = 0.0
        for at in range(int(model.max_levels)):
            rows = model.level_zero.weight if at == 0 else model.level_weights[at - 1]
            if rows.grad is not None and active(model, at):
                old = max(old, float(rows.grad[active(model, at)].norm(dim=1).max()))
    finally:
        model.zero_grad(set_to_none=True)
        model.train(was)
    return new, old


def fresh_picture(net) -> bool:
    """Intention: the network's picture of its own nodes and groups made now; False with no batch to read it from."""
    if not net.probe.batches():
        return False
    net.logits(net.probe.batches()[0][0])
    net.model._build_graph_state()
    return True


def take_out(net, level: int, index: int) -> bool:
    """Intention: one node removed through the network's own guard and edit, as pop_net removes one; whether it went."""
    if active_count(net.model) <= 1 or not fresh_picture(net):
        return False
    proposal = removal(net.model, level, index)
    return proposal is not None and judged_edit(net, proposal)


def judged_edit(net, proposal) -> bool:
    """Intention: any edit the network's controller knows (prune, merge, pull ...) asked of its guard and applied;
    whether it was made. The guard's reason for a refusal is counted (lab/grow.py REFUSED)."""
    from adaptive_layers.automation import ControllerContext
    from ..grow import REFUSED
    context = ControllerContext(epoch=net.epoch, train_loss=float(net.running["loss"]),
                                val_loss=float(net.last_val.get("loss", 0.0)),
                                train_accuracy=float(net.running["accuracy"]),
                                val_accuracy=float(net.last_val.get("accuracy", 0.0)))
    decision = net.controller.bundle.validation.validate(proposal, context)
    if not decision.accepted:
        REFUSED[f"{proposal.action}: {getattr(decision, 'reason', '')}"] += 1
        return False
    result = net.model.apply_edit(proposal)
    if result is None:
        return False
    pop.reset_for_edits(net.model, net.optimizer, [result])
    return True


class Rule:
    """Intention: one rule. `name` is how it is called in the table; `grew` and `removed` count what it did."""

    name = ""

    def setup(self, net) -> None:
        """Intention: before the teaching - by default the network is held from growing by itself, so only the rule changes it."""
        net.growth_held = True
        self.grew, self.removed, self.last = 0, 0, None

    def turn(self, net) -> None:
        """Intention: the rule's turn after a stretch of teaching - each rule's own."""

    def grow_one(self, net, way) -> bool:
        """Intention: one node grown the given way; counted when it went in."""
        went = bool(grow(net, way).get("grown"))
        self.grew += int(went)
        return went

    def stalled(self, net) -> bool:
        """Intention: whether the probe's loss is no lower than at the rule's last turn."""
        now = probe_loss(net.model, net.probe.batches())
        before, self.last = self.last, now
        return before is not None and now >= before
