# WARP3/warp2/train/adaptive_budget.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/adaptive_budget.py
#  Used by   : warp2/train/ (adaptive budget allocation)
#  Uses      : stdlib only.
#  Description:
#    Evidence-based allocation for research and training rounds.
#  User intention (Andrew):
#    Allocate compute and research by measured verified gain per unit time.
# ============================================================================
from __future__ import annotations

from typing import Any, Iterable


def gain_per_second(gain: float, seconds: float) -> float:
    """Normalize verified improvement by measured wall time."""
    return float(gain) / max(float(seconds), 1.0)


def rank_budgets(observations: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Rank strategies by verified gain per unit time, with safe defaults."""
    ranked = []
    for row in observations:
        item = dict(row)
        rate = gain_per_second(item.get("verified_gain", item.get("gain", 0.0)),
                               item.get("seconds", 1.0))
        item["gain_per_second"] = rate
        ranked.append(item)
    return sorted(ranked, key=lambda value: value["gain_per_second"], reverse=True)


def budget_share(observations: Iterable[dict[str, Any]]) -> dict[str, float]:
    """Convert positive measured rates into adaptive shares that sum to one."""
    ranked = rank_budgets(observations)
    weights = {str(row.get("name", row.get("strategy", i))): max(0.0, row["gain_per_second"])
               for i, row in enumerate(ranked)}
    total = sum(weights.values())
    if total <= 0.0:
        equal = 1.0 / len(weights) if weights else 0.0
        return {name: equal for name in weights}
    return {name: value / total for name, value in weights.items()}
