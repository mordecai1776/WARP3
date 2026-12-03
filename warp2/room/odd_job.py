# WARP3/warp2/room/odd_job.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/odd_job.py
#  Used by   : warp2/room/odd_jobs.py (the list and the look), warp2/room/old_vault_job.py, tests.
#  Uses      : stdlib pathlib.
#  Description:
#    WHAT AN ODD JOB IS: a name, whether it has work now, and the work itself - done in a child of its own in
#    memory that is spare, until it is finished or `stop()` says to stop at the next safe place.
#  User intention (Andrew, 2026-11-26 23:26): "takes advantage of free ram when it is there and have it do odd
#    jobs that would be done other places". BUILD_LOG 2306, 2307.
# ============================================================================
"""The shape every odd job has, and where the odd jobs keep what they know."""
from __future__ import annotations

from pathlib import Path


def room_folder(state) -> Path:
    """Intention: where the odd jobs keep what they know (which is running, what each was seen to take)."""
    return Path(state) / "room"


class OddJob:
    """Intention: one kind of odd job - its name, whether it has work now, and the work itself (done in a child,
    until it is finished or `stop` says to stop)."""

    name = ""
    # Intention (BUILD_LOG 2316): a job that sizes its own work to the memory free at each moment needs no set amount
    # spare to be started - whatever is spare is enough for it.
    adapts = False

    def waits(self, state) -> bool:
        """Intention: whether there is work for this job now."""
        raise NotImplementedError

    def work(self, state, stop, say) -> None:
        """Intention: the work, stopped at its next safe place once `stop()` is true."""
        raise NotImplementedError
