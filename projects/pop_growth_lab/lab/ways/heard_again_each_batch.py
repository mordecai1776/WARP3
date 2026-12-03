# WARP3/projects/pop_growth_lab/lab/ways/heard_again_each_batch.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/ways/heard_again_each_batch.py
#  Used by   : lab/ways/__init__ (found by itself).
#  Uses      : lab/ways/born_reading_and_heard.py (hear); torch.
#  Description:
#    THE NEW NODE GIVEN ITS OWN, LARGER STEP WHILE IT IS NEW. Born reading and heard; then, for a first stretch of
#    the teaching (as long as the square root of the batches it will be taught), after each batch its outgoing
#    weights are set again by the step that lowers the probe's loss most. The old nodes learn at the network's
#    usual step; the new one is moved as far as helps, each batch, until it has caught up.
#  User intention (Andrew, 2026-11-27 14:06): "then keep building" (a new node's own step size).
# ============================================================================
"""A new node that is re-set by its best step each batch of its first stretch."""
from __future__ import annotations

from .born_reading_and_heard import BornReadingAndHeard, hear


class HeardAgainEachBatch(BornReadingAndHeard):
    """Intention: heard at birth, and heard again each batch while it is new."""

    name = "heard_again_each_batch"

    def start(self, model, level: int, index: int, entries: list) -> None:
        """Intention: born as the parent way makes it; the probe's batches are kept for the hearing to come."""
        super().start(model, level, index, entries)
        self.entries = entries

    def during(self, model, level: int, index: int, step: int, steps: int) -> None:
        """Intention: within the first stretch, its outgoing weights set again by the best step."""
        if 0 < step <= max(1, int(steps ** 0.5)):
            hear(model, self.entries, level, index)
