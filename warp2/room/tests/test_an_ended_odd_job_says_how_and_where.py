# WARP3/warp2/room/tests/test_an_ended_odd_job_says_how_and_where.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/tests/test_an_ended_odd_job_says_how_and_where.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/room/odd_jobs.py (look, _end), warp2/room/budget.py (Budget).
#  Description:
#    When an odd job is ended for growing after its stop, its receipt in state/room/odd_job_ended.jsonl says how
#    it was ended (forced or asked) and the last line the job said, so a reader knows which unit it had reached
#    and that its unwritten work after that line was lost. Fails on the 2569 odd_jobs.py, whose receipt had
#    neither. Asked by Codex 764, carried by Muse 3018.
#  User intention (Andrew, 2026-10-24): keep everything; say what was done. BUILD_LOG 2570.
# ============================================================================
"""An ended odd job's receipt says how it was ended and where it had got to."""
from __future__ import annotations

import json

from warp2.room.budget import Budget
from warp2.room.odd_job import OddJob, room_folder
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


def _ended_row(tmp_path, end_says):
    """Intention: run a job until it is ended for growing past its stop; the receipt row kept."""
    holds, alive = [30 * GB], {7}

    def end(pid):
        alive.discard(pid)
        return end_says
    how = dict(jobs=(_Job("dehydrate"),), start=lambda state, job: 7, alive=lambda pid: pid in alive,
               taken=lambda pid: 1 * GB, held=lambda pid: holds[0], end=end)
    look(tmp_path, _room(9 * GB, 0), **how)                       # started
    log = room_folder(tmp_path) / "odd_job_dehydrate.log"
    log.write_text("15:29:51 odd job dehydrate: started in spare memory\n"
                   "15:40:00 dehydrate: folder pieces/ab done\n\n", encoding="utf-8")
    look(tmp_path, _room(1 * GB, 4 * GB), **how)                  # asked to stop
    look(tmp_path, _room(1 * GB, 4 * GB), **how)                  # what it holds kept
    holds[0] = 32 * GB
    assert look(tmp_path, _room(1 * GB, 4 * GB), **how)["did"] == "ended"
    return json.loads((room_folder(tmp_path) / "odd_job_ended.jsonl").read_text().splitlines()[-1])


def test_a_forced_ending_is_said_with_the_last_unit_the_job_named(tmp_path):
    row = _ended_row(tmp_path, {"kind": "forced", "processes": 2, "made_to": 0})
    assert row["kind"] == "forced"
    assert row["last_said"] == "15:40:00 dehydrate: folder pieces/ab done"
    assert "lost" in row


def test_an_ending_whose_way_is_not_known_says_unknown_not_cooperative(tmp_path):
    row = _ended_row(tmp_path, True)
    assert row["kind"] == "unknown"
