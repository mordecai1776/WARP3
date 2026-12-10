# WARP3/warp2/record/processes.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/processes.py
#  Used by   : warp2/record/stop.py (ALL_STOP terminates what is registered);
#              warp2/record/{resume,pathway}.py (whose intent is it, is it alive);
#              the launcher, which registers itself at boot.
#  Uses      : warp2/record/quiet.py (no console window, 2026-10-08),
#               warp2/record/{stop,locks}.py, warp2/util.py; stdlib os, signal,
#              subprocess, sys, time.
#  Description:
#    Exactly which processes belong to this system, verified by identity rather
#    than by name — so a halt kills what it owns and nothing else, and says
#    precisely why when it declines.
#  User intention (Andrew):
#    "Exact, registry-verified process ownership so a kill never relies on name
#    matching (STOP is precise)."
# ============================================================================
from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

from warp2.record.locks import Lock
from warp2.record.stop import runtime_dir
from warp2.settings import fraction
from warp2.util import atomic_write_bytes, now_iso
from warp2.record.quiet import quiet

# How long a process gets to close its own files after being asked to stop.
GRACE_SECONDS = fraction("WARP3_PROCESS_GRACE_SECONDS", 3.0, minimum=0.1)

WINDOWS = os.name == "nt"

RUNNING = "running"
GONE = "gone"
NOT_OURS = "not_ours"
STOPPED = "stopped"
REFUSED = "refused"
# Intention (2026-10-17): "THE MACHINE WOULD NOT SAY IN TIME" IS NOT "GONE".
# Under memory pressure the PowerShell that reads a start time can take longer
# than its timeout; that used to read as GONE, so the watcher saw no runner and
# force-restarted a live one (02:05 and 02:43 UTC, 2026-10-17, with a picture
# part in hand), and a child registering dropped the runner's row for good.
UNSURE = "unsure"


def register_path() -> Path:
    """Where the registry lives: with the volatile runtime state, never in the tree.

    Intention: a list of live process ids is the definition of volatile. In the
    synced tree it would arrive on another machine and describe processes that
    never existed there.
    """
    return runtime_dir() / "processes.json"


def identity(pid: int) -> dict | None:
    """Enough about a process to recognise it again — or nothing.

    Intention: A PID ALONE IS NOT AN IDENTITY. Process ids are reused, and a
    kill that matches on the number alone will one day stop something that has
    nothing to do with this system. The start time is what makes it exact:
    together, a pid and the moment it started name one process for good.

    Reads `/proc` where it exists and falls back to a platform command, because
    a registry that needs a package installed is a registry that is empty on
    the machine that needed it.
    """
    pid = int(pid)
    if pid <= 0:
        return None
    started = _started_at(pid)
    if started is None:
        return None
    return {"pid": pid, "started": started, "argv": _argv_of(pid)}


