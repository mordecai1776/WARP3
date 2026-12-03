# WARP3/projects/pop_growth_lab/lab/ways/wired_by_the_error.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/ways/wired_by_the_error.py
#  Used by   : lab/ways/__init__ (found by itself).
#  Uses      : lab/ways/base.py, lab/ways/as_now.py; behemoth_eye/pairs/node_reading.py (active); torch.
#  Description:
#    TODAY'S START, ONLY THE WIRING CHANGED. The node starts as it does today (nothing coming in, outgoing along
#    the strongest pull), but it is connected to the nodes below that the error points at - the ones with more
#    than the usual share of the reading - not to the one busiest group. This shows what the wiring alone is worth.
#  User intention (Andrew, 2026-11-27 13:11): "all of it" (what it connects to).
# ============================================================================
"""Today's start, wired to what the error points at."""
from __future__ import annotations

import torch

from behemoth_eye.pairs.node_reading import active

from .as_now import AsNow
from .base import pulls


def open_to(model, level: int, index: int, reads) -> None:
    """Intention: the node connected to these nodes below and to no others (above level 0)."""
    if level == 0:
        return
    with torch.no_grad():
        model.connection_mask[level - 1, index] = reads.float()
        gates = model.connection_gates[level - 1][index]
        gates.fill_(float(gates.min()))
        gates[reads] = 0.0


class WiredByTheError(AsNow):
    """Intention: as today, but reading the nodes the error points at."""

    name = "wired_by_the_error"

    def start(self, model, level: int, index: int, entries: list) -> None:
        """Intention: wire by the error's reading, then today's start."""
        values, _left, right = pulls(model, entries, level)
        if values is not None and level > 0:
            lower = torch.zeros(right.size(1), dtype=torch.bool, device=right.device)
            lower[active(model, level - 1)] = True
            share = right[0].abs() * lower
            open_to(model, level, index, (share >= share[lower].mean()) & lower)
        super().start(model, level, index, entries)


class ReadsAllBelow(AsNow):
    """Intention: as today, but reading every node of the level below."""

    name = "reads_all_below"

    def start(self, model, level: int, index: int, entries: list) -> None:
        """Intention: connect to all of the level below, then today's start."""
        if level > 0:
            lower = torch.zeros(int(model.node_bank_size), dtype=torch.bool, device=model.connection_mask.device)
            lower[active(model, level - 1)] = True
            open_to(model, level, index, lower)
        super().start(model, level, index, entries)
