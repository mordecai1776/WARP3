# WARP3/warp2/record/tests/test_processes.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/tests/test_processes.py
#  Used by   : pytest.
#  Uses      : warp2/record/processes.py; stdlib subprocess, for real processes.
#  Description:
#    The registry held to the thing WARP could not do: tell "it had already
#    exited" apart from "it is alive and I did not recognise it", and stop only
#    what this system owns.
#  User intention (Andrew):
#    "Exact, registry-verified process ownership so a kill never relies on name
#    matching (STOP is precise)."
# ============================================================================
from __future__ import annotations

import subprocess
import sys
import time

import pytest

from warp2.record.processes import GONE, NOT_OURS, RUNNING, STOPPED, Processes, identity


@pytest.fixture(autouse=True)
def _own_runtime(tmp_path, monkeypatch):
    monkeypatch.setenv("WARP3_RUNTIME_DIR", str(tmp_path / "runtime"))
    from warp2.record.locks import close_handles
    close_handles()
    yield
    close_handles()


def _sleeper(seconds: float = 30.0):
    return subprocess.Popen(
        [sys.executable, "-c", f"import time; time.sleep({seconds})"])


def test_a_pid_alone_is_not_an_identity():
    """THE WHOLE REASON THIS FILE EXISTS.

    Intention: process ids are reused, and a kill that matches on the number
    alone will one day stop something that has nothing to do with this system.
    The start time is what makes it exact — together, a pid and the moment it
    started name one process for good.
    """
    mine = identity(None if False else __import__("os").getpid())
    assert mine and mine["started"]
    assert identity(999_999_999) is None
    assert identity(0) is None
    assert identity(-1) is None


def test_a_registered_process_is_seen_as_running_and_then_as_gone(tmp_path):
    board = Processes()
    other = _sleeper(30.0)
    try:
        board.register("worker", pid=other.pid)
        assert [row["state"] for row in board.snapshot()] == [RUNNING]
    finally:
        other.kill()
        other.wait(timeout=20)
    for _ in range(60):
        if board.snapshot()[0]["state"] == GONE:
            break
        time.sleep(0.05)
    assert board.snapshot()[0]["state"] == GONE
    assert board.prune() == 1
    assert board.snapshot() == []


def test_a_reused_pid_is_not_ours_and_says_so(tmp_path):
    """THE DISTINCTION WARP'S REPORT COULD NOT MAKE.

    Intention: on 2026-08-08 a run wedged for fifteen minutes, Andrew pressed
    ALL_STOP, and the report read "stale" for the very process that was stuck.
    That is either "it had already exited, nothing to do" — fine — or "it is
    alive and I did not recognise it", which is a kill switch declining to kill.
    Here a live process is registered under a start time that is not its own,
    and the registry says NOT OURS rather than gone.
    """
    board = Processes()
    other = _sleeper(30.0)
    try:
        board.register("worker", pid=other.pid)
        rows = board._read()
        rows[0]["started"] = "a-different-moment"
        board._write(rows)
        assert board.snapshot()[0]["state"] == NOT_OURS
        said = board.stop_all()
        assert said[0]["outcome"] == NOT_OURS
        assert "belongs to something else" in said[0]["why"]
        # And it was NOT killed, because it is not ours.
        assert other.poll() is None
    finally:
        other.kill()
        other.wait(timeout=20)


def test_stopping_says_what_happened_to_every_one(tmp_path):
    """FOUR ANSWERS, NEVER ONE WORD.

    Intention: stopped, already gone, not ours any more, or refused with the
    reason. WARP collapsed the middle two into "stale" and made the most
    important question of that fifteen minutes unanswerable.
    """
    board = Processes()
    alive = _sleeper(30.0)
    dead = _sleeper(30.0)
    try:
        board.register("alive", pid=alive.pid)
        board.register("dead", pid=dead.pid)
        # It exits and is reaped, so by the time the halt looks it is simply
        # not there — which is a different fact from "I did not recognise it".
        dead.kill()
        dead.wait(timeout=20)
        said = {row["role"]: row["outcome"] for row in board.stop_all()}
        assert said["alive"] == STOPPED
        assert said["dead"] == GONE
        assert alive.poll() is not None, "the live one was not stopped"
        # Everything it stopped is out of the registry; nothing lingers.
        assert [row["role"] for row in board.snapshot()] == []
    finally:
        alive.kill()


def test_the_process_doing_the_stopping_is_kept(tmp_path):
    # Intention: a halt that kills the process running the halt cannot report
    # what it did.
    import os
    board = Processes()
    board.register("launcher")
    said = board.stop_all()
    assert said[0]["outcome"] == "kept"
    assert said[0]["pid"] == os.getpid()
    assert [row["role"] for row in board.snapshot()] == ["launcher"]


def test_the_registry_lives_with_the_volatile_state(tmp_path):
    """Intention: a list of live process ids is the definition of volatile. In
    the synced tree it would arrive on another machine and describe processes
    that never existed there."""
    from warp2.record.processes import register_path
    assert str(tmp_path / "runtime") in str(register_path())


def test_a_registry_file_that_will_not_parse_is_not_a_crash(tmp_path):
    # Intention: a half-written file is a thing that happens, and it means "no
    # processes" — which is a state the system already knows how to be in.
    board = Processes()
    board.path.parent.mkdir(parents=True, exist_ok=True)
    board.path.write_text("{ not json", encoding="utf-8")
    assert board.snapshot() == []
    assert board.register("worker")["registered"] is True


def test_the_register_asks_the_machine_once_for_every_row(tmp_path, monkeypatch):
    """Intention (BUILD_LOG 939): on Windows the states of all rows come from ONE question; a row whose start differs
    is not ours, one the machine lost is gone, and when the machine does not answer every row is unsure."""
    from types import SimpleNamespace
    from warp2.record import processes as module
    monkeypatch.setattr(module, "WINDOWS", True)
    asked = []

    def ask(pids):
        asked.append(list(pids))
        return SimpleNamespace(returncode=0, stdout="11 100\n12 200\n13 -\n")
    monkeypatch.setattr(module, "_ask_windows_starts", ask)
    rows = [{"pid": 11, "started": "100"}, {"pid": 12, "started": "999"}, {"pid": 13, "started": "1"}, {"pid": 0}]
    book = module.Processes(tmp_path / "processes.json")
    assert book._states(rows) == [module.RUNNING, module.NOT_OURS, module.GONE, module.GONE]
    assert asked == [[11, 12, 13]], "one question for all the rows"
    monkeypatch.setattr(module, "_ask_windows_starts", lambda pids: (_ for _ in ()).throw(OSError("no powershell")))
    assert book._states(rows[:3]) == [module.UNSURE] * 3
