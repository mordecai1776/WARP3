# WARP3/projects/pop_growth_lab/lab/ways/born_reading.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/ways/born_reading.py
#  Used by   : lab/ways/__init__ (found by itself), lab/ways/born_reading_and_heard.py, lab/ways/best_of_a_few.py.
#  Uses      : lab/ways/base.py; behemoth_eye/pairs/node_reading.py (active); torch.
#  Description:
#    BORN READING WHAT IS STILL WRONG. The same reading the Eye makes of the loss has two halves; today the half
#    that says WHAT the node should read is thrown away. Here the new node's incoming weights are that half: it is
#    wired to the nodes below that the error points at (the ones with more than the usual share - so how many it
#    reads comes from the data), with those weights, as big as its neighbours'. Its outgoing weights start at
#    nought, so the answer does not change at birth; the answer's last layer then learns to hear it.
#    `which` picks the direction (0 is the strongest), so other ways can try the next ones.
#  User intention (Andrew, 2026-11-27 00:39/00:50); the idea is Claude's, to be tested: cascade-correlation
#    (Fahlman & Lebiere 1990) joined with the reading the Eye already makes (GradMax).
# ============================================================================
"""A new node wired to what the error points at; silent at birth."""
from __future__ import annotations

import torch

from behemoth_eye.pairs.node_reading import active

from .base import Way, column_of, incoming_row, pulls, usual_size


def wire(model, level: int, index: int, direction) -> None:
    """Intention: the node's incoming weights set along this direction over what it can read; above level 0 it is
    connected to the nodes below with more than the usual share of the direction, and to no others."""
    rows, biases = incoming_row(model, level)
    with torch.no_grad():
        want = direction.to(rows.device).float().clone()
        if level > 0:
            lower = torch.zeros_like(want)
            lower[active(model, level - 1)] = 1.0
            want = want * lower
            share = want.abs()
            reads = (share >= share[lower.bool()].mean()) & lower.bool() if lower.any() else lower.bool()
            want = want * reads
            model.connection_mask[level - 1, index] = reads.float()
            gates = model.connection_gates[level - 1][index]
            gates.fill_(float(gates.min()))
            gates[reads] = 0.0
        size = usual_size(rows, index, model, level)
        rows[index] = want / max(float(want.norm()), 1e-12) * size
        biases[index].zero_()
        model.node_gates[level][index] = 0.0


class BornReading(Way):
    """Intention: incoming along what the error wants read; outgoing nought."""

    name = "born_reading"
    which = 0

    def start(self, model, level: int, index: int, entries: list) -> None:
        """Intention: wired to what is still wrong, and silent."""
        values, _left, right = pulls(model, entries, level)
        if values is None or self.which >= right.size(0):
            return
        wire(model, level, index, right[self.which])
        with torch.no_grad():
            model.classifier.weight[:, column_of(model, level, index)].zero_()
