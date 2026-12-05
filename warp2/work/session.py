# WARP3/warp2/work/session.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/session.py
#  Used by   : warp2/run.py, which opens one around every run; the loop, which
#              runs inside it.
#  Uses      : warp2/record/{pathway,processes}.py, warp2/work/loop.py,
#              warp2/work/host_at_end.py (the host at an OSError ending),
#              warp2/work/came_up_through.py (the runner and gate, at open).
#  Description:
#    The boundary of one sitting: health, then the work, then a seal — one
#    entry saying what the whole of it did, written as the last link in the
#    chain.
#  User intention (Andrew):
#    The hand: open → health → act → close → seal. A run with no boundary has
#    nothing that can be sealed, and a record with no seal cannot say where one
#    sitting ended and the next began.
# ============================================================================
from __future__ import annotations

import re
import time
from pathlib import Path

from warp2.record.processes import Processes
from warp2.settings import fraction
from warp2.util import now_iso
from warp2.work import sources

OPENED = "opened"
SEALED = "sealed"

# What ending a sitting is worth as a reason. One emission's worth: the tidying
# and nothing that would want to follow it.
SEAL_ENERGY = fraction("WARP3_SEAL_ENERGY", 0.5, minimum=0.001)


class Session:
    """One sitting, with a beginning, an end, and a summary of the whole.

    Intention: WARP recorded 257 opens and 125 seals — **half its sittings had
    no end.** An unsealed session is not a small untidiness: it is a run whose
    boundary nobody can find, so "what did that afternoon do" has no answer,
    and every recovery has to guess where to start reading. Here the seal is
    written in a `finally`, so a session that crashes still has an end.
    """

    def __init__(self, machine, role: str = "run", note: str = "") -> None:
        """Intention: hold the machine, role and note of this sitting, and the fields filled when it
        opens and seals.
        """
        self.machine = machine
        self.role = str(role)
        self.note = str(note)
        self.processes = Processes()
        self.opened_at = ""
        self.started = 0.0
        self.report: dict = {}
        # Intention: WHAT ENDED IT, SAID BY THE THING THAT KNOWS. The seal
        # cannot see why the work stopped — only whether an exception came past
        # it — so a run that halted on ALL_STOP after zero passes sealed as
        # "the work finished". That is the audit's second rule failing in the
        # cheapest possible place: a sitting that did nothing reading as a
        # sitting that was done. The runner states it here before it leaves.
        self.ended_because = ""

    def __enter__(self) -> "Session":
        """Intention: open the session when a with-block starts."""
        self.open()
        return self

    def because(self, reason: str) -> str:
        """State why this sitting is ending, before it ends.

        Intention: an exception still wins — a crash is a truer account of an
        ending than any reason set before it happened.
        """
        self.ended_because = str(reason or "")
        return self.ended_because

    def __exit__(self, kind, value, traceback) -> bool:
        """Intention: always seal the session when the with-block ends, with the error or the stated reason."""
        # Intention: THE SEAL IS IN A FINALLY, AND THE REASON IS WARP'S NUMBERS.
        # A session that ends by crashing is exactly the one whose boundary
        # somebody will need most, and it is the one an ordinary close would
        # never write.
        # Intention (BUILD_LOG 2174; Codex-554 via Muse-2156): a sitting that ends on an operating system error
        # keeps what the host looked like at that moment (warp2/work/host_at_end.py) in its seal.
        # Intention (BUILD_LOG 2175; Codex-555 via Muse-2158): the reading says its lag from this moment.
        import time
        ending_at = time.time()
        from warp2.work.host_at_end import HostAtEnd
        host = HostAtEnd().read(ending_at) if HostAtEnd.wanted(kind) else None
        self.seal(why=f"{kind.__name__}: {value}" if kind else self.ended_because, host=host)
        return False

    # -- the beginning -------------------------------------------------------

    def open(self) -> dict:
        """Say the sitting has begun, after saying whether it is fit to.

        Intention: health is the FIRST work of any session, so nothing is
        touched before the state of the thing touching it is known and written
        down. It is never a single pass or fail — a set of checks and a score,
        so a session can adapt to how healthy the system is rather than only
        refusing to start.
        """
        self.opened_at = now_iso()
        self.started = time.monotonic()
        state = self.health()
        self.processes.register(self.role)
        self.report = {"role": self.role, "opened": self.opened_at, "health": state}
        # THE REGISTRY, WRITTEN DOWN AT OPEN. Andrew, 2026-08-08: "add the
        # dump." Three live WARP runs fired exactly seven actions every round
        # while the eighth and ninth never appeared — no refusal, no halt, no
        # exception. So a session records what it registered, and the next run
        # answers it instead of another round of inference.
        wired = self.machine.cascade.registered()
        self.report["wired"] = wired
        # Intention (Codex 790 via Muse 3125): the open names its runner (pid) and the start-up gate
        # it came up through, so the restart that launched it and the sitting it cut are tied to it.
        from warp2.work.came_up_through import CameUpThrough
        came = CameUpThrough(self.machine.state).read() if hasattr(self.machine, "state") else {}
        self.report["came_up_through"] = came
        self.machine.pathway.journal.append({
            "verb": "open_session", "outcome": OPENED, "role": self.role,
            "health": state, "wired": wired, "note": self.note, "came_up_through": came,
        })
        return self.report

    def health(self) -> dict:
        """Graded signals, never a single pass or fail.

        Intention: a session that refuses to start on one bad signal is a
        session that cannot repair the thing that made the signal bad. The
        score says how much to trust what follows; the checks say which part
        is wrong.
        """
        # Intention: THE TAIL, NOT THE WHOLE LANE, AND IT SAYS SO. This is the
        # exact surface WARP faked — its console and cockpit displayed a
        # hard-coded `{"ok": True}` for the tamper-evident record because
        # rescanning every file on a refresh was too slow. An honest partial
        # answer is the thing that was missing, not a faster whole one.
        checks = {}
        for lane, journal in (("actions", self.machine.pathway.journal),
                              ("receipts", self.machine.pathway.receipts.journal)):
            checks[f"record_{lane}"] = bool(journal.verify_tail()["ok"])
        # Intention: a live boundary checks the same recent tail as the action
        # and receipt journals. A whole-store scan can walk millions of facts
        # twice per sitting and leave the runner appearing idle for minutes;
        # full-chain verification remains available to the doctor.
        store_tail = self.machine.store.verify_tail()
        checks["store"] = bool(store_tail.get("ok", True))
        checks["not_stopped"] = not self.machine.pathway.stop.raised()
        checks["nothing_half_done"] = not (
            sources.unconfirmed_effects(self.machine.pathway.receipts)
            or self.machine.writes.unfinished())
        checks["nothing_held"] = not self.machine.questions.open_questions()
        score = round(sum(1 for held in checks.values() if held) / len(checks), 3)
        return {"checks": checks, "store_scope": store_tail.get("scope", "tail"), "score": score,
                "unwell": sorted(name for name, held in checks.items() if not held)}

    # -- the end -------------------------------------------------------------

    def seal(self, why: str = "", host: dict | None = None) -> dict:
        """Write what the whole sitting did, as the last link in the chain.

        Intention: a hand closes by writing what it did. The seal is what makes
        one sitting findable in a lane that holds a thousand of them, and its
        digest is the thing a later run compares against to know it is reading
        the same history.
        """
        if not self.opened_at or self.report.get("sealed"):
            return self.report
        ledger = self.machine.queue.ledger()
        summary = {
            "role": self.role,
            "opened": self.opened_at,
            "closed": now_iso(),
            "seconds": round(time.monotonic() - self.started, 3),
            "passes": getattr(self.machine, "passes_taken", 0),
            "done": ledger.get("done", 0),
            "open": ledger.get("open", 0),
            "sunk": ledger.get("sunk", 0),
            "actions": len(self.machine.pathway.entries()),
            "health_at_open": self.report.get("health", {}).get("score"),
            "health_at_close": self.health()["score"],
            # Intention: "the work finished" is a CLAIM, and it is only made
            # when nobody said otherwise AND something actually ran. A sitting
            # of zero passes finished nothing, whatever ended it.
            "ended_because": why or ("the work finished"
                                     if getattr(self.machine, "passes_taken", 0)
                                     else "nothing ran"),
            "note": self.note,
        }
        # Intention (BUILD_LOG 2174): the host reading, only when the sitting ended on an OSError.
        if host is not None:
            summary["host_at_end"] = host
        entry = self.machine.pathway.journal.append({
            "verb": "seal_session", "outcome": SEALED, **summary})
        # Intention: THE TIDYING IS HUNG ON THE SEAL, not called by it. Locks
        # nothing holds and records for processes that are gone are things that
        # follow the end of a sitting; what follows an event is declared on the
        # event, and the seal is a real reason so it brings its own energy.
        sealing = self.machine.cascade.emit("on_seal", energy=SEAL_ENERGY)
        tidied = {"fired": list(sealing.fired), "failed": list(sealing.failed)}
        # Intention: A SEAL CLOSES NOTHING. This used to call `machine.close()`
        # and take the store and the activity view down with the sitting, so a
        # machine could host exactly one session ever — the second one failed
        # inside its own health check. Measured 2026-09-10 by two tests that
        # open three sittings on one machine. What a sitting actually lets go
        # of is its process registration, above, and the sweep hung on
        # `on_seal`. The machine is closed by whoever built it.
        self.processes.unregister()
        self.report = {**self.report, "sealed": entry.get("hash", ""),
                       "summary": summary, "tidied": tidied}
        return self.report


