# WARP3/projects/pop_growth_lab/lab/ways/level_by_what_it_reads.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/ways/level_by_what_it_reads.py
#  Used by   : lab/ways/__init__ (found by itself).
#  Uses      : lab/ways/born_reading_and_heard.py; behemoth_eye/pairs/useful_growth.py (gradient_map),
#              pairs/node_reading.py (active); torch.
#  Description:
#    THE LEVEL CHOSEN BY WHAT THE NODE COULD REALLY READ. Today a level is scored as if a new node there could
#    read every place in the level below, in use or not. Here each level in use, and the one above the top, is
#    scored by the loss's strongest pull over only the nodes below that are in use - what a node there could
#    truly be wired to - and the node is grown on the best one, born reading and heard.
#  User intention (Andrew, 2026-11-27 14:06): "then keep building" (where to grow).
# ============================================================================
"""Grow on the level where the pull over the nodes really there is strongest."""
from __future__ import annotations

import torch

from behemoth_eye.pairs.node_reading import active
from behemoth_eye.pairs.useful_growth import gradient_map

from .born_reading_and_heard import BornReadingAndHeard


def real_pull(model, entries: list, level: int) -> float:
    """Intention: the loss's strongest pull on a new node of this level, counting only what it could read."""
    matrix = gradient_map(model, entries, level)
    if matrix is None or matrix.numel() == 0:
        return 0.0
    if level > 0:
        there = active(model, level - 1)
        if not there:
            return 0.0
        matrix = matrix[:, there]
    return float(torch.linalg.svdvals(matrix.float())[0])


class LevelByWhatItReads(BornReadingAndHeard):
    """Intention: the level picked by the real pull; the node born reading and heard."""

    name = "level_by_what_it_reads"

    def level(self, model, entries: list) -> int:
        """Intention: among the levels in use and the one above the top, the one with the strongest real pull."""
        in_use = [at for at in range(int(model.max_levels)) if active(model, at)]
        if not in_use:
            return 0
        choices = sorted(set(in_use + [min(max(in_use) + 1, int(model.max_levels) - 1)]))
        return max(choices, key=lambda at: real_pull(model, entries, at))
