# WARP3/projects/pop_growth_lab/lab/ways/best_of_a_few.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/ways/best_of_a_few.py
#  Used by   : lab/ways/__init__ (found by itself).
#  Uses      : lab/ways/born_reading.py (wire), lab/ways/born_reading_and_heard.py (hear, probe_loss), lab/ways/base.py; torch.
#  Description:
#    A FEW TRIED, THE BEST KEPT. The loss pulls along more than one direction. Every direction that pulls harder
#    than the directions do on the whole is tried as the new node's wiring, each heard by its best step, and the
#    one that leaves the probe's loss lowest is kept. If none lowers the loss the node is left silent.
#  User intention (Andrew, 2026-11-27 00:39/00:50); Claude's idea to be tested (the candidate pool of
#    cascade-correlation).
# ============================================================================
"""Several wirings tried on the same node; the one that cuts the loss most is kept."""
from __future__ import annotations

import torch

from .base import Way, column_of, pulls
from .born_reading import wire
from .born_reading_and_heard import hear, probe_loss


class BestOfAFew(Way):
    """Intention: the strong directions tried one after another; the best stays."""

    name = "best_of_a_few"

    def start(self, model, level: int, index: int, entries: list) -> None:
        """Intention: try each strong direction, keep the one with the lowest loss."""
        values, _left, right = pulls(model, entries, level)
        if values is None:
            return
        strong = [k for k in range(values.numel()) if float(values[k]) >= float(values.mean())]
        column = column_of(model, level, index)
        before = probe_loss(model, entries)
        best, best_at = before, None
        for k in strong:
            wire(model, level, index, right[k])
            with torch.no_grad():
                model.classifier.weight[:, column].zero_()
            got = hear(model, entries, level, index)
            if got < best:
                best, best_at = got, k
        wire(model, level, index, right[best_at if best_at is not None else 0])
        with torch.no_grad():
            model.classifier.weight[:, column].zero_()
        if best_at is not None:
            hear(model, entries, level, index)
