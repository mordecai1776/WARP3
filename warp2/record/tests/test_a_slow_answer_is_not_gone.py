# WARP2/warp2/record/tests/test_a_slow_answer_is_not_gone.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/record/tests/test_a_slow_answer_is_not_gone.py
#  Used by   : pytest (and the plain runner on the Linux VM — no pytest import).
#  Uses      : warp2/record/processes.py, warp2/control/windows.py; stdlib
#              json, subprocess.
#  Description:
#    On Windows a process's start time comes from PowerShell, which can take
#    longer than its timeout when memory is short. That slow answer used to
#    read as "gone": the watcher then saw no runner and force-restarted a live
#    one (2026-10-17 02:05 and 02:43 UTC), and any process registering dropped
#    the runner's row. These tests stand in for that slow machine.
#  User intention (Andrew, 2026-10-16): get everything in working order; a
#    restart must not throw away work in hand for no reason.
# ============================================================================
from __future__ import annotations

import json
import os
import subprocess

from warp2.record import processes as procs

GHOST_PID = 999_999_1  # Intention: a pid with no /proc entry, so the Windows path is the one asked.


def _slow_machine(monkeypatch, tmp_path):
    """Intention: a Windows machine whose PowerShell never answers in time."""
    monkeypatch.setenv("WARP2_RUNTIME_DIR", str(tmp_path / "runtime"))
    monkeypatch.setattr(procs, "WINDOWS", True)

    def too_slow(*args, **kwargs):
        raise subprocess.TimeoutExpired(cmd=args[0] if args else "powershell", timeout=10)
    monkeypatch.setattr(procs.subprocess, "run", too_slow)


def _write_runner_row(path):
    """Intention: a registry holding one runner row, as the runner writes it at boot."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"processes": [
        {"pid": GHOST_PID, "started": "638000000000000000", "role": "run", "argv": "warp2.run"}]}),
        encoding="utf-8")


def test_a_start_time_that_does_not_come_in_time_is_unsure_not_gone(tmp_path, monkeypatch):
    _slow_machine(monkeypatch, tmp_path)
    board = procs.Processes(tmp_path / "reg.json")
    _write_runner_row(board.path)
    states = [row["state"] for row in board.snapshot()]
    assert states == ["unsure"], f"a slow answer read as {states}"


def test_registering_another_process_keeps_the_runner_it_could_not_check(tmp_path, monkeypatch):
    _slow_machine(monkeypatch, tmp_path)
    board = procs.Processes(tmp_path / "reg.json")
    _write_runner_row(board.path)
    monkeypatch.setattr(procs, "identity",
                        lambda pid: {"pid": int(pid), "started": "1", "argv": "child"})
    board.register("child", pid=os.getpid())
    roles = sorted(row["role"] for row in json.loads(board.path.read_text(encoding="utf-8"))["processes"])
    assert roles == ["child", "run"], f"the runner's row was dropped: {roles}"


def test_the_watcher_still_sees_a_runner_it_could_not_check(tmp_path, monkeypatch):
    _slow_machine(monkeypatch, tmp_path)
    _write_runner_row(procs.register_path())
    from warp2.control.windows import WindowsHands
    assert WindowsHands().registered() == [{"pid": GHOST_PID, "role": "run"}]


def test_a_clear_no_from_the_machine_is_still_gone(tmp_path, monkeypatch):
    monkeypatch.setenv("WARP2_RUNTIME_DIR", str(tmp_path / "runtime"))
    monkeypatch.setattr(procs, "WINDOWS", True)
    monkeypatch.setattr(procs.subprocess, "run",
                        lambda *a, **k: subprocess.CompletedProcess(a, 1, stdout="", stderr="no such process"))
    board = procs.Processes(tmp_path / "reg.json")
    _write_runner_row(board.path)
    assert [row["state"] for row in board.snapshot()] == ["gone"]
    from warp2.control.windows import WindowsHands
    _write_runner_row(procs.register_path())
    assert WindowsHands().registered() == []