class Processes:
    """What this system is running, and the only things a halt may stop.

    Intention: WARP measured the failure this exists to prevent. On 2026-08-08 a
    run wedged for fifteen minutes, Andrew pressed ALL_STOP, and the report read
    "stale" for the very process that was stuck — which is either "it had
    already exited, nothing to do" or "it is alive and I did not recognise it",
    and those are opposite facts. **The report could not tell them apart.** A
    halt that will not act must say precisely why, or nobody can tell a clean
    stop from a failed one.
    """

    def __init__(self, path: Path | None = None) -> None:
        """Intention: use the given register file, or the default one."""
        self.path = Path(path) if path else register_path()

    # -- who is here ---------------------------------------------------------

    def register(self, role: str, pid: int | None = None) -> dict:
        """Say that this process belongs to the system, and what it is doing."""
        pid = int(pid or os.getpid())
        who = identity(pid)
        if who is None:
            return {"pid": pid, "role": str(role), "registered": False,
                    "why": "this machine would not say when that process started"}
        record = {**who, "role": str(role), "at": now_iso()}
        with Lock(self.path, forever=True):
            rows = self._read()
            states = self._states(rows)
            kept = [row for row, state in zip(rows, states)
                    if int(row.get("pid", -1)) != pid and state in (RUNNING, UNSURE)]
            kept.append(record)
            self._write(kept)
        return {**record, "registered": True}

    def unregister(self, pid: int | None = None) -> int:
        """Intention: take one process (this one by default) out of the register; returns how many rows went."""
        pid = int(pid or os.getpid())
        with Lock(self.path, forever=True):
            rows = self._read()
            kept = [row for row in rows if int(row.get("pid", -1)) != pid]
            self._write(kept)
        return len(rows) - len(kept)

    def snapshot(self) -> list:
        """Every registered process and whether it is still the one registered."""
        with Lock(self.path, forever=True):
            rows = self._read()
        return [{**row, "state": state} for row, state in zip(rows, self._states(rows))]

    def prune(self) -> int:
        """Forget records for processes that are gone. Never touch a live one."""
        with Lock(self.path, forever=True):
            rows = self._read()
            kept = [row for row, state in zip(rows, self._states(rows)) if state != GONE]
            self._write(kept)
        return len(rows) - len(kept)

    # -- stopping ------------------------------------------------------------

    def stop_all(self, keep: int | None = None) -> list:
        """Stop every process this system owns, and say what happened to each.

        Intention: FOUR ANSWERS, NEVER ONE WORD. Stopped, already gone, not ours
        any more (the pid was reused), or refused with the reason. WARP's report
        collapsed the middle two into "stale" and made the most important
        question of that fifteen minutes unanswerable.
        """
        keep = int(keep or os.getpid())
        said = []
        with Lock(self.path, forever=True):
            rows = self._read()
            still = []
            for row in rows:
                pid = int(row.get("pid", -1))
                role = str(row.get("role", ""))
                if pid == keep:
                    still.append(row)
                    said.append({"pid": pid, "role": role, "outcome": "kept",
                                 "why": "this is the process doing the stopping"})
                    continue
                state = self._state(row)
                if state == GONE:
                    said.append({"pid": pid, "role": role, "outcome": GONE,
                                 "why": "it had already exited"})
                    continue
                if state == NOT_OURS:
                    # THE DISTINCTION THAT WAS MISSING. The pid is alive but it
                    # started at a different moment, so it is a different
                    # process wearing a number this system used to hold.
                    said.append({"pid": pid, "role": role, "outcome": NOT_OURS,
                                 "why": "that pid belongs to something else now"})
                    continue
                said.append({"pid": pid, "role": role, **self._end(pid)})
            self._write(still)
        return said

    # Intention: ask, then insist, and take the whole group with it — the same
    # rule the supervised children follow, for the same reason: a stopped
    # wrapper that leaves its work running is a halt that did not happen.
    def _end(self, pid: int) -> dict:
        try:
            if WINDOWS:
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)],
                               capture_output=True, timeout=float(GRACE_SECONDS),
                               shell=False, **quiet())
            else:
                os.kill(pid, signal.SIGTERM)
        except (OSError, subprocess.SubprocessError) as exc:
            return {"outcome": REFUSED, "why": f"{type(exc).__name__}: {exc}"}
        ends = time.monotonic() + float(GRACE_SECONDS)
        while time.monotonic() < ends:
            if _started_at(pid) is None:
                return {"outcome": STOPPED, "why": "it stopped when asked"}
            time.sleep(0.05)
        if not WINDOWS:
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError as exc:
                return {"outcome": REFUSED, "why": f"{type(exc).__name__}: {exc}"}
        if _started_at(pid) is None:
            return {"outcome": STOPPED, "why": "it was insisted upon"}
        return {"outcome": REFUSED, "why": "it is still running after being killed"}

    # -- reading -------------------------------------------------------------

    # Intention: three states, and the difference between the last two is the
    # whole point of this file — plus a fourth, UNSURE, when the machine would
    # not answer in time, so a slow answer is never taken for an exit.
    def _state(self, row: dict) -> str:
        pid = int(row.get("pid", -1))
        if pid <= 0:
            return GONE
        started, sure = _started_or_unclear(pid)
        if started is None:
            return GONE if sure else UNSURE
        return RUNNING if started == row.get("started") else NOT_OURS

    def _states(self, rows: list) -> list:
        """The state of every row, asked of the machine ONCE.

        Intention (BUILD_LOG 939, measured 2026-10-29 21:32 UTC): `register` asked `_state` of every row, and on
        Windows each is its own PowerShell start (about a second each, ten at the most) — paid on EVERY child the
        warp starts (run_watched registers it), under the register's lock, so a model call stalled the runner 121 s
        and the web lane waited 600 s on a lane the runner held meanwhile. One PowerShell asks for every pid together
        (`_started_many`); where it cannot answer, every row is UNSURE, never GONE, as before.
        """
        pids = [int(row.get("pid", -1)) for row in rows]
        if not WINDOWS or not any(pid > 0 for pid in pids):
            return [self._state(row) for row in rows]
        started = _started_many([pid for pid in pids if pid > 0])
        out = []
        for row, pid in zip(rows, pids):
            if pid <= 0:
                out.append(GONE)
            elif started is None:
                out.append(UNSURE)
            elif started.get(pid) is None:
                out.append(GONE)
            else:
                out.append(RUNNING if started[pid] == row.get("started") else NOT_OURS)
        return out

    def _alive(self, row: dict) -> bool:
        """Intention: is this registered process still running."""
        return self._state(row) == RUNNING

    def _read(self) -> list:
        """Intention: the register's rows; a missing or broken file reads as empty."""
        try:
            written = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        rows = written.get("processes") if isinstance(written, dict) else written
        return [row for row in (rows or []) if isinstance(row, dict)]

    def _write(self, rows: list) -> None:
        """Intention: save the register's rows atomically, with the time they were written."""
        atomic_write_bytes(self.path, json.dumps(
            {"processes": rows, "at": now_iso()}, indent=1).encode("utf-8"))


