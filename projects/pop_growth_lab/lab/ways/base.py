# WARP3/projects/pop_growth_lab/lab/ways/base.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/ways/base.py
#  Used by   : every way in lab/ways/, lab/grow.py, tests.
#  Uses      : behemoth_eye/pairs/useful_growth.py (best_level, growth_at, gradient_map), node_reading.py (active); torch.
#  Description:
#    WHAT A WAY IS: one idea for adding a node. It says which level (level), what edit is asked of the network
#    (proposal), and how the new node starts (start). Left as they are here, level and proposal are what the Eye
#    does today, so an idea changes only the part it is about. `pulls` gives a way both halves of the reading the
#    Eye already makes: how hard the loss pulls, along what on the answer's side, and along what on the side of
#    the nodes below.
#  User intention (Andrew, 2026-11-27 00:50): "test as many ideas as we can".
# ============================================================================
"""The shape every growth idea has; what is not changed is what the Eye does today."""
from __future__ import annotations

import torch

from behemoth_eye.pairs.node_reading import active
from behemoth_eye.pairs.useful_growth import best_level, gradient_map, growth_at


def pulls(model, entries: list, level: int) -> tuple:
    """Intention: (strengths, answer-side directions as columns, below-side directions as rows) of the loss's pull
    on a new node of this level; (None, None, None) with nothing to read."""
    matrix = gradient_map(model, entries, level)
    if matrix is None or matrix.numel() == 0:
        return None, None, None
    left, values, right = torch.linalg.svd(matrix.float(), full_matrices=False)
    return values, left, right


def incoming_row(model, level: int):
    """Intention: the new node's incoming weights and bias - level 0 reads the features, the others the level below."""
    if level == 0:
        return model.level_zero.weight, model.level_zero.bias
    return model.level_weights[level - 1], model.level_biases[level - 1]


def column_of(model, level: int, index: int) -> int:
    """Intention: where this node's outgoing weights are in the answer's weights."""
    return level * int(model.node_bank_size) + index


def usual_size(rows, index: int, model, level: int) -> float:
    """Intention: how big the incoming weights of the other active nodes of this level are, on the whole - so a
    new node is neither louder nor quieter than its neighbours; 1 when it is the first."""
    others = [i for i in active(model, level) if i != index]
    return float(rows[others].norm(dim=1).mean()) if others else 1.0


def next_level(model) -> int:
    """Intention: the level above the highest level that has a node (the top one when there is none above)."""
    in_use = [level for level in range(int(model.max_levels)) if active(model, level)]
    return min(max(in_use) + 1, int(model.max_levels) - 1) if in_use else 0


class Way:
    """Intention: one idea. `name` is how it is called in the table."""

    name = ""

    def level(self, model, entries: list) -> int:
        """Intention: which level the node is added on - the next level: the one above the highest in use (the
        question the lab was made for; as_now_where_it_picks keeps today's own choice of level)."""
        return next_level(model)

    def proposal(self, model, level: int):
        """Intention: the edit asked of the network - today's choice."""
        return growth_at(model, level)

    def start(self, model, level: int, index: int, entries: list) -> None:
        """Intention: how the new node starts - each way's own."""
        raise NotImplementedError
