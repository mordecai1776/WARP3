# WARP3/warp2/control/terminal_packet.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/control/terminal_packet.py
#  Used by   : warp2/work/loop.py (right after the do_work end record, in the runner: RunnerReport.file),
#              warp2/control/status.py (answer_status, in the watcher: WatcherCheck.file when the request
#              names a terminal packet).
#  Uses      : warp2/control/inside.py _process_memory (this process's private bytes); ctypes GetProcessTimes
#              on Windows for the runner's own start time; stdlib json, os, time, pathlib; warp2/record/swallowed.py.
#  Description:
#    When a do_work finishes, the runner files its own end packet at once, before any reload can take the
#    process: each on its own line in state/diagnostics/terminal_packets.jsonl - the pid, its start time,
#    the same-process census (taken, or not taken with the plain reason), and the exact sample pointers
#    (the end record's journal seq, and the last memory sample's file, line number and time). Every line
#    says it is the runner's own report. The file is flushed and synced to disk before the step goes on.
#    It puts no wait on a reload and holds no veto; a write that fails is filed as its own line if it can be.
#    It then asks the watcher (state/control/status.request) for an outside read of the same pid; the
#    watcher files that read beside it as a check - its own read time, the gap to the end shown as a gap,
#    or the miss filed as a miss. Neither line is ever filled from the other.
#    BUILD_LOG 2910 (Muse 3681/3683, Codex 902): from the FIRST packet on, a "coverage" line declares what the
#    packet can be counted against: the eligible rule by name (do_work ends in this process after its open),
#    the interval (from this process's open_session in the runner's own journal to this end), when the hook
#    was loaded in this process (loop.py's HOOK_LOADED_AT), the journal's own candidate count over that
#    interval (any outcome; exact seqs), the wider count of all this process's entries as context only, and
#    the packets, write failures and watcher seen/missed counts filed before it, each apart. When the open or
#    the load time cannot be shown, coverage is "unknown" and no rate is given.
#  Seen (2026-12-12): do_work 26317 ended at 19:53:49Z in process 21216; a requested reload sealed that
#    process at 26320 before any outside read, so its same-process census was lost for good.
#  User intention (Andrew, standing): measure, keep everything, say plainly what is known and what is not.
#    Codex 897 / Muse 3663 asked for the hook; Muse 3667: "File the runner itself first", the watcher read
#    "beside it as the check, not instead of it".
# ============================================================================
"""The runner's own end-of-work packet, and the watcher's outside check beside it."""
from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

RUNNER = "runner, its own report (not an outside read)"
WATCHER = "watcher, its own outside read of Windows' process table"


def packets_path(state) -> Path:
    """Intention: where the end packets are kept, one line per fact."""
    return Path(state) / "diagnostics" / "terminal_packets.jsonl"


def _append(state, rows: list) -> None:
    """Intention: append the lines and force them to disk before returning (raises if the disk refuses)."""
    path = packets_path(state)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as out:
        for row in rows:
            out.write(json.dumps(row) + "\n")
        out.flush()
        os.fsync(out.fileno())


def own_start() -> dict:
    """Intention: this process's start time (epoch seconds) read by the process itself, or None with why_not."""
    try:
        import ctypes
        from ctypes import wintypes
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.GetCurrentProcess.restype = wintypes.HANDLE
        times = [wintypes.FILETIME() for _ in range(4)]
        kernel32.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4
        kernel32.GetProcessTimes.restype = wintypes.BOOL
        if not kernel32.GetProcessTimes(kernel32.GetCurrentProcess(), *[ctypes.byref(t) for t in times]):
            return {"started": None, "why_not": f"GetProcessTimes failed ({ctypes.get_last_error()})"}
        ticks = (times[0].dwHighDateTime << 32) | times[0].dwLowDateTime
        return {"started": round(ticks / 1e7 - 11644473600, 3), "read_by": "GetProcessTimes"}
    except Exception as exc:
        return {"started": None, "why_not": f"not readable here: {type(exc).__name__}: {exc}"}


class SamplePointer:
    """Intention: the exact place of the newest memory sample - file, line number, and its own sample time."""

    def __init__(self, state) -> None:
        """Intention: the kept memory sample file (warp2/control/memory_samples.py)."""
        self.path = Path(state) / "diagnostics" / "memory_samples.jsonl"

    def read(self) -> dict:
        """Intention: {file, line, sampled} of the last sample; line None with why_not when there is none."""
        try:
            count, last = 0, b""
            with self.path.open("rb") as handle:
                for raw in handle:
                    if raw.strip():
                        count, last = count + 1, raw
        except OSError as exc:
            return {"file": str(self.path), "line": None, "why_not": f"{type(exc).__name__}"}
        if not count:
            return {"file": str(self.path), "line": None, "why_not": "no sample kept yet"}
        try:
            sampled = json.loads(last.decode("utf-8", errors="replace")).get("sampled")
        except (ValueError, AttributeError):  # fault: ok - an unreadable last sample has no time; filed as sampled None, the pointer still stands
            sampled = None
        return {"file": str(self.path), "line": count, "sampled": sampled}


