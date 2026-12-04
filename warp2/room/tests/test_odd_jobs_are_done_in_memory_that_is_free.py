# WARP3/warp2/room/tests/test_odd_jobs_are_done_in_memory_that_is_free.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/tests/test_odd_jobs_are_done_in_memory_that_is_free.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/room/odd_jobs.py, warp2/room/budget.py, warp2/corpus/convert/outside.py.
#  Description:
#    With memory spare and no odd job running, the first job on the list that has work is started; the transfer
#    is first on the list; one runs at a time; a job is started only when what it was seen to take is spare; a
#    running job is asked to stop when the machine is short, and the door ends cleanly between handfuls.
#  User intention (Andrew, 2026-11-26 23:26): "takes advantage of free ram when it is there and have it do odd
#    jobs ... the transfer at the top of the list until it is done." BUILD_LOG 2306.
# ============================================================================
"""Odd jobs start in spare memory, the transfer first, one at a time, and stop when the machine is short."""
from __future__ import annotations

from warp2.corpus.convert import outside
from warp2.record.kept_file import write_kept
from warp2.room import odd_jobs
from warp2.room.budget import Budget
from warp2.room.odd_jobs import JOBS, Needs, OddJob, Slot, Transfer, Turns, look

GB = 2 ** 30


class _Job(OddJob):
    """Intention: a stand-in job that has work or not, as told."""

    def __init__(self, name, has_work):
        self.name, self.has_work = name, has_work

    def waits(self, state):
        return self.has_work


def _room(free, owed):
    """Intention: a reading of the room made up for the test."""
    return Budget(free=lambda: free, owed=lambda: owed, held=lambda: 0)


def test_the_transfer_is_first_on_the_list():
    assert JOBS[0].name == "transfer" and isinstance(JOBS[0], Transfer)


def test_the_first_job_with_work_is_started_only_when_memory_is_spare(tmp_path):
    started, alive = [], set()

    def start(state, job):
        started.append(job.name)
        alive.add(100 + len(started))
        return 100 + len(started)
    jobs = (_Job("first", False), _Job("second", True), _Job("third", False))
    how = dict(jobs=jobs, start=start, alive=lambda pid: pid in alive, taken=lambda pid: 3 * GB)
    assert look(tmp_path, _room(2 * GB, 4 * GB), **how)["did"] == "nothing" and not started      # nothing spare
    did = look(tmp_path, _room(6 * GB, 4 * GB), **how)
    assert did["did"] == "started" and did["job"] == "second" and started == ["second"]        # first WITH WORK
    assert look(tmp_path, _room(9 * GB, 4 * GB), **how)["did"] == "running" and started == ["second"]   # one at a time
    assert Needs(tmp_path).of("second") == 3 * GB                                                # what it took is kept
    did = look(tmp_path, _room(1 * GB, 4 * GB), **how)
    assert did["did"] == "asked to stop" and Slot(tmp_path).stop_asked()                         # short: asked to stop
    assert look(tmp_path, _room(1 * GB, 4 * GB), **how)["did"] == "running"                      # asked once
    alive.clear()                                                                                # it stopped
    assert look(tmp_path, _room(6 * GB, 4 * GB), **how)["did"] == "waiting for room"             # 2 GB spare < the 3 it took
    did = look(tmp_path, _room(8 * GB, 4 * GB), **how)
    assert did["did"] == "started" and not Slot(tmp_path).stop_asked() and started == ["second", "second"]


def test_the_transfer_has_work_while_a_named_folder_holds_a_file(tmp_path):
    state, deep = tmp_path / "state", tmp_path / "deep"
    deep.mkdir()
    write_kept(odd_jobs.room_folder(state) / "transfer.json", {"deep": str(deep), "gone": str(tmp_path / "not_there")})
    assert not Transfer().waits(state)
    (deep / "a.txt").write_bytes(b"a line\n" * 2000)
    assert Transfer().waits(state)
    Transfer().work(state, lambda: False, lambda _line: None)
    assert not (deep / "a.txt").exists() and not Transfer().waits(state)                         # in the KG, gone outside


def test_the_door_stops_cleanly_when_asked_and_only_one_run_brings_a_collection_in(tmp_path, monkeypatch):
    state, deep = tmp_path / "state", tmp_path / "deep"
    deep.mkdir()
    for n in range(4):
        (deep / f"file{n}.txt").write_bytes((b"line %d of the file\n" % n) * 3000)
    monkeypatch.setattr(outside.BringIn, "_handfuls", staticmethod(lambda files: ([f] for f in files)))   # one file a handful
    asked = []

    def stop():
        asked.append(1)
        return len(asked) > 2
    done = outside.bring_in(state, "deep", deep, say=lambda _line: None, stop=stop)
    assert 0 < done["files"] < 4 and done["left"] == 4 - done["files"]                           # ended between handfuls
    one = outside.OneAtATime(state, "deep")
    assert one.other() == 0                                                                      # the mark is given back
    again = outside.bring_in(state, "deep", deep, say=lambda _line: None)
    assert again["left"] == 0                                                                    # the next run finishes it


