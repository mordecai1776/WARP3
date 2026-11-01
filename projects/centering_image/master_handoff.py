# WARP2/projects/centering_image/master_handoff.py
#
# ============================================================================
#  Pathway   : WARP2/projects/centering_image/master_handoff.py
#  Used by   : projects/centering_image/generator.py, experiment.py.
#  Uses      : projects/behemoth_eye/eye/eye.py.
#  Description:
#    Master handoff: send the settled result to the master ONCE, after the
#    population has stopped firing. Bridges to native Behemoth Eye.
#  User intention (Andrew, 2026-09-07):
#    "Send the settled result to the master ONCE, after the population has
#    stopped firing. This is where the single handoff gets built and measured
#    before the Eye relies on it."
# ============================================================================
from __future__ import annotations

from typing import Any

from behemoth_eye.eye.eye import Eye

__all__ = ["MasterHandoff", "MasterHandoffResult", "RecurrenceNotSettledError", "Eye"]


class RecurrenceNotSettledError(RuntimeError):
    """Raised when handoff is attempted before population has stopped firing."""
    pass


class MasterHandoffResult:
    """The outcome of handing settled recurrence data to the master pair."""

    def __init__(self, output: Any, settled: bool = True) -> None:
        self.output = output
        self.settled = bool(settled)


class MasterHandoff:
    """Send settled result to the master once."""

    def __init__(self, eye: Eye | None = None) -> None:
        self.eye = eye

    def handoff(self, data: Any, settled: bool = True) -> MasterHandoffResult:
        if not settled:
            raise RecurrenceNotSettledError("Cannot hand off to master while recurrence is active.")
        return MasterHandoffResult(data, settled=True)
