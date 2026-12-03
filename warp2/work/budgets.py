# WARP3/warp2/work/budgets.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/budgets.py
#  Used by   : warp2/work/ (adaptive lane budgets)
#  Uses      : stdlib only.
#  Description:
#    Adaptive but bounded resource budgets for long-running lanes.
#  User intention (Andrew):
#    Keep work bounded by measured useful throughput.
# ============================================================================
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class AdaptiveBudget:
    """A lane budget that learns from useful throughput within hard bounds."""
    floor_seconds: float = 5.0
    ceiling_seconds: float = 300.0
    seconds: float = 30.0

    def update(self, useful_gain: float, failures: int = 0) -> float:
        """Intention: grow the budget with useful gain, shrink it with failures, keep it between floor and ceiling."""
        gain = max(0.0, min(1.0, float(useful_gain)))
        penalty = min(0.8, max(0.0, float(failures)) * 0.1)
        factor = 1.0 + (gain * 0.25) - penalty
        self.seconds = max(self.floor_seconds, min(self.ceiling_seconds,
                                                    self.seconds * factor))
        return self.seconds

    def snapshot(self) -> dict[str, float]:
        """Intention: the budget's current seconds and its bounds, for reports."""
        return {"seconds": self.seconds, "floor_seconds": self.floor_seconds,
                "ceiling_seconds": self.ceiling_seconds}