# Intention: WHEN A PROCESS STARTED, without needing a package installed. On
# Linux it is field 22 of /proc/<pid>/stat in clock ticks since boot; on Windows
# `wmic`/`Get-Process` answer it. Returning None means "there is no such
# process", which is the answer the registry needs most often.
def _started_at(pid: int) -> str | None:
    """Intention: the start time, or None for "no such process" — and, for the
    callers that only need yes or no, None also when the machine would not say."""
    return _started_or_unclear(pid)[0]


# Intention (2026-10-17): the same question, with whether the answer is sure.
# (start, True) — it is running; (None, True) — it is gone; (None, False) —
# the machine did not answer in time or could not be asked, so nobody knows.
def _started_or_unclear(pid: int) -> tuple:
    proc = Path(f"/proc/{int(pid)}/stat")
    if proc.exists():
        try:
            fields = proc.read_text(encoding="utf-8", errors="replace")
            after = fields.rsplit(")", 1)[-1].split()
        except OSError:
            return None, True
        # A ZOMBIE IS NOT A RUNNING PROCESS. Its entry survives until its
        # parent reaps it, so a halt that reads the entry and finds it still
        # there reports "still running after being killed" about something it
        # killed perfectly well. FOUND BY THE FIRST STOP TEST, which called a
        # successful kill a refusal — and a halt that cries wolf is exactly the
        # thing this file exists to stop.
        if after and after[0] == "Z":
            return None, True
        return (str(after[19]) if len(after) > 19 else "0"), True
    if WINDOWS:
        try:
            done = _ask_windows_start(pid)
        except (OSError, subprocess.SubprocessError):
            return None, False
        answer = (done.stdout or "").strip()
        return (answer, True) if done.returncode == 0 and answer else (None, True)
    try:
        os.kill(int(pid), 0)
    except OSError:
        return None, True
    return "alive", True


def _started_many(pids: list) -> dict | None:
    """Intention (BUILD_LOG 939): the start ticks of many processes from ONE PowerShell — {pid: ticks or None (gone)};
    None for the whole when the machine did not answer in time or could not be asked (nobody knows)."""
    try:
        done = _ask_windows_starts(pids)
    except (OSError, subprocess.SubprocessError):
        return None
    if done.returncode != 0:
        return None
    out = {int(pid): None for pid in pids}
    for line in (done.stdout or "").splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[0].isdigit():
            out[int(parts[0])] = None if parts[1] == "-" else parts[1]
    return out