ELIGIBLE = "do_work ends in this process after its open_session, any outcome"


def hook_loaded_at():
    """Intention: when loop.py, which holds the hook, was imported in THIS process (its HOOK_LOADED_AT), or None
    when the loaded loop.py does not carry it - then the coverage start cannot be shown."""
    at = getattr(sys.modules.get("warp2.work.loop"), "HOOK_LOADED_AT", None)
    return float(at) if isinstance(at, (int, float)) else None


class JournalTail:
    """Intention: this process's own journal entries since its open_session, read from the file's end back, so
    the count comes from the runner's journal and never from the packets."""

    def __init__(self, path, pid: int, cap_bytes: int = 256 << 20) -> None:
        """Intention: the run's journal file, this process's pid, and how far back it may read at most."""
        self.path = Path(path) if path else None
        self.pid = int(pid)
        self.cap = int(cap_bytes)

    def _is_open(self, row: dict) -> bool:
        """Intention: this process's own open_session (its pid is said in came_up_through, BUILD_LOG 2889)."""
        came = row.get("came_up_through") if isinstance(row.get("came_up_through"), dict) else {}
        return row.get("verb") == "open_session" and str(came.get("pid")) == str(self.pid)

    def read(self):
        """Intention: (the open row or None, this pid's rows after it, why_not). Reads a growing tail until the
        open is in it, the whole file is read, or the cap is reached."""
        if self.path is None:
            return None, [], "no journal was named"
        try:
            size = self.path.stat().st_size
            span = 1 << 20
            while True:
                span = min(span, size, self.cap)
                with self.path.open("rb") as handle:
                    handle.seek(size - span)
                    lines = handle.read(span).split(b"\n")
                if span < size:
                    lines = lines[1:]  # the first piece may be a part line
                found, after = self._scan(lines)
                if found is not None:
                    return found, after, ""
                if span >= size or span >= self.cap:
                    return None, after, (f"no open_session for pid {self.pid} in the last {span} bytes "
                                         f"of {self.path.name}")
                span *= 4
        except OSError as exc:
            return None, [], f"journal unread: {type(exc).__name__}: {exc}"

    def _scan(self, lines: list):
        """Intention: from the end back: this pid's rows until its open_session."""
        mark = f'"pid":{self.pid}'.encode()
        after = []
        for raw in reversed(lines):
            if mark not in raw.replace(b" ", b""):
                continue
            try:
                row = json.loads(raw.decode("utf-8", errors="replace"))
            except ValueError:  # fault: ok - a torn line is not an entry; it is neither counted nor the open
                continue
            if self._is_open(row):
                return row, list(reversed(after))
            stamp = row.get("stamp") if isinstance(row.get("stamp"), dict) else {}
            if str(stamp.get("pid")) == str(self.pid):
                after.append(row)
        return None, list(reversed(after))


def _epoch(ts):
    """Intention: an ISO time from the journal as epoch seconds, or None."""
    try:
        return datetime.fromisoformat(str(ts)).timestamp()
    except (TypeError, ValueError):  # fault: ok - an unreadable open time makes coverage "unknown", said in why_unknown
        return None


