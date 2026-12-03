# WARP3/projects/pop_growth_lab/lab/carry.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/carry.py
#  Used by   : lab/forms_run.py, tests.
#  Uses      : lab/shapes.py (build), lab/measure.py (unseen), lab/cost.py (weights_in_use, work), lab/stuck.py
#              (ROWS, batch_seed), lab/rest.py (at_rest); stdlib math, time.
#  Description:
#    ONE NETWORK CARRIED ON THROUGH SEVERAL STRETCHES OF TEACHING. The task may change between stretches (new
#    forms of the concept arrive); the network, its batch count and its work carry on. A stretch ends when the
#    network rests on the task as it stands (lab/rest.py); the time given is only a cap (2026-11-28: a set time
#    measured how busy the machine was). Born from one node and
#    left to its own growth, removals and turns, as every concept in the lab is.
#  User intention (Andrew, 2026-11-27 20:11): "We also need to test if the pairs can recover from one form to
#    another."
# ============================================================================
"""A network taught in stretches, carried from one to the next."""
from __future__ import annotations

import math
import time

from .cost import weights_in_use, work
from .measure import unseen
from .shapes import build
from .stuck import ROWS, batch_seed


class Carried:
    """Intention: the task's network, the number of its next batch, and the work spent so far."""

    def __init__(self, task, seed: int) -> None:
        """Intention: born from one node on the task as it stands now."""
        self.task, self.seed = task, int(seed)
        self.net, self.number = build(task, seed, (1,))
        self.net.growth_held = False
        del self.net._offer_removals
        self.spent = 0
        self.new_stretch()

    def new_stretch(self) -> None:
        """Intention: the task has changed (new forms have come): whether the network is at rest is judged afresh,
        from what it does on the task as it now stands."""
        self._losses, self._grew_at = [], 0

    def teach(self, seconds: float) -> bool:
        """Intention: teach on, on the task as it stands now, until the network rests (lab/rest.py) or this long
        has passed - the time is only a cap. Whether it is at rest."""
        from .rest import at_rest
        began = time.monotonic()
        while time.monotonic() - began < seconds:
            weights, nodes = weights_in_use(self.net), self.net.nodes()
            inputs, spread = self.task.batch(ROWS, batch_seed(self.seed, self.number))
            self._losses.append(float(self.net.learn(inputs.to(self.net.device), spread.to(self.net.device))["loss"]))
            self.number += 1
            self.spent += work(weights, 1)
            self._grew_at = len(self._losses) if self.net.nodes() != nodes else self._grew_at
            if at_rest(self.net, self._losses, self._grew_at):
                return True
        return False

    def got(self) -> dict:
        """Intention: what it has come to, on the pieces never shown (the whole concept, every form)."""
        seen = unseen(self.net, self.task, self.seed)
        return {"right": seen["right"], "loss": seen["loss"], "bits": seen["loss"] / math.log(2), "nodes": self.net.nodes(),
                "weights": weights_in_use(self.net), "spent": self.spent, "batches": self.number}
