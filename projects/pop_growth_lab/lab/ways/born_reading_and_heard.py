# WARP3/projects/pop_growth_lab/lab/ways/born_reading_and_heard.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/ways/born_reading_and_heard.py
#  Used by   : lab/ways/__init__ (found by itself), lab/ways/best_of_a_few.py.
#  Uses      : lab/ways/born_reading.py, lab/ways/base.py; behemoth_eye/pairs/task_guard.py (_losses); torch.
#  Description:
#    BORN READING, AND HEARD AT ONCE. As born_reading, and then the answer's weights for the new node are set, not
#    left at nought: along the loss's own pull on that one column (worked out with the node now reading), by the
#    step that lowers the probe's loss most - found by trying the step doubled and halved until neither is better.
#    No step is used if none lowers the loss. So the node is useful from its first step, by measure.
#  User intention (Andrew, 2026-11-27 00:39/00:50); Claude's idea to be tested.
# ============================================================================
"""Wired to what is wrong, and its outgoing weights set by the step that cuts the probe's loss most."""
from __future__ import annotations

import torch

from behemoth_eye.pairs.node_reading import node_outputs
from behemoth_eye.pairs.task_guard import _losses

from .base import column_of
from .born_reading import BornReading


def probe_loss(model, entries: list) -> float:
    """Intention: the loss on the probe's batches now."""
    found = [x for x in _losses(model, entries) if x is not None]
    return sum(found) / len(found) if found else float("inf")


def column_pull(model, entries: list, level: int, index: int):
    """Intention: the loss's pull on this node's outgoing weights - the sum over the probe of (error at the
    answer) x (what the node gives out)."""
    total = None
    for inputs, loss_of, *_ in entries:
        _features, levels, logits = node_outputs(model, inputs)
        logits = logits.detach().requires_grad_(True)
        with torch.enable_grad():
            error = torch.autograd.grad(loss_of(logits), logits)[0]
        piece = error.detach().T @ levels[level][:, index].detach()
        total = piece if total is None else total + piece
    return total


def hear(model, entries: list, level: int, index: int) -> float:
    """Intention: the node's outgoing weights set against the pull, by the best step found; the loss it gave."""
    pull = column_pull(model, entries, level, index)
    column = column_of(model, level, index)
    weight = model.classifier.weight
    best, best_step = probe_loss(model, entries), 0.0
    if pull is None or float(pull.norm()) == 0.0:
        return best

    def loss_at(step: float) -> float:
        """Intention: the probe's loss with the column set by this step against the pull."""
        with torch.no_grad():
            weight[:, column] = -step * pull.to(weight.device)
        return probe_loss(model, entries)
    step = 1.0 / float(pull.norm())
    now = loss_at(step)
    if now < best:
        while now < best:                      # better: keep doubling until it is not
            best, best_step = now, step
            step *= 2
            now = loss_at(step)
    else:
        while now >= best and step > torch.finfo(torch.float32).eps:   # not better: halve until it is
            step /= 2
            now = loss_at(step)
        if now < best:
            best, best_step = now, step
    loss_at(best_step)
    return best


class BornReadingAndHeard(BornReading):
    """Intention: born reading what is wrong, and its outgoing weights set by measure."""

    name = "born_reading_and_heard"

    def start(self, model, level: int, index: int, entries: list) -> None:
        """Intention: wire it, then let the answer hear it by the best step."""
        super().start(model, level, index, entries)
        hear(model, entries, level, index)
