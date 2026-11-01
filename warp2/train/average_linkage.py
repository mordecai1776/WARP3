# WARP2/warp2/train/average_linkage.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/average_linkage.py
#  Used by   : warp2/train/centroid_cluster_training.py
#              (SubgroupSplitter._cluster_outliers).
#  Uses      : torch (the GPU when there is one); (stdlib) math.
#  Description:
#    Average-linkage grouping: start with every item alone, and join the two
#    groups whose items are closest on average, again and again, until only
#    `keep` groups are left. The same groups the old pure-Python loop made
#    (it is the same rule, with the same order and the same choice between
#    equally close pairs), but the distances are worked out once and each
#    join only updates the joined group's row (the Lance-Williams rule for
#    average linkage: the average distance to a joined group is the
#    size-weighted average of the distances to its two halves).
#  User intention (Andrew, 2026-10-02): "we need to make sure that everything
#    does steady improvements". Measured 2026-10-02: one training phase sat
#    for over three hours inside the old loop (it recomputed every pair's
#    every distance for every join), so nothing else trained — the picture
#    round included.
# ============================================================================
"""Average-linkage grouping, worked out once and updated per join."""
from __future__ import annotations

import math

import torch


def _device() -> torch.device:
    """Intention: the GPU when there is one (Andrew: use the GPU), else the CPU."""
    return torch.device("cuda" if torch.cuda.is_available() else "cpu")


def distances(vectors: list) -> torch.Tensor:
    """Every pair's straight-line distance, as a square table.

    Intention: the old loop measured a pair over the dimensions both vectors
    have (Python's zip stops at the shorter), so vectors of different lengths
    are measured the same way here; equal lengths — the usual case — are
    measured all at once.
    """
    lengths = {len(v) for v in vectors}
    if len(lengths) == 1:
        x = torch.tensor([list(map(float, v)) for v in vectors], dtype=torch.float64, device=_device())
        return torch.cdist(x, x)
    n = len(vectors)
    table = torch.zeros((n, n), dtype=torch.float64)
    for i in range(n):
        for j in range(i + 1, n):
            d = math.sqrt(sum((float(a) - float(b)) ** 2 for a, b in zip(vectors[i], vectors[j])))
            table[i, j] = table[j, i] = d
    return table.to(_device())


def _nearest(table: torch.Tensor, rows: torch.Tensor) -> tuple:
    """Intention: for each row, its closest other active group and how close (the first one on a tie, as the old loop chose)."""
    near, where = table[rows].min(dim=1)
    return near, where


def average_linkage(vectors: list, keep: int) -> list:
    """Groups of item positions, joined closest-on-average first until `keep` are left.

    Intention: groups keep the old loop's order — a joined group takes the
    earlier group's place, its items the earlier group's then the later's —
    so callers that number the groups get the same numbers.
    """
    n = len(vectors)
    keep = max(1, int(keep))
    members = [[i] for i in range(n)]
    if n <= keep:
        return members
    table = distances(vectors)
    inf = torch.tensor(float("inf"), dtype=table.dtype, device=table.device)
    table.fill_diagonal_(float("inf"))
    sizes = torch.ones(n, dtype=table.dtype, device=table.device)
    active = torch.ones(n, dtype=torch.bool, device=table.device)
    near, partner = _nearest(table, torch.arange(n, device=table.device))
    left = n
    while left > keep:
        # Intention: the closest pair; on a tie, the earliest group and then
        # its earliest partner — the pair the old loop's i<j scan found first.
        masked = torch.where(active, near, inf)
        i = int(torch.argmin(masked))
        j = int(partner[i])
        i, j = min(i, j), max(i, j)
        joined = (sizes[i] * table[i] + sizes[j] * table[j]) / (sizes[i] + sizes[j])
        table[i], table[:, i] = joined, joined
        table[i, i] = inf
        table[j], table[:, j] = inf, inf
        sizes[i] += sizes[j]
        active[j] = False
        near[j] = inf
        members[i].extend(members[j])
        members[j] = []
        left -= 1
        # Intention: only rows that pointed at i or j, and row i itself, can
        # have a new nearest; any other row's nearest can only change to i
        # when i is now as close (then i wins a tie if it comes first).
        stale = active & ((partner == i) | (partner == j))
        stale[i] = True
        rows = torch.nonzero(stale).flatten()
        if rows.numel():
            near[rows], partner[rows] = _nearest(table, rows)
        column = table[:, i]
        closer = active & ~stale & ((column < near) | ((column == near) & (i < partner)))
        near = torch.where(closer, column, near)
        partner = torch.where(closer, torch.full_like(partner, i), partner)
    return [group for group in members if group]
