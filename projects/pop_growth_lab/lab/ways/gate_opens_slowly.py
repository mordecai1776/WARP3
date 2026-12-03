# WARP3/projects/pop_growth_lab/lab/ways/gate_opens_slowly.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/ways/gate_opens_slowly.py
#  Used by   : lab/ways/__init__ (found by itself).
#  Uses      : lab/ways/born_reading_and_heard.py; torch.
#  Description:
#    BROUGHT IN THROUGH THE GATE, NOT ALL AT ONCE. The node is born reading what is wrong and heard by the best
#    step (born_reading_and_heard), but its gate starts where the network keeps a closed gate, and is opened a
#    little each batch until it is where an open gate starts - over a stretch as long as the square root of the
#    batches it will be taught (short, and longer when there is more teaching). So its effect comes in as a
#    gradient and not as a jump.
#  User intention (Andrew, 2026-11-27 13:11): "all of it" (how it comes in); the project's own rule: smooth.
# ============================================================================
"""Born reading and heard, with its gate opened batch by batch."""
from __future__ import annotations

import torch

from .born_reading_and_heard import BornReadingAndHeard

OPEN = 0.0  # fault: ok where the network itself starts an open gate (model.py: "0.0 -> sigmoid = 0.5, ready to train")


class GateOpensSlowly(BornReadingAndHeard):
    """Intention: the same node, let in through its gate over the first stretch of teaching."""

    name = "gate_opens_slowly"

    def start(self, model, level: int, index: int, entries: list) -> None:
        """Intention: born as the parent way makes it, then the gate set to the network's own closed value."""
        super().start(model, level, index, entries)
        with torch.no_grad():
            self.closed = float(model.node_gates[level].min())
            model.node_gates[level][index] = self.closed

    def during(self, model, level: int, index: int, step: int, steps: int) -> None:
        """Intention: each batch of the opening stretch the gate is moved its share of the way from closed to open;
        after the stretch it is left to learn."""
        stretch = max(1, int(steps ** 0.5))
        if step > stretch:
            return
        with torch.no_grad():
            model.node_gates[level][index] = self.closed + (OPEN - self.closed) * (step / stretch)
