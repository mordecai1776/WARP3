# WARP2/projects/behemoth_eye/eye/tensegrity/objective.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/tensegrity/objective.py
#  Used by   : tensegrity/level.py, tensegrity/field_map.py,
#              tensegrity/trainer.py.
#  Uses      : torch; (stdlib) math.
#  Description:
#    What "the desired goal" is, measured on a set's losses. Every example
#    is answered right once its loss is below the undecided point — the
#    loss of answering every class equally, ln(number of classes). How far
#    the set is from the goal is how far above that point each example
#    still is, each class's mean taken and the classes averaged, so a class
#    with few examples counts as much as one with many, and pushing one
#    class over the line to bring another down is seen as the step back it
#    is. Two sets equally far from the goal are told apart by the mean loss
#    (how surely they are answered). A score is (distance, mean); lower is
#    better, the distance first.
#  User intention (Andrew, 2026-09-19): "The point is to get a knowledge of
#    how and what trains to the desired goal. It will of course take the
#    best that will do so." "a desired point of resolution of the
#    situation".
# ============================================================================
"""The goal a set is trained toward, as a score."""
from __future__ import annotations

import math

import torch


def undecided(classes: int) -> float:
    """Intention: the loss of saying every class equally — below it an example leans to its own class."""
    return math.log(max(int(classes), 2))


_MASKS: dict = {}


def _masks(kinds: torch.Tensor) -> list:
    """Each kind's places in `kinds`, worked out once per kinds tensor.

    Intention (BUILD_LOG 1431, measured: 1.2 s of a 10 s round was finding the kinds again for every score): the
    same kinds tensor is scored thousands of times in a round. Keyed by the tensor itself and its contents, so a
    changed or new tensor is worked out afresh; only the last few are kept.
    """
    key = (id(kinds), kinds.data_ptr(), int(kinds.numel()), int(kinds.sum()) if kinds.numel() else 0)
    found = _MASKS.get(key)
    if found is None or found[0] is not kinds:
        if len(_MASKS) > 8:  # fault: ok a handful of kinds tensors are live in one round; older ones are let go
            _MASKS.clear()
        found = (kinds, [kinds == k for k in torch.unique(kinds)])
        _MASKS[key] = found
    return found[1]


def _by_kind(values: torch.Tensor, kinds: torch.Tensor) -> float:
    """Intention: each kind's mean, averaged over the kinds."""
    return float(torch.stack([values[m].mean() for m in _masks(kinds)]).mean())


def goal(losses: torch.Tensor, kinds: torch.Tensor) -> float:
    """Intention: the mean loss, each kind counted equally — how surely the set is answered."""
    return _by_kind(losses, kinds)


def distance(losses: torch.Tensor, kinds: torch.Tensor, point: float) -> float:
    """Intention: how far the set still is from every example answered right, each kind counted equally."""
    return _by_kind((losses - point).clamp(min=0.0), kinds)


def score(losses: torch.Tensor, kinds: torch.Tensor, point: float) -> tuple:
    """Intention: (distance from the goal, mean loss) — compared in that order, lower is better."""
    return (distance(losses, kinds, point), goal(losses, kinds))


def right(losses: torch.Tensor, kinds: torch.Tensor, point: float) -> float:
    """Intention: the share of each kind below the undecided point, averaged over the kinds."""
    return _by_kind((losses < point).float(), kinds)
