# WARP3/projects/pop_growth_lab/lab/measure.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/measure.py
#  Used by   : lab/run.py, tests.
#  Uses      : lab/stuck.py (ROWS, batch_seed), behemoth_eye/pairs/node_reading.py (node_outputs, active),
#              pairs/targets.py (soft_loss); torch.
#  Description:
#    WHAT A WAY IS MEASURED BY. On batches the network never saw (the same for every way): the loss and how many
#    it gets right. Taken just before the node, just after it is born (did the answer change), and after each
#    stretch of teaching on the same batches for every way. And how much of the answer the new node carries at
#    the end: its part of what the answer's last layer hears, among all nodes.
#  User intention (Andrew, 2026-11-27 00:50): "test as many ideas as we can" - by one measure, the same for all.
# ============================================================================
"""The same unseen batches for every way: the loss at birth, the loss as it learns, and what the node carries."""
from __future__ import annotations

import torch

from behemoth_eye.pairs.node_reading import active, node_outputs
from behemoth_eye.pairs.targets import soft_loss

from .stuck import ROWS, batch_seed


def unseen(net, task, seed: int) -> dict:
    """Intention: the loss and the share right on a batch made from a seed no teaching batch uses."""
    inputs, spread = task.batch(ROWS * 2 ** 2, -batch_seed(seed, 1))
    inputs, spread = inputs.to(net.device), spread.to(net.device)
    was = net.model.training
    net.model.train(False)
    try:
        with torch.no_grad():
            logits = net.logits(inputs).float().to(spread.device)
        right = float((logits.argmax(1) == spread.argmax(1)).float().mean())
        return {"loss": float(soft_loss(logits, spread)), "right": right}
    finally:
        net.model.train(was)


def carried(net, task, seed: int, level: int, index: int) -> float:
    """Intention: the new node's part of what the answer hears - (how big its outgoing weights are) x (how much
    it gives out, on the whole), as a share of the same over every active node."""
    inputs, _spread = task.batch(ROWS, -batch_seed(seed, 2))
    _features, levels, _logits = node_outputs(net.model, inputs.to(net.device))
    bank, weight, parts = int(net.model.node_bank_size), net.model.classifier.weight.detach(), {}
    for at in range(int(net.model.max_levels)):
        for node in active(net.model, at):
            column = at * bank + node
            if column < weight.shape[1]:
                parts[(at, node)] = float(weight[:, column].norm()) * float(levels[at][:, node].abs().mean())
    whole = sum(parts.values())
    return parts.get((level, index), 0.0) / whole if whole > 0 else 0.0


def taught(net, task, seed: int, start: int, stretches: int, stretch: int, hook=None) -> list:
    """Intention: the network taught on, the same batches for every way, measured on the unseen batch after each
    stretch; the measures in order."""
    seen, number = [], start
    for _ in range(stretches):
        for _ in range(stretch):
            if hook is not None:
                hook(number - start, stretches * stretch)        # a way that brings its node in over the teaching
            inputs, spread = task.batch(ROWS, batch_seed(seed, number))
            net.learn(inputs.to(net.device), spread.to(net.device))
            number += 1
        seen.append(unseen(net, task, seed))
    return seen
