# WARP3/projects/pop_growth_lab/lab/ways/split_the_busiest.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/ways/split_the_busiest.py
#  Used by   : lab/ways/__init__ (found by itself).
#  Uses      : lab/ways/base.py; behemoth_eye/pairs/node_reading.py (active, node_outputs); torch.
#  Description:
#    SPLIT A NODE IN TWO, NOT ADD A BLANK ONE. The node of the top level that carries most of the answer is doing
#    the most work. A new node is added beside it as its twin: the same incoming weights, and the outgoing weights
#    shared half and half - so the answer does not change at all. Then the two are pushed apart a little along
#    what the error wants read (one a step along it, the other a step against), so each can take its own job. The
#    step is the twin's own size times the share of the pull that the strongest direction has.
#  User intention (Andrew, 2026-11-27 13:11): "all of it" (split, not add).
# ============================================================================
"""The busiest node split into two that start as the same and lean apart."""
from __future__ import annotations

import torch

from behemoth_eye.pairs.node_reading import active

from .base import Way, column_of, incoming_row, pulls


class SplitTheBusiest(Way):
    """Intention: a twin of the node that carries most, the answer unchanged at birth."""

    name = "split_the_busiest"

    def level(self, model, entries: list) -> int:
        """Intention: the highest level in use - a split is made beside the node, on its own level."""
        return max([at for at in range(int(model.max_levels)) if active(model, at)] or [0])

    def start(self, model, level: int, index: int, entries: list) -> None:
        """Intention: copy the busiest node, halve the outgoing between the two, lean them apart along the error."""
        others = [i for i in active(model, level) if i != index]
        if not others:
            return
        weight = model.classifier.weight
        rows, biases = incoming_row(model, level)
        with torch.no_grad():
            parent = max(others, key=lambda i: float(weight[:, column_of(model, level, i)].norm()))
            rows[index] = rows[parent]
            biases[index] = biases[parent]
            model.node_gates[level][index] = model.node_gates[level][parent]
            if level > 0:
                model.connection_mask[level - 1, index] = model.connection_mask[level - 1, parent]
                model.connection_gates[level - 1][index] = model.connection_gates[level - 1][parent]
            half = weight[:, column_of(model, level, parent)] / 2
            weight[:, column_of(model, level, parent)] = half
            weight[:, column_of(model, level, index)] = half
            values, _left, right = pulls(model, entries, level)
            if values is None or float(values.sum()) <= 0:
                return
            lean = right[0].to(rows.device) * float(rows[parent].norm()) * float(values[0] / values.sum())
            if level > 0:
                lean = lean * model.connection_mask[level - 1, parent]
            rows[index] += lean
            rows[parent] -= lean
