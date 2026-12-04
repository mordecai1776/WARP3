# WARP3/warp2/room/tests/test_an_odd_job_that_grows_after_its_stop_is_ended.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/tests/test_an_odd_job_that_grows_after_its_stop_is_ended.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/room/odd_jobs.py (look, Slot), warp2/room/budget.py (Budget).
#  Description:
#    An odd job asked to stop that holds more than it did when asked, while the machine is still short, is ended
#    and the ending kept. One that holds the same or less, or a machine that is no longer short, is left to reach
#    its safe place. Fails on the old odd_jobs.py, which had no ending: a job that ignored its stop kept the slot
#    and kept growing (seen 2026-12-03: the dehydrate child, asked at 15:29 UTC, at 34.7 GB set aside four hours
#    later, with the Eye's training failing on MemoryError beside it).
#  User intention (Andrew, 2026-11-26 23:26): "takes advantage of free ram when it is there and have it do odd
#    jobs"; standing grant 2026-10-16: restart the program when something went wrong. BUILD_LOG 2569.
# ============================================================================
"""An odd job that keeps growing after it was asked to stop, while the machine is short, is ended."""
from __future__ import annotations

import json

from warp2.room.budget import Budget
from warp2.room.odd_job import OddJob, room_folder
from warp2.room.odd_jobs import Slot, look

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


def _running(tmp_path, holds, ended):
    """Intention: one job started and running as pid 7; `holds[0]` is what it sets aside; `ended` gathers ends."""
    alive = {7}

    def end(pid):
        ended.append(pid)
        alive.discard(pid)
        return True
    how = dict(jobs=(_Job("dehydrate"),), start=lambda state, job: 7, alive=lambda pid: pid in alive,
               taken=lambda pid: 1 * GB, held=lambda pid: holds[0], end=end)
    assert look(tmp_path, _room(9 * GB, 0), **how)["did"] == "started"
    return how


def test_a_job_that_grows_after_its_stop_while_short_is_ended_and_the_ending_kept(tmp_path):
    holds, ended = [30 * GB], []
    how = _running(tmp_path, holds, ended)
    assert look(tmp_path, _room(1 * GB, 4 * GB), **how)["did"] == "asked to stop"
    assert look(tmp_path, _room(1 * GB, 4 * GB), **how)["did"] == "running"        # what it holds now is kept
    assert not ended
    holds[0] = 32 * GB                                                              # still growing, still short
    did = look(tmp_path, _room(1 * GB, 4 * GB), **how)
    assert did["did"] == "ended" and did["job"] == "dehydrate" and ended == [7]
    row = json.loads((room_folder(tmp_path) / "odd_job_ended.jsonl").read_text().splitlines()[-1])
    assert row["job"] == "dehydrate" and row["held_at_stop"] == 30 * GB and row["pid"] == 7


def test_a_job_winding_down_after_its_stop_is_left_to_reach_its_safe_place(tmp_path):
    holds, ended = [30 * GB], []
    how = _running(tmp_path, holds, ended)
    look(tmp_path, _room(1 * GB, 4 * GB), **how)                                    # asked to stop
    look(tmp_path, _room(1 * GB, 4 * GB), **how)                                    # held kept
    holds[0] = 29 * GB                                                              # going down: stopping
    assert look(tmp_path, _room(1 * GB, 4 * GB), **how)["did"] == "running" and not ended


def test_a_growing_job_is_not_ended_once_the_machine_is_no_longer_short(tmp_path):
    holds, ended = [30 * GB], []
    how = _running(tmp_path, holds, ended)
    look(tmp_path, _room(1 * GB, 4 * GB), **how)
    look(tmp_path, _room(1 * GB, 4 * GB), **how)
    holds[0] = 40 * GB
    # (BUILD_LOG 2571) the room here is more than the job holds: a job holding more than is free counts as short.
    assert look(tmp_path, _room(50 * GB, 4 * GB), **how)["did"] == "running" and not ended


def test_a_job_never_asked_to_stop_is_never_ended(tmp_path):
    holds, ended = [30 * GB], []
    how = _running(tmp_path, holds, ended)
    holds[0] = 50 * GB
    assert not Slot(tmp_path).grows_past_its_stop(Slot(tmp_path).running(), holds[0])
    assert look(tmp_path, _room(9 * GB, 0), **how)["did"] == "running" and not ended


def test_made_up_numbers_never_reach_a_real_process(tmp_path):
    """Intention: with `taken` or `alive` stood in for, the real readings and the real ending are not used."""
    from warp2.room import odd_jobs
    called = []
    real_end, real_held = odd_jobs._end, odd_jobs._held
    try:
        odd_jobs._end = lambda pid: called.append(pid) or True
        odd_jobs._held = lambda pid: called.append(pid) or 99 * GB
        alive = {7}
        how = dict(jobs=(_Job("dehydrate"),), start=lambda state, job: 7, alive=lambda pid: pid in alive,
                   taken=lambda pid: 1 * GB)
        look(tmp_path, _room(9 * GB, 0), **how)
        for _ in range(3):
            look(tmp_path, _room(1 * GB, 4 * GB), **how)
        assert not called
    finally:
        odd_jobs._end, odd_jobs._held = real_end, real_held
