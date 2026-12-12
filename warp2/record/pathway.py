# WARP3/warp2/record/pathway.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/pathway.py
#  Used by   : everything in WARP3 that does anything. There is no other way in.
#  Uses      : warp2/record/stop.py, warp2/record/deadline.py,
#              warp2/record/supervisor.py, warp2/record/journal.py,
#              warp2/record/evidence.py, warp2/record/receipts.py,
#              warp2/record/resume.py, warp2/record/stamp.py,
#              warp2/record/processes.py (is an intent's writer still running),
#              warp2/record/doing_now.py (the lane's 'now' file - the step it is in, 2026-11-21).
#              Each entry carries "stepped_past" when the body stepped past
#              errors (warp2/record/swallowed.py, 2026-10-17).
#              An isolated entry carries "child_pid" (2026-10-22).
#              Setup before the body ("setup") is counted in "seconds" (BUILD_LOG 2824).
#  Description:
#    The one guarded pathway. Every action goes: STOP check -> guard -> already
#    done? -> supervised body with a deadline -> recorded, whatever happened.
#    It assembles the lanes once and owns the order they are written in.
#  User intention (Andrew):
#    "All of it through automated actions we can build in" — one pathway, so
#    that health, score, record and kill are guarantees rather than things a
#    caller remembered. Andrew 2026-08-27: the body may run in a supervised
#    child, but nothing runs outside this door.
#    Every outcome is recorded, including the ones where nothing ran. WARP had
#    mechanisms that reported success while calling nothing and actions that had
#    been dead for a week; both are invisible unless refusals and halts are
#    written down as loudly as successes.
# ============================================================================
from __future__ import annotations

from pathlib import Path

import time

from warp2.record.deadline import Deadlines
from warp2.record.doing_now import DoingNow
from warp2.record.evidence import Evidence
from warp2.record.journal import Journal
from warp2.record.receipts import Receipts
from warp2.record.resume import Resume
from warp2.record.stamp import Stamps
from warp2.record.stop import Stop
from warp2.record.supervisor import Supervisor
from warp2.util import ensure_dir


class Refusal(RuntimeError):
    """A guard said no. Carried as an outcome, never as a crash.

    Intention: a refusal is a result — it is evidence about what the system will
    not do, and WARP's most useful hour was eight refusals in a row. It is
    recorded exactly like a success.
    """



# Intention: AN INTENT WHOSE PROCESS IS STILL RUNNING IS NOT ABANDONED. Every
# process that opens a pathway reports what was left unconfirmed, and it used
# to end ALL of it — so the cockpit, opening its own pathway ten seconds after
# the loop began training, marked the loop's live training step "abandoned"
# while it ran (seen 2026-09-18, 21:52). An intent now says who wrote it
# (warp2/record/resume.py `this_process`), and one whose writer is still the
# same live process is left alone. Intents from before this have no writer
# and are ended as before.
def _still_running(intent: dict, seen: dict) -> bool:
    """Intention: `seen` holds one look per process id for this report only —
    a look may be a PowerShell call, and a process alive now may not be later."""
    from warp2.record.processes import identity
    by = (intent.get("details") or {}).get("by") or {}
    if not by.get("pid") or not by.get("started"):
        return False
    pid = int(by["pid"])
    if pid not in seen:
        seen[pid] = identity(pid) or {}
    return bool(seen[pid]) and seen[pid].get("started") == by.get("started")

