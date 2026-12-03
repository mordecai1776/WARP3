# WARP3/projects/centering_image/firing_rule.py
#
# ============================================================================
#  Pathway   : WARP3/projects/centering_image/firing_rule.py
#  Used by   : projects/centering_image/concept_recurrence.py, generator.py.
#  Uses      : projects/behemoth_eye/pairs/task_guard.py,
#              projects/behemoth_eye/eye/tags.py.
#  Description:
#    Situational firing rule: decide, per situation, what counts as firing and
#    what makes a concept stop firing once its output has been attached —
#    measured from what is in front of it rather than read off a constant.
#    Bridges to native Behemoth Eye TaskEffectGuard.
#  User intention (Andrew, 2026-09-07):
#    "It should depend on the situation." A fixed pass count, a convergence
#    threshold or an energy budget would each be a hard limit standing in for
#    the judgement, which is the thing this exists to remove.
# ============================================================================
from __future__ import annotations

from typing import Any, Mapping

from behemoth_eye.pairs.task_guard import TaskEffectGuard, SAME, GROWN

__all__ = ["SituationalFiringRule", "TaskEffectGuard", "SAME", "GROWN"]


class SituationalFiringRule:
    """Measures whether a concept is newly firing or has settled in this situation."""

    def __init__(self, default_sensitivity: float = 0.02) -> None:
        self.default_sensitivity = float(default_sensitivity)

    def situational_variance(self, situation_data: Mapping[str, Any] | None = None) -> float:
        """Derive the stability threshold from current situational evidence."""
        if not situation_data:
            return self.default_sensitivity
        evidence = situation_data.get("reader_evidence") or situation_data.get("evidence")
        if isinstance(evidence, (list, tuple)) and evidence:
            scores = [float(e.get("score", 0.5)) for e in evidence if isinstance(e, dict)]
            if len(scores) > 1:
                mean_val = sum(scores) / len(scores)
                variance = sum((s - mean_val) ** 2 for s in scores) / len(scores)
                return max(0.005, min(0.08, float(variance ** 0.5 * 0.1)))
        return self.default_sensitivity

    def is_firing(self, current: float, previous: float | None = None,
                  situation_data: Mapping[str, Any] | None = None) -> bool:
        """Decide whether this activation change constitutes active firing."""
        tol = self.situational_variance(situation_data)
        if previous is None:
            return abs(float(current)) > tol
        return abs(float(current) - float(previous)) > tol
