# WARP3/warp2/work/side/clocked_child.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/clocked_child.py
#  Used by   : warp2/work/side/turns.py (_run: every step body that runs in a
#              child process).
#  Uses      : projects/behemoth_eye/eye/turn_clock.py (turn).
#  Description:
#    A step's child body run inside the step's turn. The body is the step's
#    own (plain values, so it crosses into a spawned child); this opens the
#    turn's clock in the child before the body starts, so everything the Eye
#    does there reads it and stops at the turn's end where it can stop
#    cleanly, keeping what it did. A body that opens a turn of its own keeps
#    the sooner of the two (turn_clock.turn).
#  User intention (Andrew, 2026-11-09 22:53): "All work on the warp should use
#    a set amount of compute and be built to do so." (2026-11-10 17:02): "why
#    are things going over what is expected it should be built to avoid that
#    to begin with"; (17:10): "Put it in everywhere". Measured that day: a
#    step run here had its turn's clock (BUILD_LOG 1008); a step run in a
#    child had one only if its body opened it, and train_pairs' did not - it
#    ran 6 hours. (BUILD_LOG 1499.)
# ============================================================================
"""A step's child body, run inside the step's turn."""
from __future__ import annotations


class ClockedChild:
    """Intention: the body and its turn's seconds only - plain values, so it crosses into a spawned child."""

    def __init__(self, body, seconds: float) -> None:
        """Intention: the step's own child body, and the seconds its turn was given."""
        self.body = body
        self.seconds = float(seconds)

    @property
    def child_startup(self):
        """Intention (BUILD_LOG 2520): preserve the body's recorder through the clock wrapper, if it has one.

        The supervisor stamps the outer callable before spawn; forwarding the same recorder lets the child's
        own later marks retain that parent boundary. Bodies without startup instrumentation remain unmeasured.
        """
        return getattr(self.body, "child_startup", None)

    def __call__(self):
        """Intention: the body run inside its turn; what it hands back is handed back as it is."""
        from projects.behemoth_eye.eye.turn_clock import turn
        with turn(self.seconds):
            return self.body()
