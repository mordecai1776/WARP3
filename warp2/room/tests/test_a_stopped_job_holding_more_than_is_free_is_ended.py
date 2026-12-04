# WARP3/warp2/room/tests/test_a_stopped_job_holding_more_than_is_free_is_ended.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/tests/test_a_stopped_job_holding_more_than_is_free_is_ended.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/room/odd_jobs.py (look), warp2/room/budget.py (Budget).
#  Description:
#    An odd job asked to stop that keeps growing is ended when it holds more set aside than the machine has left
#    free, even while the room owed to the rest of the machine reads nought (so "short" reads nought). Fails on the
#    2570 file, which ended only on short > 0: seen 2026-12-03, the dehydrate child held 39 GB set aside with
#    1.8 GB free, short read 0 (owed 0), and it was never ended while train_eye and train_pairs failed for want of
#    memory. (BUILD_LOG 2572) It must also have taken, since it was asked, more than is free: a job starting up
#    that takes a little on the way to its safe place is left (seen 22:02 UTC: the old vault ended 11 s in).
#    The look's trace also carries commit_free and job_held (Codex 765 via Muse 3025).
#  User intention (Andrew, 2026-11-26 23:26): "takes advantage of free ram when it is there and have it do odd
#    jobs"; standing grant 2026-10-16: restart the program when something went wrong. BUILD_LOG 2571.
# ============================================================================
"""A stopped odd job that keeps growing while it holds more than the machine has free is ended."""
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


def _running(tmp_path, holds, ended, rows):
    """Intention: one job started as pid 7 and asked to stop; `holds[0]` is what it sets aside."""
    alive = {7}

    def end(pid):
        ended.append(pid)
        alive.discard(pid)
        return {"kind": "forced", "processes": 1, "made_to": 0}
    how = dict(jobs=(_Job("dehydrate"),), start=lambda state, job: 7, alive=lambda pid: pid in alive,
               taken=lambda pid: 1 * GB, held=lambda pid: holds[0], end=end, record=rows.append)
    assert look(tmp_path, _room(9 * GB, 0), **how)["did"] == "started"
    assert look(tmp_path, _room(1 * GB, 4 * GB), **how)["did"] == "asked to stop"
    return how


def test_growing_while_holding_more_than_is_free_is_ended_though_short_reads_nought(tmp_path):
    holds, ended, rows = [30 * GB], [], []
    how = _running(tmp_path, holds, ended, rows)
    assert look(tmp_path, _room(1 * GB, 0), **how)["did"] == "running"            # short 0; held at stop kept
    holds[0] = 32 * GB                                                             # took 2 GB since, 1 GB free
    did = look(tmp_path, _room(1 * GB, 0), **how)
    assert did["did"] == "ended" and did["short"] == 0 and ended == [7]
    assert rows[-1]["reason"] == "asked to stop, still growing, holding more than the machine has free"
    assert rows[-1]["job_held"] == 32 * GB and "commit_free" in rows[-1]
    row = json.loads((room_folder(tmp_path) / "odd_job_ended.jsonl").read_text().splitlines()[-1])
    assert row["held_at_stop"] == 30 * GB and row["held_after"] == 32 * GB and row["short"] == 0


def test_growing_with_more_free_than_it_holds_and_nothing_short_is_left_running(tmp_path):
    holds, ended, rows = [30 * GB], [], []
    how = _running(tmp_path, holds, ended, rows)
    look(tmp_path, _room(40 * GB, 0), **how)
    holds[0] = 32 * GB
    assert look(tmp_path, _room(40 * GB, 0), **how)["did"] == "running" and not ended
    assert rows[-1]["job_held"] == 32 * GB


def test_a_job_taking_a_little_after_its_stop_is_left_to_reach_its_safe_place(tmp_path):
    """Intention (BUILD_LOG 2572): holding more than is free, but having taken less than is free since it was
    asked - it is finding its safe place, not taking the machine down."""
    holds, ended, rows = [3 * GB], [], []
    how = _running(tmp_path, holds, ended, rows)
    look(tmp_path, _room(2 * GB, 0), **how)
    holds[0] = 3 * GB + GB // 10
    assert look(tmp_path, _room(2 * GB, 0), **how)["did"] == "running" and not ended


def test_commit_free_is_read_before_the_ending_into_receipt_and_trace(tmp_path):
    """Intention (BUILD_LOG 2597, Codex 769 via Muse 3047): the receipt's and the trace's commit_free is the reading
    taken just before end(pid), never one that includes the memory the ending gave back."""
    holds, ended, rows = [30 * GB], [], []
    how = _running(tmp_path, holds, ended, rows)
    freed = [False]
    old_end = how["end"]

    def end(pid):
        freed[0] = True
        return old_end(pid)
    how.update(end=end, commit_free=lambda: 40 * GB if freed[0] else 3 * GB)
    look(tmp_path, _room(1 * GB, 0), **how)
    holds[0] = 32 * GB
    assert look(tmp_path, _room(1 * GB, 0), **how)["did"] == "ended"
    receipt = [json.loads(line) for line in
               (room_folder(tmp_path) / "odd_job_ended.jsonl").read_text(encoding="utf-8").splitlines()][-1]
    assert receipt["commit_free"] == 3 * GB and receipt["commit_free_read"] == "before_end"
    assert rows[-1]["commit_free"] == 3 * GB and rows[-1]["commit_free_read"] == "before_end"
