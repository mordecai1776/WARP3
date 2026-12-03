# WARP3/warp2/train/g_means.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/g_means.py
#  Used by   : warp2/train/centroid_cluster_training.py
#              (SubgroupSplitter._cluster_outliers).
#  Uses      : warp2/train/anderson_darling.py (is a group one normal-shaped
#              group?), warp2/train/geometric_k_means.py (every k-means run:
#              plain k-means' answer, skipping the items that cannot move);
#              torch (the GPU when there is one); (stdlib) math.
#  Description:
#    G-means (Hamerly & Elkan 2003, "Learning the k in k-means"): grouping
#    where HOW MANY groups there are comes from the items, not from a set
#    number. Start with all the items as one group. Each round, try each
#    group: cut it in two with 2-means, starting the two halves from the
#    group's mean pushed both ways along its widest direction, and look at it
#    along the line between the two halves' centres. If it looks like one
#    normal-shaped group there (Anderson-Darling, anderson_darling.py) its
#    centre stays, else the two halves' centres take its place. Then k-means
#    runs over all the items and all the centres, as in the paper, so a cut
#    that went through a group is mended by the next round (measured: without
#    this, five clouds came back as seven groups, two of them cut).
#    The rounds end when every group looks like one group, or when a round
#    ends with no more groups holding items than it began with (its new
#    centres were taken back by k-means - no progress). Groups holding items
#    can never be more than the items, so the rounds must end, with no cap.
#  User intention (Andrew, 2026-11-14): "I saw an advancement in something it
#    was for k search or k means and the advancenced one had a g instead of a
#    k see if you can find it and add that to where we can use it" - then
#    "yep g means can we use that". Project rule (adaptive): no set limit
#    where the design can make the limit unneeded - the outliers were joined
#    down to a set 3 groups.
# ============================================================================
"""G-means: groups whose number is found from the items themselves."""
from __future__ import annotations

import math

import torch

from warp2.train import anderson_darling, geometric_k_means


def _device() -> torch.device:
    """Intention: the GPU when there is one (Andrew: use the GPU), else the CPU."""
    return torch.device("cuda" if torch.cuda.is_available() else "cpu")


def _table(vectors: list) -> torch.Tensor:
    """The items as one table of numbers, one row per item.

    Intention: vectors of different lengths are measured over the places all
    of them have (the shortest one's length), as the old grouping measured a
    pair over the places both had; equal lengths - the usual case - keep
    every place.
    """
    width = min(len(v) for v in vectors)
    rows = [[float(x) for x in list(v)[:width]] for v in vectors]
    return torch.tensor(rows, dtype=torch.float64, device=_device())


def _starts(points: torch.Tensor) -> tuple:
    """The two places 2-means starts from, and how much the group spreads along its widest direction.

    Intention (Hamerly & Elkan 2003, section 2.1): the group's mean pushed
    both ways along its main direction s by sqrt(2 * lam / pi) * s, where lam
    is the spread along s - where the halves' means of a normal-shaped group
    cut in two would lie. The main direction comes from the singular value
    decomposition of the centred items, which works whether there are more
    items than places or more places than items.
    """
    mean = points.mean(dim=0)
    centred = points - mean
    _u, size, ways = torch.linalg.svd(centred, full_matrices=False)
    spread = float(size[0]) ** 2 / points.shape[0]
    push = ways[0] * math.sqrt(2 * spread / math.pi)
    return torch.stack([mean + push, mean - push]), spread


def _split(points: torch.Tensor):
    """The two halves' centres when the group is more than one group; None when it stays whole.

    Intention: the group is looked at along the line between its two
    halves' centres - the one direction 2-means found to matter - and kept
    whole when it looks like one normal-shaped group there. A group too small
    to test, with no spread, or that 2-means cannot cut into two non-empty
    halves, stays whole.
    """
    if points.shape[0] < anderson_darling.SMALLEST_TESTED:
        return None
    start, spread = _starts(points)
    if spread == 0.0:
        return None
    owner, centres = geometric_k_means.settle(points, start)
    if int(owner.min()) == int(owner.max()):
        return None
    line = centres[0] - centres[1]
    along = points @ line / float(line @ line)
    if anderson_darling.looks_normal(along):
        return None
    return centres


def _round(points: torch.Tensor, owner: torch.Tensor, centres: torch.Tensor) -> torch.Tensor:
    """The centres after one round of tests: a group that is more than one group gives its two halves' centres in its place."""
    after = []
    for which in range(centres.shape[0]):
        two = _split(points[owner == which])
        after.append(centres[which:which + 1] if two is None else two)
    return torch.cat(after)


def groups_of(vectors: list) -> list:
    """Groups of item positions, as many as the items hold (G-means).

    Intention: every centre kept between rounds holds items (a centre k-means
    leaves empty is dropped), so "more groups" means more groups of items.
    The groups come back ordered by their first item, each one's positions
    in order, so callers that number the groups number them the same way
    every time for the same items.
    """
    if not vectors:
        return []
    points = _table(vectors)
    centres = points.mean(dim=0, keepdim=True)
    owner = torch.zeros(points.shape[0], dtype=torch.long, device=points.device)
    while True:
        tried = _round(points, owner, centres)
        if tried.shape[0] == centres.shape[0]:
            break
        settled, moved_to = geometric_k_means.settle(points, tried)
        held = torch.unique(settled)
        if held.numel() <= centres.shape[0]:
            break
        centres = moved_to[held]
        owner = torch.searchsorted(held, settled)
    found = [torch.nonzero(owner == which).flatten().tolist() for which in range(centres.shape[0])]
    return sorted(found, key=lambda positions: positions[0])
