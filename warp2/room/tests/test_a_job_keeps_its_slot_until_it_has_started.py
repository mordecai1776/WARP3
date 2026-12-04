# WARP3/warp2/room/tests/test_a_job_keeps_its_slot_until_it_has_started.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/tests/test_a_job_keeps_its_slot_until_it_has_started.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/room/odd_jobs.py (look, Slot), warp2/room/budget.py (Budget).
#  Description:
#    An odd job is asked to stop for another job's turn only once it has said a line of its own since it took the
#    slot. Fails on the 2579 file, which asked every just-started job to stop at once (every waiting job had waited
#    longer than it had run): seen 2026-12-03 23:35-23:50 UTC, keep_eye_book_small started four times and ended
#    15 to 35 s in each time, before doing any work. A stop for memory is still asked while it starts. And an
#    ending's receipt carries the inputs it was decided on (Codex 766 via Muse 3032).
#  User intention (Andrew, 2026-11-26 23:26): "takes advantage of free ram when it is there and have it do odd
#    jobs"; standing grant 2026-10-16. BUILD_LOG 2585.
# ============================================================================
"""A job keeps the odd-job slot until it has started; an ending says what it was decided on."""
from __future__ import annotations

import json
import time

from warp2.room.budget import Budget
from warp2.room.odd_job import OddJob
from warp2.room.odd_jobs import Slot, look

GB = 2 ** 30


class _Job(OddJob):
    """Intention: a stand-in job with work that sizes itself to the room."""

    adapts = True

    def __init__(self, name):
        self.name = name

    def waits(self, state):
        return True


def _room(free, owed):
    """Intention: a reading of the room made up for the test."""
    return Budget(free=lambda: free, owed=lambda: owed, held=lambda: 0)


def _say(tmp_path, name, *lines):
    """Intention: lines in the job's log, as its child writes them."""
    log = tmp_path / "room" / f"odd_job_{name}.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("a", encoding="utf-8") as out:
        for line in lines:
            out.write(time.strftime("%H:%M:%S ") + line + "\n")


def _started(tmp_path, holds=None, ended=None):
    """Intention: 'first' started as pid 7 with 'second' waiting behind it; the old run's lines in its log."""
    _say(tmp_path, "first", "odd job first: started in spare memory", "did a piece",
         "odd job first: stopped - stop requested")
    alive = {7}

    def end(pid):
        (ended if ended is not None else []).append(pid)
        alive.discard(pid)
        return {"kind": "forced", "processes": 1, "made_to": 0}
    how = dict(jobs=(_Job("first"),), start=lambda state, job: 7, alive=lambda pid: pid in alive,
               taken=lambda pid: GB, held=lambda pid: (holds or [GB])[0], end=end)
    time.sleep(0.05)
    assert look(tmp_path, _room(9 * GB, 0), **how)["did"] == "started"
    time.sleep(0.05)
    return dict(how, jobs=(_Job("first"), _Job("second")))          # 'second' has waited since the clock began


def test_a_just_started_job_is_not_asked_to_stop_for_a_turn(tmp_path):
    how = _started(tmp_path)
    assert look(tmp_path, _room(9 * GB, 0), **how)["did"] == "running"          # not written since it took the slot
    _say(tmp_path, "first", "odd job first: started in spare memory")
    assert look(tmp_path, _room(9 * GB, 0), **how)["did"] == "running"          # said only its start
    assert not Slot(tmp_path).stop_asked()


def test_once_it_has_said_a_line_of_its_own_the_next_turn_comes(tmp_path):
    how = _started(tmp_path)
    _say(tmp_path, "first", "odd job first: started in spare memory", "kept one piece")
    did = look(tmp_path, _room(9 * GB, 0), **how)
    assert did["did"] == "asked to stop" and did["job"] == "first" and Slot(tmp_path).stop_asked()


def test_a_starting_job_is_still_asked_to_stop_for_memory(tmp_path):
    how = _started(tmp_path)
    assert look(tmp_path, _room(1 * GB, 4 * GB), **how)["did"] == "asked to stop"


def test_an_ending_says_what_it_was_decided_on(tmp_path):
    holds, ended = [GB // 2], []
    how = _started(tmp_path, holds, ended)
    assert look(tmp_path, _room(3 * GB, 4 * GB), **how)["did"] == "asked to stop"
    assert look(tmp_path, _room(3 * GB, 4 * GB), **how)["did"] == "running"
    holds[0] = GB // 2 + 2 * GB
    assert look(tmp_path, _room(3 * GB, 4 * GB), **how)["did"] == "ended" and ended == [7]
    row = json.loads((tmp_path / "room" / "odd_job_ended.jsonl").read_text().splitlines()[-1])
    assert row["free"] == 3 * GB and row["owed"] == 4 * GB and row["short"] == GB
    assert row["held_at_stop"] == GB // 2 and row["held_after"] == GB // 2 + 2 * GB
    assert row["cause"] is True and row["over"] is False and "commit_free" in row
