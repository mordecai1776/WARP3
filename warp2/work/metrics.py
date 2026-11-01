# WARP2/warp2/work/metrics.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/metrics.py
#  Used by   : warp2/work/ (run comparison metrics)
#  Uses      : stdlib only.
#  Description:
#    Small, durable metrics for comparing adaptive and fixed-schedule runs.
#  User intention (Andrew):
#    Compare adaptive against baseline runs with measured rates.
# ============================================================================
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RunMetrics:
    """Intention: track verified work, failure rates, and gains per unit time."""
    mode: str
    hours: float
    verified_work: int = 0
    useful_gain: float = 0.0
    failures: int = 0
    starvation_seconds: float = 0.0
    recovery_seconds: float = 0.0

    def rates(self) -> dict[str, float | str]:
        """Intention: turn the run's totals into per-hour rates and a failure rate so runs can be compared."""
        hours = max(float(self.hours), 1e-9)
        return {
            "mode": self.mode,
            "verified_work_per_hour": self.verified_work / hours,
            "gain_per_hour": float(self.useful_gain) / hours,
            "failure_rate": self.failures / max(self.verified_work + self.failures, 1),
            "starvation_seconds": float(self.starvation_seconds),
            "recovery_seconds": float(self.recovery_seconds),
        }


def compare(adaptive: RunMetrics, baseline: RunMetrics) -> dict:
    """Return adaptive-minus-baseline rates for an honest control comparison."""
    a, b = adaptive.rates(), baseline.rates()
    return {
        "adaptive": a,
        "baseline": b,
        "delta": {
            key: a[key] - b[key] for key in (
                "verified_work_per_hour", "gain_per_hour", "failure_rate",
                "starvation_seconds", "recovery_seconds")
        },
    }
