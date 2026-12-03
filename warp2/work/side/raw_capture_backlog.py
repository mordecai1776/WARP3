# WARP3/warp2/work/side/raw_capture_backlog.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/raw_capture_backlog.py
#  Used by   : warp2/work/side/turns.py (ORDER);
#              warp2/work/side/tests/test_raw_capture_backlog_step.py.
#  Uses      : warp2/work/side/step.py (Step), warp2/store/raw_captures.py
#              (has_backlog, Turn — one bounded batch, in a child), warp2/settings.py.
#  Description:
#    The Eye's raw capture generations written before they were dehydrated
#    when made, settled by the Warp itself: each turn, one bounded batch —
#    dehydrated into the KG, read back byte for byte, and only then its
#    original compressed and the change logged (raw_captures.py `settle`).
#    The batch runs in a child process, so the bytes it reads are let go when
#    it ends and the runner never grows. The cadence spaces the turns by what
#    each one cost (its ordinary share), so training keeps the machine. A
#    generation already settled has no plain original and is never listed
#    again; when none is left, a turn is one folder listing and does nothing.
#  User intention (Andrew, 2026-11-01): "Wait have the warp itself do it."
#    "everything it makes should be dehydrated when it makes it and put into
#    the kg right then." — this is the same, for what it made before.
# ============================================================================
from __future__ import annotations

from warp2.settings import number
from warp2.work.side.step import Step

# Intention: how long one turn's batch works before it hands the machine back; the cadence then waits about nineteen
# times this (its share) before the next turn. Andrew (2026-11-01, 2:07 AM CST): ten-minute turns - measured that night,
# the step got a turn only every two to three hours behind the other side steps, so 60 s turns would have taken about
# twelve days. The memory floor is still read before every generation in the batch (raw_captures.py batch, _room_for).
TURN_SECONDS = number("WARP3_RAW_CAPTURE_TURN_SECONDS", 600, minimum=1)


class RawCaptureBacklogStep(Step):
    """Settle one bounded batch of the raw capture backlog each turn."""

    verb = "dehydrate_raw_captures"
    target = "state:archive/raw_capture"
    produced = ("store:facts", "state:archive/raw_capture")

    def _archive(self):
        """Intention: where the Eye keeps its raw capture generations in this state."""
        return self.shared.state / "archive" / "raw_capture"

    def child(self):
        """The batch as a child body, or None when nothing waits (the turn is then this listing, run here)."""
        from warp2.store.raw_captures import Turn, has_backlog
        if not has_backlog(self._archive()):
            return None
        return Turn(self.shared.state, float(TURN_SECONDS))

    def body(self) -> dict:
        """Intention: run here only when the child was not wanted — nothing waits, or a stand-in loop; then the batch itself."""
        from warp2.store.raw_captures import batch, has_backlog
        if not has_backlog(self._archive()):
            return {"did": "nothing", "why": "no generation left to settle", "left": 0}
        store = getattr(getattr(self.shared, "loop", None), "store", None)
        return batch(self.shared.state, seconds=float(TURN_SECONDS), store=store)
