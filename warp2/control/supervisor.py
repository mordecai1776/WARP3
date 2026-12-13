# WARP3/warp2/control/supervisor.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/control/supervisor.py
#  Used by   : warp2/control/watcher.py (expected-runner liveness checks).
#  Uses      : warp2.util atomic writes; stdlib JSON, time, pathlib.
#  Description:
#    Restart an expected runner only after repeated independent observations.
#  User intention (Andrew, 2026-10-07): keep intended runs recoverable without
#    resurrecting work the user deliberately stopped.
#  2026-10-25 (BUILD_LOG 593): a start whose regression gate is still running
#    is waited for, not launched again. Seen: the gate took over 10 minutes,
#    the watcher gave up at 5 and started three more, each gate holding
#    ~3.6 GB, with no runner for half an hour.
#  2026-10-28 (BUILD_LOG 824): a gate hung past its patience is ended (whole
#    tree, by force) before the new start goes, so a hung gate no longer keeps
#    its memory beside the new start's.
#  2026-11-28 (BUILD_LOG 2346): the restart says how the runner ended - it
#    sealed its sitting (and why, e.g. "the source changed": a planned reload)
#    or it wrote no seal (ended mid-step). Seen: every "absent" restart since
#    11-23 followed a seal for a source change, and builders hunted them as
#    silent crashes because the record did not say so.
#  2026-11-30 (BUILD_LOG 2468): every look also asks both readers at once;
#    when both read nothing (runner {} and watcher None), the record says
#    "both_blind" and both_blind.jsonl keeps the spell - said only.
#  2026-12-04 (BUILD_LOG 2611): a step past its time is weighed by the work its
#    processes do (warp2/control/work_done.py): slow and working is said and
#    left; stuck is acted on - the runner is started again, once for that step.
#  2026-12-07 (BUILD_LOG 2781): a pass far past its own phase's usual length
#    is said as "pass_slow" (warp2/control/pass_clock.py) - said only.
#  2026-12-13 (BUILD_LOG 2920): each look at a webs step in flight is copied to
#    the webs' own side note (warp2/webs/setting_costs.py supervisor_saw), so a
#    cut turn keeps an outside lower bound after its write journal is rolled back.
# ============================================================================
"""Conservative runner supervision for the restart watcher."""
from __future__ import annotations

import json
import time
from pathlib import Path

from warp2.util import atomic_write_bytes

STALE_SECONDS = 120.0
MISSING_OBSERVATIONS = 3
MAX_BACKOFF = 900.0
BASE_BACKOFF = 30.0
ATTEMPT_WINDOW_SECONDS = 1800.0
MAX_ATTEMPTS = 3
STABLE_SECONDS = 300.0
# Intention: how long a start still in its regression gate is waited for
# before a new start is allowed (a gate normally takes 3-5 minutes; one hung
# past this is not trusted to finish).
GATE_PATIENCE_SECONDS = 1200.0


