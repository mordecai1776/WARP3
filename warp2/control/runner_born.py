# WARP3/warp2/control/runner_born.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/control/runner_born.py
#  Used by   : warp2/control/restart.py (Restart._start files it in the restart answer, step "runner_born").
#  Uses      : the restart's hands: warp2/control/windows.py WindowsHands.started (Windows' own process table), or a
#              stand-in in tests. Stdlib time only.
#  Description:
#    When the supervisor has seen the new runner beat, it reads that runner's start time itself, from Windows'
#    process table, once, at launch - not from anything the runner or the house wrote. The restart answer
#    (state/control/restart.last.json and restart.log.jsonl) then carries the pid, the start time to the second
#    (UTC), when it was read, and who read it. A start time that cannot be read is None with the reason, never guessed.
#  Seen (2026-12-12): house.log line 14173 names its asker "pid 15996 (python.exe, started 2026-12-12T19:58:35Z)",
#    but the restart that launched 15996 named only the pid, so the start time had one reader.
#  User intention (Andrew, standing): measure, keep everything, say plainly what is known and what is not.
#    Muse 3664 (relay, 2026-12-12): the second reader must be the supervisor's own read of the process creation time
#    at launch, to the second - not the open_session time and not a copy of what it was told.
# ============================================================================
"""The supervisor's own read of a newly launched runner's start time."""
from __future__ import annotations

import time

READ_BY = "supervisor, its own read of Windows' process table at launch"


class RunnerBorn:
    """Intention: one read of a launched runner's start time, filed whole whatever it finds."""

    def __init__(self, hands, clock=time.time) -> None:
        """Intention: the hands that can read a start time (or cannot), and the wall clock for when it was read."""
        self.hands = hands
        self.clock = clock

    def read(self, pid) -> dict:
        """Intention: {pid, started (UTC to the second, or None), read_at, read_by, and why_not when None}."""
        said = {"pid": pid, "started": None, "read_at": _utc(self.clock()), "read_by": READ_BY}
        reader = getattr(self.hands, "started", None)
        if pid is None:
            said["why_not"] = "no new runner was seen"
            return said
        if reader is None:
            said["why_not"] = "these hands cannot read a start time"
            return said
        try:
            began = reader(int(pid))
        except Exception as exc:  # fault: ok - a read that fails is filed with its reason, never guessed
            said["why_not"] = f"the read failed: {type(exc).__name__}: {exc}"
            return said
        if began is None:
            said["why_not"] = "Windows gave no start time for this pid (gone, or not answering)"
            return said
        said["started"] = _utc(float(began))
        return said


def _utc(epoch: float) -> str:
    """Intention: one way to write a time, to the second, in UTC - the same as the house's start line."""
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(epoch))
