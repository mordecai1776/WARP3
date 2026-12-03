# WARP3/warp2/train/geometric_k_means.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/geometric_k_means.py
#  Used by   : warp2/train/g_means.py (every k-means it runs: each group's
#              2-means cut, and the k-means over everything between rounds).
#  Uses      : torch (the GPU when the items are there).
#  Description:
#    Geometric-k-means (Gk-means; Sharma, Malec, Kurban, Kulekci, Dalkilic,
#    arXiv 2508.06353, 2025; Machine Learning 115(2), 2026): k-means that
#    gives the same answer as plain k-means (Lloyd) from the same start, but
#    works out far fewer distances. As k-means goes on, fewer and fewer items
#    change group; geometry says which ones cannot, and those are skipped.
#      - An item no further from its own centre than half the distance from
#        that centre to the nearest other centre cannot be nearer any other
#        centre (the triangle rule) - it is "low expressive" and no distance
#        to another centre is worked out for it.
#      - For the rest, only the centres that lie within reach of the group
#        (half their distance to its centre is less than the group's
#        furthest item) are looked at, and a centre counts for an item only
#        when the item is further from its own centre than half the distance
#        between the two centres (otherwise it is on its own side of the
#        line halfway between them).
#    The paper's last test - which side of that halfway line the item lies,
#    by a dot product - costs here what the one distance it would save
#    costs, so the distance itself is measured and the item moves only to a
#    strictly nearer centre: the same rule plain k-means uses.
#    Two choices made here, on purpose: each group's furthest item is
#    measured from every item every round (the paper keeps a running value,
#    which its own notes say can fall short), and the rounds end when no item
#    moves - exact, with no set number of rounds and no tolerance.
#  User intention (Andrew, 2026-11-14): "add that to where we can use it and
#    add the research for it to the kg" - then, of Gk-means: "And I want it
#    in there the things we work with will get bigger".
# ============================================================================
"""Geometric-k-means: plain k-means' answer, skipping the items that cannot move."""
from __future__ import annotations

import torch

# Intention: cdist's one-pair-at-a-time rule, named once so every distance
# here is measured the same way.
_EXACT = "donot_use_mm_for_euclid_dist"


def _apart(points: torch.Tensor, centres: torch.Tensor) -> torch.Tensor:
    """Every given item's straight-line distance to every given centre.

    Intention: worked out directly, not by the faster matrix route, so the
    same item and centre always give the same number - "strictly nearer"
    must mean strictly nearer.
    """
    return torch.cdist(points, centres, compute_mode=_EXACT)


def _own(points: torch.Tensor, centres: torch.Tensor, owner: torch.Tensor) -> torch.Tensor:
    """Each item's distance to its own centre only - one distance per item, not one per centre.

    Intention: measured by the same rule as _apart (one pair at a time), so
    an item's own distance and its distance to another centre compare
    exactly.
    """
    return torch.cdist(points[:, None, :], centres[owner][:, None, :], compute_mode=_EXACT).flatten()


def _means(points: torch.Tensor, owner: torch.Tensor, centres: torch.Tensor) -> torch.Tensor:
    """Each centre moved to the mean of the items it holds; a centre holding none stays where it is.

    Intention: the items are put in group order (a stable sort) and each
    group's mean is taken over its own run of items, so the adding-up goes
    the same way every time. Adding into the groups all at once on the GPU
    goes in whatever order the GPU's threads arrive in, and measured
    2026-11-14 on the house GPU that gave the same groups but centres
    different in the last places - from run to run, not only from plain
    k-means.
    """
    order = torch.argsort(owner, stable=True)
    ordered = points[order]
    ends = torch.bincount(owner, minlength=centres.shape[0]).cumsum(0).tolist()
    moved = centres.clone()
    begin = 0
    for which, end in enumerate(ends):
        if end > begin:
            moved[which] = ordered[begin:end].mean(dim=0)
        begin = end
    return moved


def _halfway(centres: torch.Tensor) -> tuple:
    """Half of every centre-to-centre distance (a centre to itself: never), and each centre's nearest such half.

    Intention: the only distances worked out for every centre each round -
    k by k, never items by centres. With one centre there is no other
    centre, its nearest half is endless, and every item is held still.
    """
    half = _apart(centres, centres) / 2
    half.fill_diagonal_(float("inf"))
    return half, half.min(dim=1).values


def _moves(points: torch.Tensor, owner: torch.Tensor, centres: torch.Tensor) -> torch.Tensor:
    """Each item's centre after one assignment: a strictly nearer centre if there is one, else its own.

    Intention: the same answer as measuring every item against every
    centre (the nearest strictly nearer centre; on a tie the first), with
    distances worked out only where an item could move. Items are taken one
    group at a time so each group's reach is used for its own items.
    """
    own = _own(points, centres, owner)
    half, nearest_half = _halfway(centres)
    could_move = own > nearest_half[owner]
    reach = torch.zeros(centres.shape[0], dtype=own.dtype, device=own.device)
    reach = reach.scatter_reduce(0, owner, own, reduce="amax")
    after = owner.clone()
    for group in torch.unique(owner[could_move]).tolist():
        rows = torch.nonzero(could_move & (owner == group)).flatten()
        near = torch.nonzero(half[group] < reach[group]).flatten()
        if near.numel() == 0:
            continue
        far = _apart(points[rows], centres[near])
        side = own[rows][:, None] > half[group, near][None, :]
        far = torch.where(side, far, torch.full_like(far, float("inf")))
        best, which = far.min(dim=1)
        moved = best < own[rows]
        after[rows[moved]] = near[which[moved]]
    return after


def settle(points: torch.Tensor, centres: torch.Tensor) -> tuple:
    """k-means from the given centres until no item moves; returns (each item's centre, the centres).

    Intention: the first assignment starts every item at the first centre
    and lets it move to a strictly nearer one by the same rule, so it too
    never builds the full items-by-centres table. An item moves only to a
    strictly nearer centre, so the total squared distance falls every round
    the items move, and there are only so many ways to share the items out -
    it must stop, with no set number of rounds.
    """
    owner = _moves(points, torch.zeros(points.shape[0], dtype=torch.long, device=points.device), centres)
    while True:
        centres = _means(points, owner, centres)
        after = _moves(points, owner, centres)
        if torch.equal(after, owner):
            return owner, centres
        owner = after
