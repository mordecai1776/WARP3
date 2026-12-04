# WARP3/warp2/room/tests/test_a_stopped_job_is_ended_for_short_only_when_it_took_the_shortfall.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/tests/test_a_stopped_job_is_ended_for_short_only_when_it_took_the_shortfall.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/room/odd_jobs.py (look), warp2/room/budget.py (Budget).
#  Description:
#    An odd job asked to stop while the machine is short is ended only when what it took since it was asked is at
#    least what the machine is short by - then it alone is the cause. Fails on the 2572 file, which ended it for
#    any growth at all while short: seen 2026-12-03 22:35-22:50 UTC, jobs just started and asked to stop for
#    their turn were ended 5 to 37 s in, for growing 0.01 to 0.8 GB while starting up, one after another.
#  User intention (Andrew, 2026-11-26 23:26): "takes advantage of free ram when it is there and have it do odd
#    jobs"; standing grant 2026-10-16. BUILD_LOG 2579.
# ============================================================================
"""A stopped odd job is ended on the short path only when it took, since its stop, what the machine is short by."""
from __future__ import annotations

from warp2.room.budget import Budget
from warp2.room.odd_job import OddJob
from warp2.room.odd_jobs import look

GB = 2 ** 30


class _Job(OddJob):
    """Intention: a stand-in job with work."""

    def __init__(self, name):
        self.name = name

    def waits(self, state):
        return True


def _room(free, owed):
    """Intention: a reading of the room made up for the test."""
    return Budget(free=lambda: free, owed=lambda: owed, held=lambda: 0)


def _stopped(tmp_path, holds, ended):
    """Intention: one job started as pid 7, asked to stop, and what it held then kept."""
    alive = {7}

    def end(pid):
        ended.append(pid)
        alive.discard(pid)
        return {"kind": "forced", "processes": 1, "made_to": 0}
    how = dict(jobs=(_Job("dig"),), start=lambda state, job: 7, alive=lambda pid: pid in alive,
               taken=lambda pid: 1 * GB, held=lambda pid: holds[0], end=end)
    assert look(tmp_path, _room(9 * GB, 0), **how)["did"] == "started"
    assert look(tmp_path, _room(3 * GB, 4 * GB), **how)["did"] == "asked to stop"
    assert look(tmp_path, _room(3 * GB, 4 * GB), **how)["did"] == "running"
    return how


def test_a_job_taking_a_little_while_short_is_left_to_reach_its_safe_place(tmp_path):
    holds, ended = [GB // 2], []
    how = _stopped(tmp_path, holds, ended)
    holds[0] = GB // 2 + GB // 10                         # took 0.1 GB; short by 1 GB; holds less than is free
    assert look(tmp_path, _room(3 * GB, 4 * GB), **how)["did"] == "running" and not ended


def test_a_job_that_took_the_whole_shortfall_is_ended(tmp_path):
    holds, ended = [GB // 2], []
    how = _stopped(tmp_path, holds, ended)
    holds[0] = GB // 2 + GB                               # took 1 GB since its stop; short by 1 GB
    did = look(tmp_path, _room(3 * GB, 4 * GB), **how)
    assert did["did"] == "ended" and ended == [7]