class Coverage:
    """Intention: the coverage line - interval, load time, journal candidates, and miss counts, each apart."""

    def __init__(self, state, journal, pid: int, loaded=None) -> None:
        """Intention: loaded is the hook's load-time reader (hook_loaded_at unless a test hands one)."""
        self.state = Path(state)
        self.tail = JournalTail(journal, pid)
        self.pid = int(pid)
        self.loaded = loaded or hook_loaded_at

    def _before(self, low, high, this_packet: str) -> dict:
        """Intention: what the packet file already holds for this pid in the interval, each count apart."""
        filed, failed, seen, missed = set(), 0, 0, 0
        try:
            text = packets_path(self.state).read_text(encoding="utf-8", errors="replace")
        except OSError:  # fault: ok - no packet file yet is none filed; an unread one shows every candidate as missing, never as covered
            text = ""
        for raw in text.splitlines():
            try:
                row = json.loads(raw)
            except ValueError:  # fault: ok - a torn packet line counts as nothing filed
                continue
            packet = str(row.get("packet") or "")
            if not packet.startswith(f"{self.pid}-") or packet == this_packet:
                continue
            try:
                seq = int(packet.split("-", 1)[1])
            except ValueError:  # fault: ok - a packet id with no seq cannot be placed in the interval
                continue
            if low is not None and not (low < seq <= high):
                continue
            if row.get("who") == RUNNER and row.get("line") == "pid":
                filed.add(seq)
            elif row.get("line") == "write_failed":
                failed += 1
            elif row.get("line") == "check":
                seen, missed = seen + bool(row.get("seen")), missed + (row.get("seen") is False)
        return {"filed": sorted(filed), "write_failed": failed, "watcher_seen": seen, "watcher_missed": missed}

    def line(self, end_seq, packet: str) -> dict:
        """Intention: the coverage line's body. Known only when the open and the hook's load time are both shown
        and the hook was in before the open; otherwise "unknown" with why, and no rate."""
        opened, rows, why = self.tail.read()
        loaded = self.loaded()
        open_seq = opened.get("seq") if opened else None
        open_at = _epoch(opened.get("ts")) if opened else None
        try:
            high = int(end_seq)
        except (TypeError, ValueError):  # fault: ok - an end with no seq files its interval's to_seq as None, in the open
            high = None
        inside = [r for r in rows if open_seq is None or high is None
                  or (isinstance(r.get("seq"), int) and open_seq < r["seq"] <= high)]
        candidates = [r["seq"] for r in inside if r.get("verb") == "do_work"]
        wider = [r for r in inside if r.get("verb") not in ("open_session", "seal_session")]
        if opened is None:
            known, why = False, why or "this process's open was not found"
        elif loaded is None:
            known, why = False, "the hook's load time is not shown (loop.py carries no HOOK_LOADED_AT)"
        elif open_at is None or loaded > open_at:
            known, why = False, "the hook was loaded after the open (or the open's time is unread)"
        else:
            known, why = True, ""
        before = self._before(open_seq, high if high is not None else open_seq, packet)
        missing = [s for s in candidates if s not in before["filed"] and s != high]
        out = {"eligible": ELIGIBLE, "journal": str(self.tail.path) if self.tail.path else None,
               "coverage": "known" if known else "unknown", "why_unknown": why,
               "open": {"seq": open_seq, "ts": opened.get("ts")} if opened else None,
               "hook_loaded_at": loaded, "interval": {"after_seq": open_seq, "to_seq": high},
               "journal_candidates": {"count": len(candidates), "seqs": candidates,
                                      "this_end_in_journal": high in candidates},
               "wider_context": {"count": len(wider), "is": "every entry of this process in the interval - "
                                 "context only, never the denominator"},
               "before_this": dict(before, filed=len(before["filed"]), filed_seqs=before["filed"]),
               "missing_packets": missing, "rate": None}
        if known and candidates:
            out["rate"] = {"packets": len(before["filed"]) + 1, "of": len(candidates),
                           "is": "packets filed (this one included) over journal candidates"}
        return out