class RunnerSupervisor:
    """Restart an expected runner only after repeated independent observations."""

    def __init__(self, clock=time.time) -> None:
        """Intention: start with no misses, no retries and no history; the saved history is loaded on first use."""
        self.clock = clock
        self.missing = 0
        self.next_at = 0.0
        self.attempt_history: list[float] = []
        self.healthy_since: float | None = None
        self.gate_seen_since: float | None = None
        self.gates_ended: list = []
        self._loaded = False
        # Intention (BUILD_LOG 2468): its own alarm for both readers blind at once, which no stale check sees.
        from warp2.control.both_blind import BothBlind
        self.blind = BothBlind(clock)

    def _fresh(self, path: Path) -> bool:
        """Intention: is this beat file recent enough to count the runner as alive; a missing file is not fresh."""
        try:
            return self.clock() - path.stat().st_mtime <= STALE_SECONDS
        except OSError:
            return False

    def healthy(self, files, hands) -> bool:
        """Intention: the runner is healthy when one is registered and its beat is fresh."""
        runners = [row for row in hands.registered() if row.get("role") == "run"]
        return bool(runners) and self._fresh(files.runner_beat)

    def observe(self, files, hands) -> dict | None:
        """Return a governed restart request, or None while healthy/not expected."""
        self._load(files)
        if not files.expected.is_file() or files.stop_flag.is_file():
            self.missing = 0
            self.healthy_since = None
            # An intentionally idle run must replace any old restart report;
            # time spent stopped also cannot count as sustained runner health.
            self._record(files, "stopped" if files.stop_flag.is_file() else "not_expected")
            return None
        now = self.clock()
        runners = [row for row in hands.registered() if row.get("role") == "run"]
        if runners and self._fresh(files.runner_beat):
            self.missing = 0
            if self.healthy_since is None:
                self.healthy_since = now
            if now - self.healthy_since >= STABLE_SECONDS:
                self.attempt_history.clear()
                self.next_at = 0.0
            # Intention (BUILD_LOG 2611; Andrew 2026-12-04 00:25: "a system that allocate time and compute to task
            # and uses that to check weather it is not working properly"): A FRESH BEAT IS NOT A STEP THAT WORKS.
            # The step in flight is looked at each time - and one past its time is weighed by the processor time
            # its processes really use (warp2/control/work_done.py). Slow and working is said and left alone
            # (his rule of 2026-09-11: no step is ended for running long). Stuck - past its time and doing less
            # than any step that ever finished, look after look - is acted on: the runner is started again.
            self._look_at_the_step(files, runners, now)
            self._record(files, "healthy")
            return self._stuck_step(now)
        if runners:
            # A live runner with a stale beat may be doing long work or stuck.
            # Restarting it automatically could discard user work, so fail
            # closed and wait for its process to exit or its beat to recover.
            self.missing = 0
            self.healthy_since = None
            self._record(files, "stale_runner_alive")
            return None
        self.healthy_since = None
        self.attempt_history = [at for at in self.attempt_history
                                if 0.0 <= now - at < ATTEMPT_WINDOW_SECONDS]
        self.missing += 1
        self._record(files, "missing")
        if self.missing < MISSING_OBSERVATIONS:
            return None
        if len(self.attempt_history) >= MAX_ATTEMPTS:
            self._record(files, "circuit_open")
            return None
        if now < self.next_at:
            self._record(files, "backoff")
            return None
        if self._waiting_on_gate(hands, now):
            self.missing = 0
            self._record(files, "starting")
            return None
        self.missing = 0
        self.attempt_history.append(now)
        attempt = len(self.attempt_history)
        self.next_at = now + min(BASE_BACKOFF * (2 ** (attempt - 1)), MAX_BACKOFF)
        self._record(files, "restarting")
        why = "supervisor: expected runner process is absent"
        # Intention (BUILD_LOG 2346): how the runner ended rides on the why, so a reload is not read as a crash
        ended = HowItEnded.said(getattr(files, "state", None))
        return {"why": f"{why}; {ended}" if ended else why, "automatic": True, "who": "supervisor"}

    def _look_at_the_step(self, files, runners: list, now: float) -> None:
        """Intention: the step in flight and how much it is working, kept for this look's record and verdict. A
        reading that fails is no reading - the supervisor's own watch must never be what stops it."""
        self._step, self._work = {}, {}
        try:
            from warp2.control.overdue import step_in_flight
            from warp2.control.work_done import StepWork
            if getattr(self, "work", None) is None:
                self.work = StepWork(files.dir, MISSING_OBSERVATIONS)
            self._step = step_in_flight(files.state)
            self._work = self.work.look(self._step, [row["pid"] for row in runners], now)
        except Exception:  # noqa: BLE001 - fault: ok no reading is no verdict; the beat still decides health
            pass
        try:
            # Intention (Muse 3721, BUILD_LOG 2920): the outside bound for a webs turn, in its own note.
            if (self._step or {}).get("verb") == "assemble_webs":
                from warp2.webs.setting_costs import supervisor_saw
                supervisor_saw(files.state, self._step, now)
        except Exception:  # noqa: BLE001 - fault: ok a side note that fails is no bound; the watch goes on
            pass

    def _stuck_step(self, now: float) -> dict | None:
        """Intention: a restart asked for when the step in flight is STUCK - once for that step, and inside the
        same count of attempts every automatic restart is held to. Anything else asks for nothing."""
        from warp2.control.work_done import STUCK
        work, step = getattr(self, "_work", None) or {}, getattr(self, "_step", None) or {}
        if work.get("verdict") != STUCK:
            return None
        key = (step.get("verb"), step.get("since"))
        if getattr(self, "_acted_on", None) == key or len(self.attempt_history) >= MAX_ATTEMPTS:
            return None
        self._acted_on = key
        self.attempt_history.append(now)
        return {"why": f"supervisor: {step.get('verb')} has run {step.get('running_seconds')} s against a usual "
                       f"{step.get('usual_seconds')} s and is {work.get('why')} "
                       f"(share of a processor {work.get('share_of_a_processor')}, least a whole step ever used "
                       f"{work.get('least_a_whole_step_ever_used')})",
                "automatic": True, "who": "supervisor"}

    def _waiting_on_gate(self, hands, now: float) -> bool:
        """Intention: a start still in its regression gate is waited for, up to
        GATE_PATIENCE_SECONDS from when it was first seen; past that, or with no
        gate running, a new start may go ahead. Asked only when a restart is
        about to be made, because looking at the process list is slow."""
        look = getattr(hands, "starting", None)
        gates = look() if callable(look) else []
        if not gates:
            self.gate_seen_since = None
            return False
        if self.gate_seen_since is None:
            self.gate_seen_since = now
        if now - self.gate_seen_since < GATE_PATIENCE_SECONDS:
            return True
        self.gates_ended = HungGate.end(hands, gates)
        self.gate_seen_since = None
        return False

    def _load(self, files) -> None:
        """Intention: read the saved retry history once, keeping only attempts inside the window, so a restart of
        the watcher does not forget how often it already tried. A bad file starts clean."""
        if self._loaded:
            return
        self._loaded = True
        try:
            prior = json.loads(files.supervision.read_text(encoding="utf-8"))
            now = self.clock()
            history = prior.get("attempt_history", [])
            self.attempt_history = [float(at) for at in history
                                    if 0.0 <= now - float(at) < ATTEMPT_WINDOW_SECONDS]
            self.next_at = max(0.0, float(prior.get("next_retry", 0.0)))
            since = prior.get("healthy_since")
            self.healthy_since = float(since) if since is not None else None
        except (OSError, ValueError, TypeError, json.JSONDecodeError):
            self.attempt_history = []
            self.next_at = 0.0
            self.healthy_since = None

    def _record(self, files, state: str) -> None:
        """Intention: write the supervisor's state and retry history to supervision.json, so it survives a restart
        and a person can see it."""
        row = {"state": state, "when": self.clock(), "missing_observations": self.missing,
               "attempts": len(self.attempt_history), "attempt_history": self.attempt_history,
               "healthy_since": self.healthy_since, "next_retry": self.next_at}
        if self.gates_ended:
            row["gates_ended"] = self.gates_ended
        try:
            # Intention (BUILD_LOG 2468): said in every state - a blind spell is not "healthy" or "missing".
            spell = self.blind.look(files.state)
            if spell:
                row["both_blind"] = spell
        except Exception:  # noqa: BLE001 — the alarm must never stop the supervisor's own record
            pass
        if state == "healthy":
            # Intention (2026-10-31, Remy for Andrew): a fresh beat is not a step that is moving; a step far past
            # its own usual time is said here too.
            # (BUILD_LOG 2611) and what its work says of it: "as usual", "slow" (past its time, working) or
            # "stuck" (past its time, doing less than any step that ever finished) - so "healthy" alone is never
            # the whole of what is said about a runner whose step is past its time.
            step, work = getattr(self, "_step", None) or {}, getattr(self, "_work", None) or {}
            if step.get("overdue"):
                row["step_overdue"] = step
            if work:
                row["step_work"] = work
            row["working"] = work.get("verdict") or "as usual"
            # Intention (BUILD_LOG 2781): a pass far past its own phase's usual length is said too - a step clock
            # could not see the 12.7-hour pass of 2026-12-07 (warp2/control/pass_clock.py). Said only.
            try:
                from warp2.control.pass_clock import pass_in_flight
                passing = pass_in_flight(files.state)
                if passing.get("slow"):
                    row["pass_slow"] = passing
            except Exception:  # noqa: BLE001 - fault: ok no reading is no verdict; the record is still written
                pass
        atomic_write_bytes(files.supervision, json.dumps(row, indent=1).encode("utf-8"))