# Intention: reading the sittings back out — ACROSS RUNS, not only this one.
# The action lane is per run, so a command that reads its own lane sees an
# empty one and reports that nothing has ever happened. Found by running the
# doctor straight after a run and being told the record held zero entries while
# the run's own seal sat in the file next to it. Every lane in the folder is
# read, and only the seals are taken.
#
# Intention: AND THE SITTINGS THAT NEVER GOT TO SEAL. A sitting stopped from
# outside (a restart that had to force the runner, a crash, a power cut) writes
# no seal, so it vanished from this list — on 2026-10-24 the sitting of runner
# 24192, cut at 22:54 UTC with child 10244 at 14.9 GB, was simply not there,
# and the one before it looked like the last thing that happened. Such a
# sitting is now listed with its own end kind, FORCED_STOP, closed at the last
# entry it wrote. It is only said when a LATER sitting opened in the same lane,
# because that is the proof the first one is over; an open sitting at the end
# of a lane may still be running and is left out.
FORCED_STOP = ("forced stop: never sealed — stopped from outside; "
               "the next sitting opened over it")
# Intention: the entry's time, read without parsing the whole line; spaces
# after the colon are allowed, since not every writer writes compact JSON.
_TS = re.compile(r'"ts":\s*"([^"]+)"')
# Intention: the runner's pid from an entry's stamp; open_session carries no
# stamp, so a cut sitting's runner is read from the first work entry it wrote.
_PID = re.compile(r'"stamp":\s*\{[^}]*?"pid":\s*(\d+)')
_SITTING_KEYS = ("role", "opened", "closed", "seconds", "passes", "done", "open",
                 "sunk", "actions", "ended_because", "health_at_open",
                 "health_at_close")