# Intention (BUILD_LOG 2851): exact 1600-year offset between Win32 FILETIME (1601-01-01) and .NET Ticks (0001-01-01).
_FILETIME_TO_DOTNET_TICKS = 504_911_232_000_000_000
_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000


_STILL_ACTIVE = 259


def _win32_start_ticks(pid: int) -> str | None:
    """Intention (BUILD_LOG 2851): read a running Windows process's local StartTime.Ticks directly via kernel32
    GetProcessTimes (~0.02 ms, zero subprocesses, zero .NET CLR page faults) instead of spawning powershell.exe.
    Returns None when the process does not exist, has already exited (exit code != STILL_ACTIVE), or cannot be
    queried; raises OSError if Win32 APIs are unavailable."""
    import ctypes
    from ctypes import wintypes

    kernel32 = getattr(ctypes, "windll", None)
    if kernel32 is None:
        raise OSError("Win32 kernel32 unavailable")
    k32 = kernel32.kernel32
    handle = k32.OpenProcess(_PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
    if not handle:
        return None
    try:
        exit_code = wintypes.DWORD()
        if not k32.GetExitCodeProcess(handle, ctypes.byref(exit_code)) or exit_code.value != _STILL_ACTIVE:
            return None
        creation, exit_t, kernel_t, user_t = (wintypes.FILETIME(), wintypes.FILETIME(),
                                              wintypes.FILETIME(), wintypes.FILETIME())
        if not k32.GetProcessTimes(handle, ctypes.byref(creation), ctypes.byref(exit_t),
                                   ctypes.byref(kernel_t), ctypes.byref(user_t)):
            return None
        local_ft = wintypes.FILETIME()
        if not k32.FileTimeToLocalFileTime(ctypes.byref(creation), ctypes.byref(local_ft)):
            return None
        ticks = ((int(local_ft.dwHighDateTime) << 32) | int(local_ft.dwLowDateTime)) + _FILETIME_TO_DOTNET_TICKS
        return str(ticks)
    finally:
        k32.CloseHandle(handle)


def _ask_windows_starts(pids: list):
    """Intention (BUILD_LOG 2851): query start ticks for all pids via direct Win32 GetProcessTimes (exact match to
    PowerShell StartTime.Ticks, ~20,000x faster, eliminating powershell.exe stalls in ui_stalls.jsonl); falls back
    to PowerShell only if Win32 ctypes is unavailable."""
    try:
        lines = []
        for pid in pids:
            ticks = _win32_start_ticks(int(pid))
            lines.append(f"{int(pid)} {ticks if ticks is not None else '-'}")
        return subprocess.CompletedProcess(args="kernel32", returncode=0, stdout="\n".join(lines), stderr="")
    except OSError:
        ids = ",".join(str(int(pid)) for pid in pids)
        script = (f"foreach ($i in @({ids})) {{ try {{ $p = Get-Process -Id $i -ErrorAction Stop; "
                  f"\"$i $($p.StartTime.Ticks)\" }} catch {{ \"$i -\" }} }}")
        return subprocess.run(["powershell", "-NoProfile", "-Command", script],
                              capture_output=True, text=True, timeout=10, shell=False, **quiet())


def _ask_windows_start(pid: int):
    """Intention (BUILD_LOG 2851): query one pid's start ticks via direct Win32 GetProcessTimes; PowerShell fallback."""
    try:
        ticks = _win32_start_ticks(int(pid))
        return subprocess.CompletedProcess(args="kernel32", returncode=0 if ticks is not None else 1,
                                           stdout=ticks or "", stderr="")
    except OSError:
        return subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             f"(Get-Process -Id {int(pid)} -ErrorAction Stop).StartTime.Ticks"],
            capture_output=True, text=True, timeout=10, shell=False, **quiet())


# Intention: what the process was told to do, for the report. Best effort — a
# registry that refuses to record a process because it could not read its
# command line is a registry that is empty exactly when it matters.
def _argv_of(pid: int) -> str:
    proc = Path(f"/proc/{int(pid)}/cmdline")
    try:
        if proc.exists():
            return " ".join(proc.read_bytes().decode("utf-8", "replace").split("\0"))[:200]
    except OSError:
        pass
    return " ".join(sys.argv)[:200] if int(pid) == os.getpid() else ""
