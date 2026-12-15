# WARP3/warp2/progress/steps.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/progress/steps.py
#  Used by   : warp2/progress/gather.py.
#  Uses      : warp2/progress/files.py; reads state/work/side_progress.json
#              (warp2/work/side/turns.py — each side step's measured progress).
#  Description:
#    Each side step's measured progress: how many times it was measured, the
#    running mean and spread (Welford, as turns.py keeps them), the smoothed
#    progress and its rate. Only side_progress.json is read — side_gains.json
#    holds the old rule's made-up gains and is left unread on purpose
#    (turns.py, fix 6.1).
#  User intention (Andrew, 2026-10-02): "the GUI must not show things the
#    system does not actually do." 2026-10-16: temperatures, not bars.
# ============================================================================
from __future__ import annotations

import math
from pathlib import Path

from warp2.progress import files


def _number(value) -> float | None:
    """Intention: a real number, or None."""
    return float(value) if type(value) in (int, float) else None


def _step(name: str, held: dict) -> dict:
    """Intention: one step's record, plainly; the spread is the square root of the kept variance."""
    seen = held.get("observations") or {}
    variance = _number(seen.get("variance"))
    return {"step": name, "measured": int(seen.get("count") or 0),
            "mean": _number(seen.get("mean")),
            "spread": math.sqrt(variance) if variance is not None and variance >= 0 else None,
            "progress": _number(held.get("score")), "rate": _number(held.get("rate")),
            # Intention (BUILD_LOG 2976): how good the step's model is now, where the step says (its held-apart score) -
            # what "Each model on its own" shows as Now (warp2/app/parts/model_rows.py).
            "level": _number(held.get("level")),
            "seconds": _number(held.get("seconds"))}


class StepProgress:
    """Every side step's measured progress."""

    def __init__(self, state) -> None:
        """Intention: where the measured progress is kept."""
        self.path = Path(state) / "work" / "side_progress.json"

    def read(self) -> dict:
        """Intention: one line per step, the most measured first; [] when nothing was measured yet."""
        data = files.json_file(self.path) or {}
        steps = [_step(name, held) for name, held in data.items() if isinstance(held, dict)]
        steps.sort(key=lambda s: (-s["measured"], s["step"]))
        return {"steps": steps, "measured_steps": sum(1 for s in steps if s["measured"] > 0)}