def _seconds_between(first: str, last: str) -> float:
    """Intention: how long a cut sitting ran, from its open to its last entry;
    0.0 when either stamp cannot be read, so a display never breaks on it."""
    from datetime import datetime
    try:
        return round((datetime.fromisoformat(str(last))
                      - datetime.fromisoformat(str(first))).total_seconds(), 3)
    except (TypeError, ValueError):
        return 0.0


# Intention: WHY A SITTING WAS CUT, ONLY AS FAR AS THE RECORD SAYS. One end kind
# (FORCED_STOP) keeps a cut sitting from ever reading as finished; under it a
# cause says what kind of stop it was, because the follow-up differs — a
# restart was ordered and has a reason in the restart log; a crash or a power
# cut was ordered by nobody and leaves unknown state. The cause is
# "restart-forced" only when a restart in state/control/restart.log.jsonl
# stopped that very runner (its pid) between the sitting's last entry and the
# next sitting's open; otherwise it is "unknown". A cause is never guessed to
# fill the field: an unknown cause is a true record, a guessed one is false.
# (Muse 534, 2026-10-24; read-side, so every listed forced stop gets it.)
RESTART_FORCED = "restart-forced"
UNKNOWN_CAUSE = "unknown"
# Intention: slack around the window, in seconds — a restart's "when" is
# written as it finishes, a little after the runner it stopped went quiet.
_CAUSE_SLACK = 900.0


def _epoch(stamp: str) -> float | None:
    """Intention: a journal stamp (ISO, with zone) as seconds; None when it
    cannot be read, so an odd stamp leaves the cause unknown, not wrong."""
    from datetime import datetime
    try:
        return datetime.fromisoformat(str(stamp)).timestamp()
    except (TypeError, ValueError):
        return None


