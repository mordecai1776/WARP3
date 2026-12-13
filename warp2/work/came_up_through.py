# WARP3/warp2/work/came_up_through.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/came_up_through.py
#  Used by   : warp2/work/session.py (Session.open, written into open_session),
#              warp2/work/tests/test_an_open_names_its_runner_and_its_gate.py.
#  Uses      : (stdlib) os, sys, time, hashlib, pathlib; psutil when present (process start);
#              warp2/record/loaded_code.py and warp2/record/supervisor.py (the writer, BUILD_LOG 2889).
#  Description:
#    What a new sitting came up through, said in its own open_session entry:
#    this runner's pid, and the start-up gate's last result line
#    (state/diagnostics/tests.out.txt) with when it was written and whether it
#    was written during THIS process's start. With the pid in the open, the
#    restart answer (restart.log.jsonl, step "launched": process == pid) and
#    the cut sitting before it (sittings(): stop_cause by the old pid) can be
#    tied to this session without guessing from times. It never raises.
#    BUILD_LOG 2889 (Muse 3591): the open also records the receipt WRITER this
#    runner started with - supervisor.py and loaded_code.py hashed as loaded
#    (the same hash every child line's "writer" carries) and the sha256 of
#    their source bytes (the number a build log can carry; the loaded hash
#    depends on the Python version, so only the runner can make it).
#    BUILD_LOG 2908 (Muse 3674): the open also names the step code it runs -
#    the sha256 of loop.py's and terminal_packet.py's source bytes as found
#    at open - so the gate line and the loop.py hash sit in ONE record and a
#    reader never joins them by hand.
#    BUILD_LOG 2909 (Muse 3676/3680): that hash is the SOURCE ON DISK AT OPEN,
#    read seconds after the process imported loop.py, not proof of the loaded
#    bytes. So each file also says its last-change time and whether it changed
#    after this process started ("changed_after_start"): False means the bytes
#    hashed are the bytes the process found when it started; True or None means
#    the hash may not be the loaded code, and the entry says so.
#  User intention: Andrew's standing grant (2026-10-16) to fix what is found;
#    the question is Codex 790 via Muse 3125 (a contact's suggestion, judged on
#    its merits): "link this old runner's exit cause and the preflight gate's
#    final result to the new session, so a stale healthy record cannot be
#    mistaken for a successful reload while the gate is still running."
# ============================================================================
from __future__ import annotations

import hashlib
import os
import sys
import time
from pathlib import Path

# Intention: the gate's result lines, as run_tests.py writes them.
_RESULT_MARKS = ("passed", "failed", "ALL TESTS PASSED", "TESTS FAILED")
# Intention: slack, in seconds, for a gate written just before this process
# was counted as started (the gate runs inside the same launched start).
_SLACK = 5.0
# Intention (Muse 3674): the step code named in the open beside the gate.
_STEP_CODE = ("warp2.work.loop", "warp2.control.terminal_packet")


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

    def writer(self) -> dict:
        """Intention (Muse 3591): the receipt writer as this runner loaded it at start - the reference each child
        line's "writer" is checked against - and the sha256 of each writer file's source bytes, the number the
        build log carries for the build that wrote them."""
        try:
            from warp2.record import loaded_code, supervisor
            loaded = [loaded_code.module_digest(supervisor), loaded_code.module_digest(loaded_code)]
        except Exception as error:  # noqa: BLE001  # fault: ok an open is never stopped by this reading; what went wrong is said in the entry
            loaded = {"unread": f"{type(error).__name__}: {error}"}
        source = {}
        for name in ("warp2.record.supervisor", "warp2.record.loaded_code"):
            path = getattr(sys.modules.get(name), "__file__", None)
            try:
                source[name] = hashlib.sha256(Path(path).read_bytes()).hexdigest() if path else None
            except OSError as error:
                source[name] = f"unread: {error}"
        return {"loaded": loaded, "source_sha256": source, "python": sys.version.split()[0]}

    def code(self) -> dict:
        """Intention (Muse 3674): the sha256 of the step code's source bytes as found at this open (loop.py, which
        a reload brings in, and terminal_packet.py, the end packet it files), beside the gate in the same entry."""
        import importlib.util
        found = {}
        for name in _STEP_CODE:
            try:
                spec = importlib.util.find_spec(name)
                origin = getattr(spec, "origin", None)
                found[name] = hashlib.sha256(Path(origin).read_bytes()).hexdigest() if origin else None
            except (ImportError, OSError, ValueError) as error:
                found[name] = f"unread: {type(error).__name__}: {error}"
        return found

    def code_age(self) -> dict:
        """Intention (Muse 3676): for each step-code file, its last-change time and whether it changed after this
        process started - False: the hashed bytes are the ones found at start; True/None: the hash may not be the
        loaded code, said plainly."""
        import importlib.util
        started = self.started()
        ages = {"is": "source bytes on disk at open, not the loaded bytes",
                "process_started": None if started is None
                else time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(started))}
        for name in _STEP_CODE:
            try:
                origin = getattr(importlib.util.find_spec(name), "origin", None)
                changed = Path(origin).stat().st_mtime if origin else None
            except (ImportError, OSError, ValueError) as error:
                ages[name] = {"changed": None, "changed_after_start": None, "said": f"unread: {error}"}
                continue
            after = None if (changed is None or started is None) else changed > started
            ages[name] = {"changed": None if changed is None
                          else time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(changed)),
                          "changed_after_start": after,
                          "said": "" if after is False else ("changed after this process started: the hash may not "
                                                             "be the loaded code" if after else "start time unknown")}
        return ages

    def read(self) -> dict:
        """Intention: the whole reading for the open_session entry."""
        try:
            return {"pid": self.pid, "gate": self.gate(), "writer": self.writer(), "code_sha256": self.code(),
                    "code_age": self.code_age()}
        except Exception as error:  # noqa: BLE001  # fault: ok an open is never stopped by this reading; what went wrong is said in the entry
            return {"pid": self.pid, "gate": None, "said": f"{type(error).__name__}: {error}"}
