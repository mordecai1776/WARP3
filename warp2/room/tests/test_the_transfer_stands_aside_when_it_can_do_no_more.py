# WARP3/warp2/room/tests/test_the_transfer_stands_aside_when_it_can_do_no_more.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/tests/test_the_transfer_stands_aside_when_it_can_do_no_more.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/room/odd_jobs.py (Transfer, held_now, whole_and_empty, LEFT, look), warp2/room/odd_job.py
#              (room_folder), warp2/room/budget.py, warp2/corpus/convert/outside.py (stood in for),
#              warp2/record/kept_file.py.
#  Description:
#    The transfer is first on the list of odd jobs. When a whole run of it brings nothing in, what is left outside
#    is something it cannot bring in yet. It then has no work until that folder changes, so the jobs below it -
#    the ones that dehydrate, tag and keep in the pieces book - get the spare memory. A run that brought files in,
#    a run told to stop, and a run another process was doing do not make it stand aside.
#  User intention (Andrew, 2026-11-28 14:23): "We need to keep the warp files dehydrated. Is everything being
#    dehydrated?" It was not: the transfer was started 603 times for nothing, ahead of the dehydrate jobs.
#    BUILD_LOG 2378.
# ============================================================================
"""A transfer that can bring no more in has no work, until the folder outside changes."""
from __future__ import annotations

from warp2.corpus.convert import outside
from warp2.record.kept_file import read_kept, write_kept
from warp2.room.budget import Budget
from warp2.room.odd_job import OddJob, room_folder
from warp2.room.odd_jobs import LEFT, Transfer, held_now, look, whole_and_empty

GB = 2 ** 30


def _outside(tmp_path, names=("a.txt", "b.txt")):
    """Intention: a state, and a folder outside it named for the transfer, holding these files."""
    state, folder = tmp_path / "state", tmp_path / "deep"
    folder.mkdir(parents=True)
    for name in names:
        (folder / name).write_text("kept no smaller " + name, encoding="utf-8")
    write_kept(room_folder(state) / "transfer.json", {"deep": str(folder)})
    return state, folder


def _door(monkeypatch, done):
    """Intention: the door stood in for - a run that comes to `done` and touches nothing; how often it was used."""
    used = []

    def bring_in(state, collection, root, say=print, seconds=None, stop=None):
        used.append(collection)
        return dict(done)
    monkeypatch.setattr(outside, "bring_in", bring_in)
    return used


def test_a_whole_run_that_brought_nothing_in_leaves_the_transfer_with_no_work(tmp_path, monkeypatch):
    state, folder = _outside(tmp_path)
    used, said = _door(monkeypatch, {"files": 0, "left": 2}), []
    job = Transfer()
    assert job.waits(state)                                             # files outside: work
    job.work(state, lambda: False, said.append)
    assert used == ["deep"] and not job.waits(state)                    # gone through, nothing came in: no work
    assert read_kept(room_folder(state) / LEFT, dict)["deep"] == held_now(folder)
    assert any("stands aside" in line for line in said)                 # and it is said


def test_a_change_outside_gives_the_transfer_work_again(tmp_path, monkeypatch):
    state, folder = _outside(tmp_path)
    _door(monkeypatch, {"files": 0, "left": 2})
    job = Transfer()
    job.work(state, lambda: False, lambda line: None)
    assert not job.waits(state)
    (folder / "c.txt").write_text("new", encoding="utf-8")              # a file added
    assert job.waits(state)
    job.work(state, lambda: False, lambda line: None)
    assert not job.waits(state)
    (folder / "a.txt").write_text("kept no smaller a.txt and more", encoding="utf-8")   # a file changed
    assert job.waits(state)


def test_a_run_that_took_files_or_was_stopped_or_was_anothers_does_not_stand_aside(tmp_path, monkeypatch):
    state, _folder = _outside(tmp_path)
    job = Transfer()
    _door(monkeypatch, {"files": 3, "left": 2})
    job.work(state, lambda: False, lambda line: None)
    assert job.waits(state)                                             # it brought files in: it goes again
    _door(monkeypatch, {"files": 0, "left": 2, "other_run": 77})
    job.work(state, lambda: False, lambda line: None)
    assert job.waits(state)                                             # another run had the folder
    asked = iter([False, True, True])
    _door(monkeypatch, {"files": 0, "left": 2})
    job.work(state, lambda: next(asked), lambda line: None)
    assert job.waits(state)                                             # told to stop part way: not a whole run
    assert not whole_and_empty(None) and not whole_and_empty({"files": 0, "left": 0})


def test_an_empty_folder_outside_is_no_work(tmp_path):
    state, _folder = _outside(tmp_path, names=())
    assert not Transfer().waits(state)


class _Below(OddJob):
    """Intention: a stand-in for a job lower on the list that always has work."""

    name = "below"

    def waits(self, state):
        return True


def test_the_job_below_gets_the_spare_memory_once_the_transfer_stands_aside(tmp_path, monkeypatch):
    state, _folder = _outside(tmp_path)
    _door(monkeypatch, {"files": 0, "left": 2})
    transfer, started = Transfer(), []

    def start(at, job):
        started.append(job.name)
        return 100 + len(started)
    how = dict(jobs=(transfer, _Below()), start=start, alive=lambda pid: False, taken=lambda pid: 0)
    room = Budget(free=lambda: 9 * GB, owed=lambda: 4 * GB, held=lambda: 0)
    assert look(state, room, **how)["job"] == "transfer"                # first: the transfer
    transfer.work(state, lambda: False, lambda line: None)              # its whole run brings nothing in
    assert look(state, room, **how)["job"] == "below" and started == ["transfer", "below"]