class _StopCauses:
    """Intention: the restart log, read once, as (when, stopped pids, why)
    rows, so a cut sitting can be matched to the restart that cut it."""

    def __init__(self, rows: list) -> None:
        """Intention: the lane rows this reader reads."""
        self.rows = rows

    @classmethod
    def read(cls, path: Path) -> "_StopCauses":
        """Intention: every restart that stopped a runner; a missing or broken
        log gives no rows, and every cut sitting then reads "unknown"."""
        import json
        rows = []
        try:
            lines = Path(path).read_text(encoding="utf-8").splitlines()
        except OSError:
            return cls(rows)
        for line in lines:
            try:
                entry = json.loads(line)
                # The watcher writes "when" in the host's local time.
                when = time.mktime(time.strptime(entry["when"], "%Y-%m-%d %H:%M:%S"))
            except (ValueError, KeyError, TypeError, OverflowError):
                continue
            stopped = set()
            for step in entry.get("steps") or ():
                if isinstance(step, dict) and step.get("step") == "runner_stopped":
                    stopped.update(step.get("pids") or ())
            if stopped:
                rows.append((when, stopped, str(entry.get("why") or "")))
        return cls(rows)

    def cause(self, pid, last_ts: str, next_opened: str) -> tuple:
        """Intention: (cause, the restart's own reason) for one cut sitting —
        a restart that stopped this pid inside the window, or unknown."""
        start, end = _epoch(last_ts), _epoch(next_opened)
        if pid is None or start is None:
            return UNKNOWN_CAUSE, ""
        end = end if end is not None else start
        for when, stopped, why in self.rows:
            if pid in stopped and start - _CAUSE_SLACK <= when <= end + _CAUSE_SLACK:
                return RESTART_FORCED, why
        return UNKNOWN_CAUSE, ""


class _LaneReader:
    """Intention: one lane read once, line by line, into its sittings — the
    sealed ones as their seals say, the cut ones as FORCED_STOP rows."""

    def __init__(self, causes: "_StopCauses | None" = None) -> None:
        """Intention: the stop causes seen so far, or none yet."""
        self.found: list = []
        self.pending = None          # the open_session not yet sealed
        self.last_ts = ""            # the last work entry of that sitting
        self.actions = 0
        self.pid = None              # that sitting's runner, from its stamps
        self.causes = causes or _StopCauses([])

    def take(self, line: str) -> None:
        """Intention: only the open and seal lines are parsed whole; any other
        line just moves the cut sitting's last-seen time and action count."""
        import json
        if '"open_session"' in line or '"seal_session"' in line:
            try:
                entry = json.loads(line)
            except ValueError:
                return
            verb = entry.get("verb")
            if verb == "seal_session":
                self.found.append({key: entry.get(key) for key in _SITTING_KEYS})
                self.pending = None
                return
            if verb == "open_session":
                self._cut_pending(str(entry.get("ts") or ""))
                self.pending = entry
                self.last_ts, self.actions = str(entry.get("ts") or ""), 0
                self.pid = None
                return
        if self.pending is None or '"unconfirmed_from_earlier_run"' in line:
            return
        stamp = _TS.search(line)
        if stamp:
            self.last_ts = stamp.group(1)
        if self.pid is None:
            runner = _PID.search(line)
            self.pid = int(runner.group(1)) if runner else None
        self.actions += 1

    def _cut_pending(self, next_opened: str = "") -> None:
        """Intention: a sitting another sitting opened over is over; file it
        with its own end kind rather than leave it out or call it finished,
        and with the cause the restart log can prove — or "unknown"."""
        if self.pending is None:
            return
        opened = str(self.pending.get("ts") or "")
        health = self.pending.get("health")
        cause, why = self.causes.cause(self.pid, self.last_ts or opened, next_opened)
        self.found.append({
            "role": self.pending.get("role"), "opened": opened,
            "closed": self.last_ts or opened,
            "seconds": _seconds_between(opened, self.last_ts or opened),
            "passes": None, "done": None, "open": None, "sunk": None,
            "actions": self.actions, "ended_because": FORCED_STOP,
            "health_at_open": health.get("score") if isinstance(health, dict) else None,
            "health_at_close": None, "stop_cause": cause, "stop_why": why})
        self.pending = None


def sittings(pathway, limit: int = 20) -> list:
    """Intention: every sitting in every lane of the folder, oldest first —
    sealed ones and forced-stopped ones — the newest `limit` of them."""
    home = Path(pathway.journal.path).parent
    causes = _StopCauses.read(home.parent / "control" / "restart.log.jsonl")
    found = []
    for lane in sorted(home.glob("*.jsonl")):
        reader = _LaneReader(causes)
        try:
            with open(lane, "r", encoding="utf-8") as handle:
                for line in handle:
                    reader.take(line)
        except OSError:
            continue
        found.extend(reader.found)
    found.sort(key=lambda row: str(row.get("opened") or ""))
    return found[-limit:]
