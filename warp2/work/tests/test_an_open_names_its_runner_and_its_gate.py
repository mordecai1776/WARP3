# WARP3/warp2/work/tests/test_an_open_names_its_runner_and_its_gate.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/tests/test_an_open_names_its_runner_and_its_gate.py
#  Used by   : pytest, CHECK_FIXES.bat.
#  Uses      : warp2/work/session.py, warp2/work/came_up_through.py, warp2/work/loop.py.
#  Description:
#    A sitting's open_session entry names its runner's pid and the start-up
#    gate it came up through (the gate's result line, when written, and
#    whether it was written during this start), so a stale healthy record is
#    never read as a good reload.
#  User intention: Andrew's standing grant (2026-10-16); asked by Codex 790 via
#    Muse 3125: "link this old runner's exit cause and the preflight gate's
#    final result to the new session".
# ============================================================================
from __future__ import annotations

import os
import time

from warp2.work.loop import Loop
from warp2.work.session import Session


def _machine(tmp_path):
    root = tmp_path / "tree"
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "thing.py").write_text(
        "# Intention: hold the shrink guard.\ndef hold(n):\n    return max(1, n)\n", encoding="utf-8")
    return Loop(root, tmp_path / "state", run_id="came_up_through")


def _gate(tmp_path, text, age=0.0):
    folder = tmp_path / "state" / "diagnostics"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "tests.out.txt"
    path.write_text(text, encoding="utf-8")
    if age:
        then = time.time() - age
        os.utime(path, (then, then))


def test_the_open_names_this_runner_and_this_starts_gate(tmp_path):
    """Intention: the open entry carries this pid and the gate's result written during this start."""
    machine = _machine(tmp_path)
    _gate(tmp_path, "[  0.7 min] 140 passed, 0 failed, 0 skipped\r\nALL TESTS PASSED\r\n")
    with Session(machine, role="run"):
        pass
    opened = [e for e in machine.pathway.entries() if e.get("verb") == "open_session"][-1]
    came = opened["came_up_through"]
    assert came["pid"] == os.getpid()
    assert "140 passed" in came["gate"]["result"] and "ALL TESTS PASSED" in came["gate"]["result"]
    assert came["gate"]["this_start"] in (True, None)


def test_a_gate_older_than_this_start_is_said_to_be_old(tmp_path):
    """Intention: a gate file from before this process started is never read as this start's gate."""
    machine = _machine(tmp_path)
    _gate(tmp_path, "3 passed, 1 failed\n", age=10 * 365 * 86400)
    with Session(machine, role="run"):
        pass
    gate = [e for e in machine.pathway.entries() if e.get("verb") == "open_session"][-1]["came_up_through"]["gate"]
    assert gate["this_start"] is False
    assert "older" in gate["said"]


def test_no_gate_output_is_said_and_the_open_still_happens(tmp_path):
    """Intention: a missing gate file is said plainly; the open is never stopped by the reading."""
    machine = _machine(tmp_path)
    with Session(machine, role="run"):
        pass
    gate = [e for e in machine.pathway.entries() if e.get("verb") == "open_session"][-1]["came_up_through"]["gate"]
    assert gate["result"] is None and gate["said"] == "no gate output"
