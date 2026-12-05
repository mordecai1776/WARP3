# WARP3/warp2/work/came_up_through.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/came_up_through.py
#  Used by   : warp2/work/session.py (Session.open, written into open_session),
#              warp2/work/tests/test_an_open_names_its_runner_and_its_gate.py.
#  Uses      : (stdlib) os, time, pathlib; psutil when present (process start).
#  Description:
#    What a new sitting came up through, said in its own open_session entry:
#    this runner's pid, and the start-up gate's last result line
#    (state/diagnostics/tests.out.txt) with when it was written and whether it
#    was written during THIS process's start. With the pid in the open, the
#    restart answer (restart.log.jsonl, step "launched": process == pid) and
#    the cut sitting before it (sittings(): stop_cause by the old pid) can be
#    tied to this session without guessing from times. It never raises.
#  User intention: Andrew's standing grant (2026-10-16) to fix what is found;
#    the question is Codex 790 via Muse 3125 (a contact's suggestion, judged on
#    its merits): "link this old runner's exit cause and the preflight gate's
#    final result to the new session, so a stale healthy record cannot be
#    mistaken for a successful reload while the gate is still running."
# ============================================================================
from __future__ import annotations

import os
import time
from pathlib import Path

# Intention: the gate's result lines, as run_tests.py writes them.
_RESULT_MARKS = ("passed", "failed", "ALL TESTS PASSED", "TESTS FAILED")
# Intention: slack, in seconds, for a gate written just before this process
# was counted as started (the gate runs inside the same launched start).
_SLACK = 5.0


class CameUpThrough:
    """Intention: one reading, at open, of the runner's pid and the gate it came up through; never raises."""

    def __init__(self, state: Path, pid: int | None = None) -> None:
        """Intention: the state folder to read the gate from, and the pid (this process by default)."""
        self.state = Path(state)
        self.pid = int(pid) if pid is not None else os.getpid()

    def started(self) -> float | None:
        """Intention: when this process started (seconds); None when it cannot be read."""
        try:
            import psutil
            return float(psutil.Process(self.pid).create_time())
        except Exception:  # noqa: BLE001  # fault: ok None is said in the gate reading as "this start's time is unknown"
            return None

    def gate(self) -> dict:
        """Intention: the gate's last result line, when it was written, and whether it is this start's own."""
        path = self.state / "diagnostics" / "tests.out.txt"
        try:
            written = path.stat().st_mtime
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            return {"result": None, "written": None, "this_start": False, "said": "no gate output"}
        found = [line.strip() for line in lines if any(mark in line for mark in _RESULT_MARKS)]
        started = self.started()
        this_start = None if started is None else written >= started - _SLACK
        return {"result": " | ".join(found[-2:]) or None,
                "written": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(written)),
                "this_start": this_start,
                "said": "" if this_start else ("the gate output is older than this start"
                                               if this_start is False else "this start's time is unknown")}

    def read(self) -> dict:
        """Intention: the whole reading for the open_session entry."""
        try:
            return {"pid": self.pid, "gate": self.gate()}
        except Exception as error:  # noqa: BLE001  # fault: ok an open is never stopped by this reading; what went wrong is said in the entry
            return {"pid": self.pid, "gate": None, "said": f"{type(error).__name__}: {error}"}
