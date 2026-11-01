# WARP2/projects/behemoth_eye/eye/hierarchy/split.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/hierarchy/split.py
#  Used by   : eye/hierarchy/tree.py (every split in the tree), eye/tests/
#              test_hierarchy.py.
#  Uses      : torch.
#  Description:
#    ONE SPLIT: a group of names cut in two, the way its own relations say.
#    The relations are signed — above 0 the two go together (synonyms),
#    below 0 they go apart (opposites). The cut is the one that puts the most
#    "together" inside each side and the most "apart" across them, more than
#    chance would (signed modularity: the relations less what their totals
#    alone would give). It is read off the strongest direction of that
#    matrix: every name on one side of 0 in it goes one way, the rest the
#    other. So a group of opposites splits along its opposite, and a group of
#    unrelated kinds splits by kind.
#    NO SET DEPTH: the gain is measured (0 or less — there is no cut better
#    than chance, and the group stays whole). The tree stops splitting where
#    the data does.
#  User intention (Andrew, 2026-09-25): "We need to wire it all into
#    something that will separate things out by itself with just activation
#    can invert some models like the models do with their pairs." "Then we
#    need to need a way for it to split out into the shape of the logic
#    breakdown itself."
# ============================================================================
"""A group cut in two by its own signed relations, with the gain over chance."""
from __future__ import annotations

import torch


def modularity(weights: torch.Tensor) -> tuple:
    """The relations less what chance gives them, and the total they are measured against.

    Intention: signed — the "together" part and the "apart" part are each
    compared with what their own totals alone would give (Gómez, Jensen and
    Arenas 2009), so a name that goes with everything is not taken to go
    with anything in particular.
    """
    w = weights.double()
    plus, minus = w.clamp(min=0.0), (-w).clamp(min=0.0)
    kp, km = plus.sum(dim=1), minus.sum(dim=1)
    mp, mm = float(kp.sum()), float(km.sum())
    expected = torch.zeros_like(w)
    if mp > 0.0:
        expected += torch.outer(kp, kp) / mp
    if mm > 0.0:
        expected -= torch.outer(km, km) / mm
    return w - expected, mp + mm


def gain_of(weights: torch.Tensor, side: torch.Tensor) -> float:
    """Intention: how much better than chance one cut is, on these relations — 0 when there is nothing to measure."""
    b, total = modularity(weights)
    if total <= 0.0:
        return 0.0
    s = side.double()
    return float(s @ b @ s) / (2.0 * total)


def split(weights: torch.Tensor) -> tuple:
    """The best cut of a group into two sides (+1 / -1 each), and its gain over chance.

    Intention: the strongest direction of the relations-less-chance; names
    on its plus side go one way. A group whose strongest direction brings
    nothing (or has everyone on one side) is not cut: its gain is 0.
    """
    n = weights.shape[0]
    if n < 2:
        return torch.ones(n), 0.0
    b, total = modularity(weights)
    if total <= 0.0:
        return torch.ones(n), 0.0
    values, vectors = torch.linalg.eigh(b)
    if float(values[-1]) <= 0.0:
        return torch.ones(n), 0.0
    side = torch.where(vectors[:, -1] >= 0.0, 1.0, -1.0).double()
    if int((side > 0).sum()) in (0, n):
        return torch.ones(n), 0.0
    return side.float(), gain_of(weights, side)
