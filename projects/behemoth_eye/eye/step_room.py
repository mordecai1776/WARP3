# WARP3/projects/behemoth_eye/eye/step_room.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/step_room.py
#  Used by   : eye/painter.py (Painter.learn_many: how many pictures' lessons
#              are built at once, and how many rows one step teaches).
#  Uses      : torch; psutil (when there is one).
#  Description:
#    How much a step may take: the memory free where it runs (the graphics
#    card's own, or the machine's), and what one row of a step was measured
#    to cost there. A step is given half of what is free — the other half is
#    left for everything else running beside it — so its size follows the
#    memory there is, never a count set by hand.
#  User intention (Andrew, 2026-10-03: "ok how is it now"; measured the same
#    night: teaching 226 pictures in one step per level took the runner to
#    23 GB of committed memory on a 16 GB machine, the card spilling into
#    the machine's memory and the machine paging).
# ============================================================================
"""Room for a step: free memory where it runs, and the measured cost of a row."""
from __future__ import annotations

import torch

SHARE = 0.5  # Intention: half of what is free for the step, half left for everything beside it.


def device_of(pair) -> torch.device:
    """Intention: where a pair's step runs — its own device, or its normal network's; the processor when neither says."""
    for holder in (pair, getattr(pair, "normal", None)):
        device = getattr(holder, "device", None)
        if device is not None:
            return torch.device(device)
    return torch.device("cpu")


def machine_free() -> int:
    """Intention: the machine's memory free now, in bytes (psutil; the page count where psutil is missing)."""
    try:
        import psutil
        return int(psutil.virtual_memory().available)
    except Exception:
        import os
        try:
            return int(os.sysconf("SC_AVPHYS_PAGES") * os.sysconf("SC_PAGE_SIZE"))
        except (ValueError, OSError, AttributeError):
            return 1 << 30


def free_on(device: torch.device) -> int:
    """Intention: the memory free where a step runs: on the card, its free memory plus what torch holds unused; else the machine's."""
    if device.type == "cuda" and torch.cuda.is_available():
        free, _ = torch.cuda.mem_get_info(device)
        held = torch.cuda.memory_reserved(device) - torch.cuda.memory_allocated(device)
        return int(free + max(held, 0))
    return machine_free()


class StepRoom:
    """What a step costs where it runs: a fixed part and a part per row, fitted to every step measured."""

    def __init__(self) -> None:
        """Intention: nothing measured yet; until two steps of different sizes are, a row costs at least its own numbers (see `rows`)."""
        self.cost = 0.0
        self.fixed = 0.0
        self.sums = [0.0, 0.0, 0.0, 0.0, 0.0]  # Intention: n, sum of rows, sum of bytes, sum of rows x bytes, sum of rows squared.

    def rows(self, device: torch.device, row_bytes: int) -> int:
        """Intention: how many rows one step may take: the share of the free memory, less the step's fixed part, over the cost of a row (never under one)."""
        # Intention: measure a single row before admitting a GPU batch. Input
        # bytes do not include activations, gradients or optimizer state; using
        # them alone can exhaust the card before the first measurement exists.
        if device.type == "cuda" and not self.sums[0]:
            return 1
        cost = max(float(self.cost), float(row_bytes), 1.0)
        return max(1, int(max(free_on(device) * SHARE - self.fixed, 0.0) // cost))

    def _fit(self, count: int, peak: float) -> None:
        """A step's measure added, and the line through all of them fitted (least squares): bytes = fixed + cost x rows.

        Intention (2026-10-04, review): one measure alone took the step's fixed
        part (optimizer state made on first use, the gate's own temporaries)
        as cost per row, so after a small step the next ones came out needlessly
        small. Fitted over every step, the fixed part is its own; until steps
        of two sizes are seen, the cost is the plain share (bytes over rows).
        """
        n, sx, sy, sxy, sxx = self.sums
        n, sx, sy, sxy, sxx = n + 1, sx + count, sy + peak, sxy + count * peak, sxx + count * count
        self.sums = [n, sx, sy, sxy, sxx]
        spread = n * sxx - sx * sx
        slope = (n * sxy - sx * sy) / spread if spread > 0 else 0.0
        if slope > 0:
            self.cost = slope
            self.fixed = max((sy - slope * sx) / n, 0.0)
        else:
            self.cost, self.fixed = peak / count, 0.0

    def measured(self, device: torch.device, count: int, step):
        """Run `step()`; on the card its peak memory and the rows it took are fitted into the cost. What the step said.

        Intention: the card counts its own peak exactly, so the cost is the
        step's own, measured, not guessed; the processor keeps no such count,
        so there the cost stays at a row's own numbers.
        """
        if device.type != "cuda" or not torch.cuda.is_available():
            return step()
        torch.cuda.reset_peak_memory_stats(device)
        before = torch.cuda.memory_allocated(device)
        said = step()
        peak = torch.cuda.max_memory_allocated(device) - before
        if peak > 0 and count > 0:
            self._fit(int(count), float(peak))
        return said
