# WARP3/warp2/work/tests/test_the_open_names_the_step_code_it_runs.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/tests/test_the_open_names_the_step_code_it_runs.py
#  Used by   : pytest, CHECK_FIXES.bat.
#  Uses      : warp2/work/session.py, warp2/work/came_up_through.py, warp2/work/loop.py.
#  Description:
#    A sitting's open_session entry carries, in the same record as the gate
#    line, the sha256 of loop.py's and terminal_packet.py's source bytes, so
#    "which loop.py came up through which gate" is read off one line.
#  User intention: Andrew's standing grant (2026-10-16); asked by Muse 3674:
#    "will the start-up gate result be filed beside the reload line with the
#    loop.py hash in the same record".
# ============================================================================
from __future__ import annotations

import hashlib
import importlib.util
from pathlib import Path

from warp2.work.loop import Loop
from warp2.work.session import Session


def _machine(tmp_path):
    """Intention: a small machine with one source file, as the other open tests make it."""
    root = tmp_path / "tree"
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "thing.py").write_text(
        "# Intention: hold the shrink guard.\ndef hold(n):\n    return max(1, n)\n", encoding="utf-8")
    return Loop(root, tmp_path / "state", run_id="open_names_step_code")


def _sha(name):
    """Intention: the sha256 of a module's source bytes, found the same way a reader would."""
    return hashlib.sha256(Path(importlib.util.find_spec(name).origin).read_bytes()).hexdigest()


def test_the_open_carries_the_gate_and_loop_hash_in_one_record(tmp_path):
    """Intention: gate and loop.py hash sit in the same open_session entry, and the hash is loop.py's real one."""
    machine = _machine(tmp_path)
    folder = tmp_path / "state" / "diagnostics"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "tests.out.txt").write_text("[  0.7 min] 140 passed, 0 failed\n", encoding="utf-8")
    with Session(machine, role="run"):
        pass
    came = [e for e in machine.pathway.entries() if e.get("verb") == "open_session"][-1]["came_up_through"]
    assert "140 passed" in came["gate"]["result"]
    assert came["code_sha256"]["warp2.work.loop"] == _sha("warp2.work.loop")
    assert came["code_sha256"]["warp2.control.terminal_packet"] == _sha("warp2.control.terminal_packet")
