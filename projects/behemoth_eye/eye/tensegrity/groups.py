# WARP3/projects/behemoth_eye/eye/tensegrity/groups.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tensegrity/groups.py
#  Used by   : tensegrity/trainer.py.
#  Uses      : torch.
#  Description:
#    Small groups of examples, for measuring what groups pull. Examples that
#    pull each other are put side by side (ordered along the strongest
#    direction of the mutual pull), then cut into groups of the size asked
#    for. The last group takes whatever is left over, so every example is in
#    exactly one group. Groups are then grouped the same way, by the pull
#    between groups (`unit_pull`), and so on until it stops.
#  User intention (Andrew, 2026-09-19): "It will do this in small groups in
#    numbers of the same pattern. Then it will do that same thing with the
#    groups."
# ============================================================================
"""Forming groups from the measured pull."""
from __future__ import annotations

import torch


def order_by_pull(pull: torch.Tensor) -> list:
    """Intention: the examples in the order of the strongest direction of their mutual pull, so neighbours pull alike."""
    mutual = (pull + pull.T) / 2.0
    if mutual.size(0) < 2:
        return list(range(mutual.size(0)))
    _, vectors = torch.linalg.eigh(mutual.double())
    return [int(i) for i in torch.argsort(vectors[:, -1])]


def cut(order: list, size: int) -> list:
    """Intention: the ordered examples in groups of `size`, the last taking what is left."""
    groups = [order[i:i + size] for i in range(0, len(order), size)]
    if len(groups) > 1 and len(groups[-1]) < size:
        groups[-2] = groups[-2] + groups.pop()
    return groups


def unit_pull(rows: torch.Tensor, units: list) -> torch.Tensor:
    """How much each unit pulls each other unit.

    Intention: `rows[u]` is how training unit u changed every example; what
    it does to another unit is the mean of that over the other unit's
    examples — so groups can be put side by side exactly as examples were.
    """
    return torch.stack([torch.stack([rows[u][other].mean() for other in units])
                        for u in range(len(units))])