class Pathway:
    """The single door. Assembles the record's lanes and runs actions through them.

    Intention: one place that knows the ORDER — stop before guard, guard before
    work, intent before effect, record after everything including the paths
    where nothing happened. Every other module here does one job; this one does
    the sequencing, and nothing else.
    """

    def __init__(self, root: Path, state: Path, run_id: str,
                 guard=None, stamps: Stamps | None = None, resume: bool = True) -> None:
        """Intention: build the record's parts for one run (evidence, journal, receipts, deadlines, stop, supervisor,
        stamps, resume) and plug in the one guard."""
        self.root = Path(root)
        self.state = ensure_dir(Path(state))
        self.run_id = run_id
        # Intention (2026-11-21): what this run is doing now, said in state/lanes/<run>.now.json (doing_now.py).
        self.now = DoingNow(state, run_id)
        # Intention: the lanes, separated — actions age, receipts are kept,
        # evidence is addressed by content, and the volatile stop lives outside
        # the tree entirely.
        self.evidence = Evidence(self.state / "evidence")
        self.journal = Journal(self.state / "journals" / f"{run_id}.jsonl", self.evidence)
        self.receipts = Receipts(self.state / "receipts" / "receipts.jsonl", self.evidence)
        self.deadlines = Deadlines(self.state / "deadlines.json")
        self.stop = Stop(mirror=self.state / "locks" / "stop.flag")
        self.supervisor = Supervisor(self.deadlines, self.stop, self.state / "diagnostics")
        self.stamps = stamps or Stamps(self.root, run_id)
        self.resume = Resume(self.receipts, stamp=self.stamps.of(), enabled=resume)
        # Intention: a hook, not a subsystem. The real gate is a later piece;
        # what the pathway guarantees now is that there is exactly ONE place for
        # it to be plugged into, so it can never be half-applied.
        self.guard = guard
        self._report_unconfirmed()

    # Intention: the first thing a run says is what the LAST run left in doubt.
    # A step with an intent and no receipt is an effect that may or may not have
    # landed in the world, and the only safe reading is "unknown" — so it is
    # named at the top of the new run rather than discovered by someone
    # wondering why a file is half written.
    def _report_unconfirmed(self) -> None:
        seen: dict = {}
        pending = [one for one in self.receipts.unconfirmed() if not _still_running(one, seen)]
        if not pending:
            return
        # Intention: SAID ONCE, AND THEN IT IS SAID. The sentence above is
        # "what the LAST run left in doubt" and the code meant "what every run
        # ever left in doubt" — a key only left the list when a receipt
        # appeared under it, and a receipt is written by the same `act()` call
        # that wrote the intent, inside a process that is gone. So the pile
        # only grew: 27 of them on Andrew's tree on 2026-09-11, read out at the
        # top of run after run, and the ONE that mattered — the `do_work` the
        # 16:54 run hung inside — sat in the middle of twenty-six ancient ones
        # looking exactly like them.
        #
        # Everything in this list predates this pathway, because the list was
        # taken as it was built — so naming it and ending it are the same act,
        # and the next run's report holds only what THIS run leaves behind.
        reason = ("reported at the start of the next run; no receipt can "
                  "follow an intent whose process has ended")
        ended = self.receipts.abandon(pending, reason)
        self.journal.append({
            "verb": "unconfirmed_from_earlier_run",
            "outcome": "noted",
            "count": len(pending),
            "ended": ended,
            "why_ended": reason,
            # Intention: AND WHEN IT STARTED. An intent is written before the
            # body runs, so its timestamp is the last moment the machine was
            # known to be alive inside that step — which is the whole answer to
            # "where did it stop" and was being thrown away.
            "steps": [{"key": e.get("key"), "verb": e.get("verb"),
                       "target": e.get("target"), "at": e.get("ts")}
                      for e in pending[:50]],
            "stamp": self.stamps.of(),
        })

    # -- the door -----------------------------------------------------------

    def act(self, verb: str, fn, target: str = "", args: tuple = (), kwargs: dict | None = None,
            score: int | None = None, consumed=(), produced=(), mutating: bool = False,
            isolate: bool | None = None, effect_of=None, occurrence: str = "",
            **context) -> dict:
        """Run one action through every guarantee, and record what became of it.

        Intention: the caller writes one line and gets, unavoidably: a stop
        check, a guard, a deadline it did not have to choose, a body it can
        cancel, a receipt if it changed anything, and an entry in the chain
        either way.

        `occurrence` is how a caller says THIS IS A NEW ATTEMPT, not the same
        step again. Skipping a repeat is only right when the step's effect must
        land exactly once; a step that reads a changing world and acts on what
        it finds — settling a unit of work, deriving what is left to do — is a
        different act every time it is taken, and memoising it would hand back
        an answer about a world that has moved. Found on the first real run:
        the second pass replayed the first pass's verdict.
        """
        action = {
            "verb": verb, "target": target, "score": score, "mutating": bool(mutating),
            "consumed": [str(c) for c in consumed], "produced": [str(p) for p in produced],
        }
        action.update(context)

        if self.stop.raised():
            return self._record(action, {"outcome": "halted", "seconds": 0.0,
                                         "error": self.stop.record().get("reason", "STOP")})
        # Intention: a magnitude on every altering action, before anything else
        # judges it. Smooth — the system's own confidence is a number from the
        # start, not a flag bolted on when someone needs one.
        if mutating and not _is_score(score):
            return self._record(action, {"outcome": "refused", "seconds": 0.0,
                                         "error": "an altering action must declare a score 1..1000"})
        if self.guard:
            try:
                self.guard(action)
            except Refusal as refusal:
                return self._record(action, {"outcome": "refused", "seconds": 0.0,
                                             "error": str(refusal)})

        def _body():
            """Intention: run the action's work under the supervisor, so it can be watched, isolated and timed; the
            lane's 'now' file says it is in this step while it runs, and how it ended after (doing_now.py)."""
            self.now.began(verb, target)
            began, result = time.monotonic(), {}
            try:
                result = self.supervisor.run(verb, fn, args=args, kwargs=kwargs, isolate=isolate)
                return result
            finally:
                self.now.ended(verb, (result or {}).get("outcome", "ended"), time.monotonic() - began)

        if not mutating:
            return self._record(action, _body())

        # Intention: a mutation is wrapped in intent-and-receipt, so a crash
        # between "about to" and "did" is visible as exactly that. The receipt
        # is only written as done when the supervised run actually succeeded —
        # a cancelled body returns an ordinary value and must never be
        # remembered as finished work.
        outcome = self.resume.step(
            verb, target or verb, _body,
            payload={"args": _describe(args), "kwargs": _describe(kwargs),
                     "occurrence": str(occurrence)},
            effect_of=(lambda result: {**(effect_of(result.get("value")) if effect_of else {}),
                                       **_judged(result, self.deadlines, verb)}),
            ok_if=lambda result: result.get("outcome") == "ok",
        )
        if outcome["outcome"] == "already_done":
            return self._record(action, {"outcome": "already_done", "seconds": 0.0,
                                         "value": outcome["value"], "error": "",
                                         "effect": outcome["effect"]})
        result = dict(outcome["value"])
        result["receipt"] = outcome["key"]
        result["effect"] = outcome["effect"]
        # Intention (2026-11-20, BUILD_LOG 2143): an answer the receipt could not keep makes this step an error, on
        # the record with the reason; the runner goes on (warp2/record/resume.py "unkept").
        if outcome["outcome"] == "unkept":
            result["outcome"] = "error"
            result["error"] = outcome.get("error", "")
        return self._record(action, result)

    # -- recording ----------------------------------------------------------

    # Intention: one writer, one shape, one place a field can be added. Every
    # entry carries the versions in force, because two records taken under
    # different conditions are not the same evidence.
    def _record(self, action: dict, result: dict) -> dict:
        entry = dict(action)
        entry.update({
            "outcome": result.get("outcome", "unknown"),
            "seconds": result.get("seconds", 0.0),
            "error": result.get("error", ""),
            "isolated": result.get("isolated", False),
            "notices": result.get("notices", []),
            "dump": result.get("dump", ""),
            "stamp": self.stamps.of(),
        })
        # Intention (2026-10-17): "stepped_past" — the errors this step's body
        # caught and went on from, by place and kind (warp2/record/swallowed.py).
        # Written only when there were some, like a receipt.
        # "child_pid" (2026-10-22): which child process ran it, so a cut-off
        # entry can be joined to the progress that child wrote under its mark.
        # "memory" (BUILD_LOG 1481): the room a child was given, what it was measured to need and its peak.
        # "loaded" (BUILD_LOG 2888): which build a child step ran - the code it called, hashed in the child.
        # Intention (BUILD_LOG 2824; Muse 3400: "inside and named - not inside and buried"): setup the step did
        # before its body's clock (named on the line as "setup") is counted inside its seconds; the body's own time
        # is said beside it as "work_seconds". A line with no setup is unchanged.
        setup = action.get("setup")
        if isinstance(setup, dict) and isinstance(setup.get("seconds"), (int, float)) and setup["seconds"] >= 0:
            work = float(entry["seconds"] or 0.0)
            entry["work_seconds"] = round(work, 3)
            entry["seconds"] = round(work + float(setup["seconds"]), 3)
        for optional in ("receipt", "effect", "stepped_past", "child_pid", "memory", "loaded"):
            if result.get(optional):
                entry[optional] = result[optional]
        if result.get("value") is not None:
            entry["value"] = result["value"]
        # Intention (2026-10-31, Remy for Andrew: "fix everything that is wrong"): "ok" says the body ran to its end;
        # whether it did its work, and whether it took far longer than it usually does, are said beside it — added
        # fields only, so the outcome, the chain and every line already written are unchanged.
        entry.update(_judged(result, self.deadlines, action.get("verb", "")))
        written = self.journal.append(entry)
        # Intention: the caller gets the recorded truth, not its own hopes —
        # including the sequence number, so it can point at its own action later.
        return {"seq": written["seq"], "outcome": written["outcome"],
                "value": result.get("value"), "error": entry["error"],
                "seconds": entry["seconds"], "entry": written}

    # -- reading ------------------------------------------------------------

    def entries(self) -> list[dict]:
        """Intention: every entry in this run's journal, as a list."""
        return list(self.journal.entries())

    def verify(self) -> dict:
        """Intention: check the chain of both the action journal and the receipts lane."""
        return {"actions": self.journal.verify(), "receipts": self.receipts.verify()}

    # Intention: what this run cost, in one place, so growth is watched rather
    # than discovered at 105 GB.
    def weight(self) -> dict:
        return {"journal": self.journal.weight(), "evidence": self.evidence.weight()}