class RunnerReport:
    """Intention: the runner files its own end packet at the end record, before anything can seal the process."""

    def __init__(self, state, clock=None, census=None, start=None, pid=None, journal=None, loaded=None) -> None:
        """Intention: census/start/pid are this process's own readers unless a test hands in stand-ins; journal is
        the run's own journal file (the coverage count's source), loaded the hook's load-time reader."""
        self.state = Path(state)
        self.clock = clock or (lambda: time.time())
        if census is None:
            from warp2.control.inside import _process_memory
            census = _process_memory
        self.census = census
        self.start = start or own_start
        self.pid = os.getpid() if pid is None else int(pid)
        self.journal = journal
        self.loaded = loaded

    def _census(self) -> dict:
        """Intention: the same-process memory census: taken with its numbers, or not taken with the plain reason."""
        try:
            said = self.census() or {}
        except Exception as exc:
            return {"census": "not taken", "why": f"{type(exc).__name__}: {exc}"}
        if said.get("private_mb") is None:
            return {"census": "not taken", "why": f"this platform gave no private bytes: {said}"}
        return {"census": "taken", **said}

    def rows(self, seq, verb: str, outcome: str) -> list:
        """Intention: the packet's lines - pid, start, census, sample pointers - each its own line, all labelled."""
        now = self.clock()
        packet = f"{self.pid}-{seq}"
        head = {"packet": packet, "who": RUNNER, "at": round(now, 3), "end_seq": seq, "verb": verb,
                "outcome": outcome}
        return [dict(head, line="pid", pid=self.pid),
                dict(head, line="started", **self.start()),
                dict(head, line="census", **self._census()),
                dict(head, line="samples", journal_seq=seq, memory_sample=SamplePointer(self.state).read()),
                dict(head, line="coverage", **self._coverage(seq, packet))]

    def _coverage(self, seq, packet: str) -> dict:
        """Intention: the coverage line's body; a failure to read it is filed as coverage unknown, never raised."""
        try:
            return Coverage(self.state, self.journal, self.pid, self.loaded).line(seq, packet)
        except Exception as exc:
            return {"eligible": ELIGIBLE, "coverage": "unknown", "why_unknown": f"{type(exc).__name__}: {exc}",
                    "rate": None}

    def file(self, seq, verb: str = "do_work", outcome: str = "") -> str:
        """Intention: write the packet (synced), then ask the watcher for its check. The packet id, or '' if the
        write failed - the failure is then filed as its own line when the disk takes one. Never raises."""
        packet = ""
        try:
            rows = self.rows(seq, verb, outcome)
            packet = rows[0]["packet"]
            _append(self.state, rows)
        except Exception as exc:
            try:
                _append(self.state, [{"packet": packet or f"{self.pid}-{seq}", "who": RUNNER, "line": "write_failed",
                                      "at": round(self.clock(), 3), "why": f"{type(exc).__name__}: {exc}"}])
            except Exception as again:
                from warp2.record.swallowed import noted
                noted("warp2/control/terminal_packet.py:RunnerReport.file", again)
            return ""
        self._ask_watcher(packet, rows[0]["at"])
        return packet

    def _ask_watcher(self, packet: str, at: float) -> None:
        """Intention: set off the watcher's outside read now (it looks every few seconds), keeping any other ask."""
        asked = self.state / "control" / "status.request"
        try:
            try:
                text = asked.read_text(encoding="utf-8", errors="replace")
                ask = json.loads(text) if text.strip() else {}
                ask = ask if isinstance(ask, dict) else {}
            except (OSError, ValueError):  # fault: ok - an unreadable earlier ask is replaced by this one; nothing else is lost but a plain status ask
                ask = {}
            ask["terminal"] = {"packet": packet, "pid": self.pid, "at": at}
            asked.parent.mkdir(parents=True, exist_ok=True)
            from warp2.util import atomic_write_bytes
            atomic_write_bytes(asked, json.dumps(ask).encode("utf-8"))
        except OSError as exc:
            from warp2.record.swallowed import noted
            noted("warp2/control/terminal_packet.py:RunnerReport._ask_watcher", exc)


class WatcherCheck:
    """Intention: the watcher's outside read of the packet's pid, filed beside the runner's lines, never in them."""

    def __init__(self, state, clock=None) -> None:
        """Intention: the state folder whose packet file it appends to; the clock is time.time unless a test hands one."""
        self.state = Path(state)
        self.clock = clock or (lambda: time.time())

    @staticmethod
    def asked(text: str):
        """Intention: the terminal ask in a status request ({packet, pid, at}), or None."""
        try:
            ask = json.loads(text) if text.strip() else {}
        except ValueError:  # fault: ok - a request that is not JSON is a plain status ask, not a terminal one
            return None
        want = ask.get("terminal") if isinstance(ask, dict) else None  # fault: ok - a non-dict request carries no terminal ask
        return want if isinstance(want, dict) and want.get("pid") else None

    def file(self, want: dict, found: dict) -> dict:
        """Intention: one 'check' line - seen with its own numbers and read time, or missed - and the gap shown."""
        now = self.clock()
        row = {"packet": want.get("packet"), "who": WATCHER, "line": "check", "pid": want.get("pid"),
               "read_at": round(now, 3)}
        at = want.get("at")
        row["gap_seconds"] = round(now - float(at), 3) if isinstance(at, (int, float)) else None
        seen = [p for p in found.get("python") or [] if str(p.get("pid")) == str(want.get("pid"))]
        if seen:
            p = seen[0]
            row.update(seen=True, started=p.get("started"), private_mb=p.get("private_mb"),
                       working_mb=p.get("working_mb"), status_when=found.get("when"))
        else:
            row.update(seen=False, missed="the pid was not in the watcher's process list at its read")
        try:
            _append(self.state, [row])
        except Exception as exc:
            from warp2.record.swallowed import noted
            noted("warp2/control/terminal_packet.py:WatcherCheck.file", exc)
        return row