def test_a_job_that_cannot_fit_does_not_block_one_that_can(tmp_path):
    """Intention (BUILD_LOG 2316, 2459): with every waiting job needing more room than is spare, the one whose
    turn it is waits for the room - a job is not run in its place for the sake of it. But a job that CANNOT be
    started now decides nothing: the one that fits goes, and a job that sizes itself to what is free always fits.
    What 2316 was really about - the old vault started and stopped 99 times behind the transfer's 9 GB - is now
    stopped where it happened: a job that cannot be started is never the reason to stop the one working."""
    started = []
    top, low = _Job("top", True), _Job("low", True)
    how = dict(jobs=(top, low), start=lambda state, job: started.append(job.name) or 0, alive=lambda pid: False,
               taken=lambda pid: 0)
    needs = Needs(tmp_path)
    needs.saw("top", 6 * GB)
    needs.saw("low", 6 * GB)
    did = look(tmp_path, _room(5 * GB, 4 * GB), **how)                      # 1 GB spare, both took 6
    assert did["did"] == "waiting for room" and did["job"] == "top" and not started
    low.adapts = True                                                       # one that sizes itself to the room
    did = look(tmp_path, _room(5 * GB, 4 * GB), **how)
    assert did["did"] == "started" and did["job"] == "low" and started == ["low"]
    assert JOBS[0].adapts and [j.adapts for j in JOBS if j.name == "the_old_vault"] == [True]


def test_the_jobs_take_turns_so_the_bottom_of_the_list_is_not_starved(tmp_path):
    """Intention (BUILD_LOG 2459): the strict list starved the jobs at the bottom. Measured on the live warp
    2026-11-30: keep_in_the_pieces_book has work nearly always and sits above the two mines, so dig_the_lab and
    dig_the_compression had not run once in the day since they were built - no log, no line in the needs file.
    The job that has gone longest without a turn goes first among those that have work."""
    started = []
    always, mine = _Job("always_has_work", True), _Job("the_mine", True)
    for job in (always, mine):
        job.adapts = True
    how = dict(jobs=(always, mine), start=lambda state, job: started.append(job.name) or 0,
               alive=lambda pid: False, taken=lambda pid: 0)
    for _each in range(4):
        look(tmp_path, _room(9 * GB, 0), **how)
    assert started == ["always_has_work", "the_mine", "always_has_work", "the_mine"]   # turn and turn about
    assert Turns(tmp_path).waited("the_mine") < Turns(tmp_path).waited("a job that never ran")


def test_a_long_job_is_asked_to_stop_when_another_job_s_turn_has_come(tmp_path):
    """Intention (BUILD_LOG 2459): a job that has waited longer than the running job has been running gets the
    slot - so one long job cannot hold it past another's turn. A job that could not be started anyway is never
    the reason to stop the one working (that is what started and stopped the old vault 99 times)."""
    long_one, waiting = _Job("long_one", True), _Job("waiting", True)
    long_one.adapts = True
    how = dict(jobs=(long_one, waiting), start=lambda state, job: 7, alive=lambda pid: pid == 7,
               taken=lambda pid: 0)
    assert look(tmp_path, _room(9 * GB, 0), **how)["did"] == "started"
    Slot(tmp_path).take("long_one", 7)                                      # running, as of now
    Needs(tmp_path).saw("waiting", 50 * GB)                                 # it could not be started anyway
    assert look(tmp_path, _room(9 * GB, 0), **how)["did"] == "running"      # so it is not a reason to stop
    waiting.adapts = True                                                   # now it fits, and its turn has come
    # (BUILD_LOG 2585) and the running job is past starting: it has said a line of its own since it took the slot
    log = tmp_path / "room" / "odd_job_long_one.log"
    log.write_text("odd job long_one: started in spare memory\nkept a piece\n", encoding="utf-8")
    did = look(tmp_path, _room(9 * GB, 0), **how)
    assert did["did"] == "asked to stop" and did["job"] == "long_one" and Slot(tmp_path).stop_asked()


def test_the_need_comes_down_again_when_a_run_takes_less_than_the_need(tmp_path):
    """Intention (BUILD_LOG 2409): the need only ever went up, so one bad run shut a job out for good - and the
    jobs below it on the list, which are never started in its place, waited with it. Measured on the live warp:
    dehydrate_what_is_not peaked at 5.4 GB in the turn that stuck on 2026-11-28 and was never started again.
    A run that takes less now moves the need halfway down towards it, as the side steps' peaks already do."""
    started, alive, takes = [], set(), [8 * GB]

    def start(state, job):
        started.append(job.name)
        alive.add(7)
        return 7
    jobs = (_Job("only", True),)
    how = dict(jobs=jobs, start=start, alive=lambda pid: pid in alive, taken=lambda pid: takes[0])
    assert look(tmp_path, _room(9 * GB, 0), **how)["did"] == "started"
    look(tmp_path, _room(9 * GB, 0), **how)                                  # measured at 8 GB while it ran
    assert Needs(tmp_path).of("only") == 8 * GB
    alive.clear()                                                            # the run ended
    look(tmp_path, _room(1 * GB, 0), **how)                                  # nothing running: the run settles
    assert Needs(tmp_path).of("only") == 8 * GB                              # that run really took 8
    takes[0] = 2 * GB
    assert look(tmp_path, _room(9 * GB, 0), **how)["did"] == "started"
    look(tmp_path, _room(9 * GB, 0), **how)                                  # this run only took 2 GB
    alive.clear()
    look(tmp_path, _room(1 * GB, 0), **how)
    assert Needs(tmp_path).of("only") == 5 * GB                              # halfway down: (8 + 2) / 2
    for _round in range(3):                                                  # and down again every run like it
        look(tmp_path, _room(9 * GB, 0), **how)
        look(tmp_path, _room(9 * GB, 0), **how)
        alive.clear()
        look(tmp_path, _room(1 * GB, 0), **how)
    assert Needs(tmp_path).of("only") == 2 * GB + 384 * 2**20                # 5 -> 3.5 -> 2.75 -> 2.375 GB