# Intention (2026-10-31): what a body's own answer says it did not do — the words a step uses when it did nothing.
_DID_NOTHING = ("nothing", "paused", "skipped", "none")


def _judged_any(value: dict) -> bool:
    """Whether a body's answer says it taught its judgement parts at least one stage (`judged`: level -> counts).

    Intention (Andrew, 2026-09-25: "the fails can be just as important as the pass"; BUILD 2181): a failed stage taught
    as a failure is a lesson, so a turn that judged one is not a turn that taught nothing.
    """
    judged = value.get("judged")
    if not isinstance(judged, dict):
        return False
    for counts in judged.values():
        if isinstance(counts, dict) and any(isinstance(n, int) and not isinstance(n, bool) and n > 0
                                            for n in counts.values()):
            return True
    return False


def _judged(result: dict, deadlines, verb: str) -> dict:
    """Whether an "ok" body did its work, and whether it ran far past its usual time — {} when there is nothing to say.

    Intention (2026-10-31, Remy for Andrew: "fix everything that is wrong"). Measured that day: all 5,990 recent
    receipts said "ok", train_chat ran two hours against a usual twenty minutes, and turns that taught nothing read
    the same as turns that taught. Read from the body's own answer, never guessed:
      - "worked": False with "worked_why" — the answer says it did nothing (`did`), its look ran out of time
        (`stop_reason`), or it taught nothing it was there to teach (`taught` empty or 0);
        Intention (2026-11-02, BUILD_LOG 1108): a chat scenario that taught the say pair words
        (`words_taught` > 0) taught something, even when it taught no tags — measured that day, train_chat
        seq 13868 taught 5 words (speaker.pt lessons 18 -> 19) and was filed "nothing taught";
      - "over_usual": the seconds and the verb's own measured budget (deadline.py `budget`: its usual cost plus
        its spread), when a body took longer than that — a temperature, beside the outcome, not a verdict on it.
    """
    out: dict = {}
    if not isinstance(result, dict):
        return out
    # Intention: a child denied admission did no work. Keep its proven reason
    # in the receipt too, so restarting does not turn it into a failed try.
    memory = result.get("memory")
    if (result.get("outcome") == "refused" and result.get("isolated")
            and isinstance(memory, dict) and "needed_mb" in memory
            and memory.get("room_mb") == 0):
        return {"refused_for": "room"}
    if result.get("outcome") != "ok":
        return out
    value = result.get("value")
    why = ""
    if isinstance(value, dict):
        did = value.get("did")
        if isinstance(did, str) and did.strip().lower() in _DID_NOTHING:
            why = str(value.get("why") or f"did {did}")
        elif str(value.get("stop_reason") or "") == "out of time":
            why = "out of time"
        elif "taught" in value and value.get("taught") in (0, [], {}, None) and not _judged_any(value):
            # Intention (Andrew, 2026-09-25: "the fails can be just as important as the pass"; BUILD 2181):
            # teach_eye_what_was_made teaches its judgement parts every stage, passed or failed (`judged`), even when
            # no stage passed and `taught` is empty — measured 2026-11-22 seq 20074: two failed stages taught to
            # `judge: task` and `judge: wiring`, filed "nothing taught". Judged stages are teaching.
            why = "nothing taught"
        elif isinstance(value.get("acted"), list) and value["acted"] and all(
                isinstance(a, dict) and not a.get("taught") and not a.get("words_taught") and not a.get("held")
                for a in value["acted"]):
            why = "nothing taught"
    if why:
        out["worked"] = False
        out["worked_why"] = why[:200]
    try:
        seconds = float(result.get("seconds") or 0.0)
        budget = deadlines.budget(verb) if deadlines is not None and verb else None
        if budget and budget.get("basis") == "measured" and seconds > float(budget["seconds"]):
            out["over_usual"] = {"seconds": round(seconds, 1), "usual": round(float(budget["seconds"]), 1),
                                 "times": round(seconds / max(float(budget["seconds"]), 1e-9), 2)}
    except Exception:  # noqa: BLE001 — a reading that fails says nothing, as before
        pass
    return out


# Intention: the score is a magnitude in 1..1000, and nothing else counts —
# not True, not "high", not 0. Stated once so every caller means the same thing.
def _is_score(score) -> bool:
    return isinstance(score, int) and not isinstance(score, bool) and 1 <= score <= 1000


# Intention: describe arguments for the idempotency key without dragging them in
# whole. Two calls with the same arguments must produce the same description,
# and a live object must not make the key uncomputable.
def _describe(value) -> object:
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    if isinstance(value, (list, tuple)):
        return [_describe(v) for v in value]
    if isinstance(value, dict):
        return {str(k): _describe(v) for k, v in sorted(value.items(), key=lambda kv: str(kv[0]))}
    return f"<{type(value).__name__}>"