class HowItEnded:
    """Reads the runner's last journal line to say how its run ended.

    Intention (BUILD_LOG 2346): a runner that sealed its sitting ended on purpose (the seal says why: "the source
    changed" is the planned reload); one whose last line is a step ended mid-step. Said only - it changes nothing.
    """

    TAIL_BYTES = 262144

    @classmethod
    def last(cls, state) -> dict:
        """Intention: the journal's last whole entry, read from its tail only (the journal is large); {} if none."""
        try:
            path = Path(state) / "journals" / "continuous.jsonl"
            with open(path, "rb") as handle:
                handle.seek(0, 2)
                size = handle.tell()
                handle.seek(max(0, size - cls.TAIL_BYTES))
                lines = handle.read().splitlines()
        except (OSError, TypeError):  # fault: ok - an unreadable journal must never hold a restart back; the why stays plain
            return {}
        for line in reversed(lines):
            try:
                row = json.loads(line.decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                continue
            if isinstance(row, dict):
                return row
        return {}

    @classmethod
    def said(cls, state) -> str:
        """Intention: one plain line - sealed at <time> because <why>, or no seal after <last step> - or ""."""
        if state is None:
            return ""
        row = cls.last(state)
        if not row:
            return ""
        when = row.get("ts") or "an unknown time"
        if row.get("verb") == "seal_session":
            because = row.get("ended_because") or "no reason given"
            return f"it sealed its sitting at {when} because {because}"
        return f"it wrote no seal; its last line was {row.get('verb') or 'unknown'} at {when}"


class HungGate:
    """Ends regression gates that hung past their patience.

    Intention (BUILD_LOG 824; open item "the watcher ends a start-up test run
    that has hung past its patience"): before, past the patience a new start
    was let go while the hung gate kept running beside it (~3.6 GB each).
    """

    @staticmethod
    def end(hands, pids) -> list:
        """Intention: each gate pid ended with its children, by force; what was asked and what Windows said."""
        stop = getattr(hands, "end", None)
        if not callable(stop):
            return []
        ended = []
        for pid in pids:
            try:
                said = stop(int(pid), True, True)
            except Exception as exc:  # one gate that will not end must not stop the restart
                said = f"{type(exc).__name__}: {exc}"
            ended.append({"pid": int(pid), "said": str(said)[:200]})
        return ended
