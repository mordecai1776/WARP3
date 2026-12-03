# WARP3/warp2/work/side/eye_debt.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/eye_debt.py
#  Used by   : warp2/work/side/turns.py (SideTurns._run - after every step run in the runner, and around every
#              child's before_child);
#              warp2/work/side/tests/test_the_put_down_is_on_the_line.py.
#  Uses      : projects/behemoth_eye/eye/warp_eye.py (its open-Eye registry and each Eye's `unsaved`, read through
#              sys.modules only - this never loads the Eye); (stdlib) sys, time.
#  Description:
#    WHAT THE RUNNER'S PUT-DOWN OF THE EYE COST, AND WHICH STEPS MADE IT. Before a child takes its turn, the runner
#    saves its own Eye if a save was held back, then lets it go (before_child). On 2026-11-29 that save took
#    4,357 s (06:39-07:51 UTC) and the journal said "train_eye refused, 6 s": the put-down runs before the door,
#    so its time was on no line. This measures it and says it beside the step's own seconds, never joined:
#      put_down = {"seconds": <the put-down>, "for": <the step whose child came next>,
#                  "owed_by": [<the steps that left the runner's Eye with a held-back save>]}.
#    The step whose turn turned an open Eye from saved to held-back is the one that made the debt (Muse-2686: the
#    trainer made the weight; the put-down pays it). A step run while the Eye was already held back is not named
#    again - it cannot be told apart from one that did not touch it.
#  User intention (Andrew, 2026-11-09 22:53): "All work on the warp should use a set amount of compute and be built
#    to do so"; (2026-10-31, "fix everything that is wrong"). A cost on no line cannot be held to any amount.
# ============================================================================
"""What the runner's put-down of its Eye cost, and which steps left it to pay."""
from __future__ import annotations

import sys
import time


def _held_back() -> bool:
    """Intention: whether any Eye open in this process has a save held back - False when the Eye was never loaded."""
    module = sys.modules.get("projects.behemoth_eye.eye.warp_eye")
    registry = getattr(module, "_registry", None)
    if registry is None:
        return False
    try:
        return any(getattr(held, "unsaved", False) for held in list(registry().values()))
    except Exception:  # fault: ok - reading who holds a save back must never stop a turn; nothing is named
        return False


class EyeDebt:
    """Intention: the steps that left the runner's Eye with a save held back, since the last put-down."""

    def __init__(self) -> None:
        """Intention: no one owes anything yet."""
        self.owed_by: list = []
        self._was_held = False

    def before(self) -> None:
        """Intention: whether the Eye was already held back when a step began, so only the step that made it is named."""
        self._was_held = _held_back()

    def after(self, verb: str) -> None:
        """Intention: the step that turned the Eye from saved to held-back is named, once."""
        if _held_back() and not self._was_held and verb not in self.owed_by:
            self.owed_by.append(str(verb))

    def put_down(self, step) -> dict:
        """Intention: the step's before_child, timed; what it cost and who it was paid for. The debt is then paid."""
        owed = list(self.owed_by)
        began = time.monotonic()
        try:
            step.before_child()
        finally:
            self.owed_by = []
            self._was_held = False
        return {"seconds": round(time.monotonic() - began, 3), "for": str(getattr(step, "verb", "")),
                "owed_by": owed}
