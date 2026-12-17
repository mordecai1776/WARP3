# WARP3/warp2/record/supervisor.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/supervisor.py
#  Used by   : warp2/record/pathway.py (every action body runs through here).
#  Uses      : warp2/record/heartbeat.py (whether the body is still alive),
#              warp2/record/child_card.py (a child answers memory.child.request),
#              warp2/record/card_turn.py (a child step waits while a start gate has the card),
#              warp2/room/ (the room a child waits for and is fenced to, and
#              its measured peak - BUILD_LOG 1481),
#              warp2/record/deadline.py (what a verb COSTS — no longer what it
#              is allowed), warp2/record/stop.py (a raised halt kills the
#              child), warp2/settings.py, warp2/util.py; stdlib
#              multiprocessing, faulthandler, sys, threading, time, traceback.
#  Description:
#    Runs one action body and stays in control of it: watches whether it is
#    still beating, records a stack when it goes quiet, cancels it when it has
#    stopped, and kills it the moment STOP is raised. One master deadline, far
#    out, catches a body that never freezes and never finishes. Isolation is
#    decided by measurement, not by preference. An isolated outcome names its
#    child's process id ("child_pid", 2026-10-22), so a cut-off receipt can be
#    joined to the progress lines that child wrote under its own mark.
#    A child step takes the warp's share of the graphics card first (BUILD_LOG 1471): while a start gate is
#    waiting for the card or holding it, no new child starts; the wait is said on the outcome
#    ("card_wait_seconds", "card_waited_for") and is not counted in the step's own cost.
#    (2026-11-09, BUILD_LOG 1481) A child first waits for its measured need to
#    fit the room the WARP may take now, runs fenced to that room (a Windows
#    job object caps it), and its peak is kept for next time ("memory").
#    (BUILD_LOG 2282) ...and says whether free could be read (free_known) and
#    which reserve was tighter (free_from).
#    (BUILD_LOG 2276) A step refused for no room says the look that refused it
#    on its "memory": needed, free, owed, new and held, in MB.
#    (BUILD_LOG 1487) The fence is moved as the child runs: what its tree
#    holds plus the room there is now (warp2/room/moving.py).
#    (BUILD_LOG 1482) The child is handed its room (WARP3_ROOM_BYTES) and the
#    processor threads standing idle (warp2/room/machine.py), so its work can
#    size itself. A step run inline has the runner's growth measured;
#    one that grows it more than a bare child costs runs in a child next time,
#    and when the room is short the runner gives memory back after it.
#    (BUILD_LOG 2859) A child step also says the runner's own private bytes
#    before and after it ("runner_before_mb", "runner_after_mb" on "memory").
#    (BUILD_LOG 2885) and the runner's lifetime peak read right before the child starts and after it ends, with
#    the read times ("runner_peak_before_mb", "runner_peak_after_mb", "runner_peak_rose_mb").
#    (BUILD_LOG 2886) and how many OTHER steps ran in the runner while the child ran ("steps_beside"): the rise is
#    judged only when that is nought ("runner_peak_judged": "alone"), else it is kept and set aside with the reason.
#    (BUILD_LOG 2888, Codex 875, Muse 3586/3588) A child step says WHICH BUILD it ran ("loaded"): the child hashes
#    the code of its step and of every function of ours it calls into (warp2/record/loaded_code.py), and the runner
#    adds the hash of its own receipt writer as loaded ("writer"). A rise in the runner's peak on a child with no
#    step beside it is set aside ("rose with no step beside it, cause unnamed"), not passed.
#  User intention (Andrew, 2026-08-27):
#    The law stands — nothing runs outside the one guarded pathway, everything
#    is checked, guarded and recorded. What changes is only WHERE the body runs.
#    Measured reason: with bodies inline, WARP's two loop verbs stalled 79% and
#    89% of the time and one slow body held everything. This supervisor makes no
#    decisions and does no work of its own; it starts, watches, and kills. That
#    is not the daemon that crashed the old system — nothing here runs
#    unrecorded.
#    2026-11-09 17:45: "get the ram use down to reasonable levels and get it to
#    be adaptive to what it has access to" (BUILD_LOG 1481). 18:37: "if it
#    doesn't have enough, it needs to adjust. If it has more, it needs to adjust
#    to that" (BUILD_LOG 1482).
# ============================================================================
from __future__ import annotations

import faulthandler
import multiprocessing
import os
import pickle
import sys
import threading
import time
import traceback
from pathlib import Path

from warp2.record import heartbeat
from warp2.record.child_startup import note_target_stage
from warp2.record.card_turn import INSIDE_ENV, CardTurn
from warp2.record.child_card import ChildCard, control_from_dump
from warp2.settings import fraction, number
from warp2.util import ensure_dir, now_iso
from warp2.record.swallowed import joined, noted, since, snapshot
from warp2.record.loaded_code import loaded_receipt, module_digest

# How much more expensive than starting a child a body must be before isolating
# it is worth it. Below this, spawning costs more than the body — so cheap work
# runs inline and the choice is a measurement, not a preference.
ISOLATE_WHEN_TIMES_SPAWN = fraction("WARP3_ISOLATE_WHEN_TIMES_SPAWN", 5.0, minimum=1.0)

# How long a cancelled child is given to end politely before it is killed.
GRACE_SECONDS = fraction("WARP3_CANCEL_GRACE_SECONDS", 3.0, minimum=0.1)

# THE MASTER DEADLINE. The only duration in this file, and it is not a
# prediction about any verb — it is the outer edge, for a body that keeps
# beating and never finishes. Andrew, 2026-09-11: "have a master deadline way
# after that that will take care of when it runs off the rails or freezes." The
# freeze is the heartbeat's job; this is the running off the rails.
MASTER_SECONDS = fraction("WARP3_MASTER_DEADLINE_SECONDS", 6 * 3600.0, minimum=60.0)

# The measured cost of starting a child on this machine, filled in on first use.
# A number the system learns about itself rather than one somebody guessed.
_SPAWN_COST: dict[str, float] = {}
_CHILD_MEMORY: dict[str, int] = {}
# Intention: the longest a child has taken to say its first word, per start
# method — learned from real runs, so the start-up grace fits this machine.
_FIRST_BEAT: dict[str, float] = {}


# Intention (BUILD_LOG 2886, Muse 3582): every step that enters Supervisor.run in this process, on any thread, is
# counted as it begins and while it is in flight, so a child step can say whether any other step ran in the runner
# beside it - the only work that could have set the runner's lifetime peak while the child ran.
_STEPS = {"begun": 0, "in_flight": {}}
_STEPS_LOCK = threading.Lock()


def _step_entered() -> None:
    """Intention (BUILD_LOG 2886): one more step has begun and is in flight in this process, on this thread."""
    me = threading.get_ident()
    with _STEPS_LOCK:
        _STEPS["begun"] += 1
        _STEPS["in_flight"][me] = _STEPS["in_flight"].get(me, 0) + 1


def _step_left() -> None:
    """Intention (BUILD_LOG 2886): a step has ended; it is no longer in flight on this thread."""
    me = threading.get_ident()
    with _STEPS_LOCK:
        left = _STEPS["in_flight"].get(me, 0) - 1
        if left > 0:
            _STEPS["in_flight"][me] = left
        else:
            _STEPS["in_flight"].pop(me, None)


def steps_now() -> dict:
    """Intention (BUILD_LOG 2886): how many steps have begun in this process, and how many are in flight now on
    threads other than the caller's (a step that called this one on the same thread is waiting, not working)."""
    me = threading.get_ident()
    with _STEPS_LOCK:
        others = sum(count for thread, count in _STEPS["in_flight"].items() if thread != me)
        return {"begun": _STEPS["begun"], "others_in_flight": others}


def _write_traceback(handle, exc) -> None:
    """Intention: the full traceback of a child's error, written into its dump file; never raises."""
    if handle is None:
        return
    import traceback
    try:
        handle.write("".join(traceback.format_exception(type(exc), exc, exc.__traceback__)))
        handle.flush()
    except Exception as failed:  # Intention: saying where must not become a new failure.
        noted("warp2/record/supervisor.py:_write_traceback", failed)


class LateStacks:
    """Write a child's own stacks into its dump file, every `every` seconds, safely.

    Intention (2026-10-17, fix 317): THE OLD DUMPER WAS THE CRASH. The child
    asked faulthandler to dump every thread every 120 s (repeat=True). That
    dump is done by a watchdog thread that walks the other threads' frames
    WITHOUT the interpreter lock, while they run — and five picture children
    in a row died with exit 0xC0000005 at the very tick of that timer, each
    dump cut off mid-line by "Windows fatal exception: access violation"
    (one at 1.6 GB, with 8.5 GB free, on the processor: not memory, not the
    card). Now the regular dump is read by a Python thread that holds the
    lock (sys._current_frames), so nothing moves while it reads. faulthandler
    is kept only as a dead man: this thread re-arms it on every wake, so it
    fires only when this thread could not run for two periods — a call
    that holds the lock and never gives it back, when every frame is still
    and the walk is safe. That keeps what fix 4.11 wanted: a frozen child
    still says where it is.
    """

    def __init__(self, handle, every: float):
        """Intention: remember where to write and how often; nothing starts until start()."""
        self.handle = handle
        self.every = max(0.05, float(every))
        self._stop = threading.Event()
        self._thread = None
        # Intention (BUILD_LOG 2843): the longest this thread has actually waited between wakes. On a machine that is
        # busy the thread can be kept from running for longer than its period without the child being frozen -
        # measured 2026-12-09, a busy child under a loaded machine was walked by the dead man at two periods.
        self.longest = self.every
        self._woke = None

    def start(self) -> "LateStacks":
        """Intention: start the reading thread; returns itself. The dead man is armed by the thread at its first wake
        (BUILD_LOG 2843): armed here, before the thread had ever run, a machine too busy to start it within two
        periods had the dead man walk a child that was only waiting for a processor (measured 2026-12-09: "Timeout
        (0:00:01)!" in a busy child's dump, every run while the lab ran beside it)."""
        self._thread = threading.Thread(target=self._run, name="late-stacks", daemon=True)
        self._thread.start()
        return self

    def stop(self) -> None:
        """Intention: end the reading thread and disarm the dead man; never raises."""
        self._stop.set()
        try:
            faulthandler.cancel_dump_traceback_later()
        except Exception as exc:  # Intention: ending the watch must not become a failure.
            noted("warp2/record/supervisor.py:LateStacks.stop", exc)

    def _arm(self) -> None:
        """Intention: (re)start the dead man's count from now - twice the longest this thread has really had to wait
        between wakes (at least two periods), so a machine too busy to run it on time is not read as a frozen child."""
        faulthandler.dump_traceback_later(self.longest * 2.0, repeat=False, file=self.handle)

    def _noted_wake(self) -> None:
        """Intention: how long since the last wake, kept when it is the longest yet."""
        now = time.monotonic()
        if self._woke is not None:
            self.longest = max(self.longest, now - self._woke)
        self._woke = now

    def _run(self) -> None:
        """Intention: every period, re-arm the dead man and write every thread's stack, read under the lock."""
        self._woke = time.monotonic()
        while not self._stop.wait(self.every):
            try:
                # Intention (BUILD_LOG 2852): the stacks are written FIRST and the dead man armed after, so the time
                # the writing itself takes on a busy machine is never counted against the child; and the wait that
                # sets the count runs from one arming to the next, the writing included.
                self._write()
                self._noted_wake()
                self._arm()
            except Exception as exc:  # Intention: a stack that cannot be written is said, never fatal.
                noted("warp2/record/supervisor.py:LateStacks._run", exc)

    def _write(self) -> None:
        """Intention: one block naming each thread and its stack, most recent call last, then flush."""
        names = {t.ident: t.name for t in threading.enumerate()}
        lines = [f"Late ({self.every:.1f} s) — every thread, read under the lock, at {now_iso()}:\n"]
        for ident, frame in sys._current_frames().items():
            if ident == threading.get_ident():
                continue
            lines.append(f"\nThread {ident:#x} ({names.get(ident, '?')}), most recent call last:\n")
            lines.extend(traceback.format_stack(frame))
        self.handle.write("".join(lines) + "\n")
        self.handle.flush()


# Intention: the body of the child process. It installs its own stack dumper
# first, so that a body which goes quiet reports where it is FROM THE PROCESS
# THAT IS STUCK — WARP dumped the watching thread's stacks, which is the one
# place the answer never is. Then it runs the target and hands back either a
# value or the text of what went wrong; an exception object is not sent back
# because unpickling one can fail in the parent, and the recorder must not be
# the thing that breaks.
def _child(queue, target, args, kwargs, dump_path: str, late_after: float,
           beat_path: str = "", beat_every: float = 0.0) -> None:
    handle = None
    beating = None
    late = None
    card = None
    # Intention (2026-10-17): what the child steps past is counted in the
    # child's own process, so it is sent back with the result.
    before = snapshot()
    # Intention (BUILD_LOG 1471): this child is inside its parent's turn on the card; a step it runs itself does
    # not ask again (it would wait for its own parent).
    os.environ[INSIDE_ENV] = "1"
    try:
        note_target_stage(target, "child_entry")
        if dump_path:
            handle = open(dump_path, "w", encoding="utf-8")
            # Intention (2026-10-17, fix 317): read safely, not by faulthandler's
            # unlocked walk — see LateStacks.
            late = LateStacks(handle, late_after).start()
            # Intention (2026-10-09, fix 4.11): a hard crash — a memory access
            # violation, which no Python handler sees — writes every thread's
            # stack to the same file as it dies. The picture work ended eight
            # times with exit 0xC0000005 and nothing said where.
            faulthandler.enable(file=handle, all_threads=True)
        # Intention: SAY "STILL HERE" FROM A THREAD OF ITS OWN, so the parent
        # can tell a body that is working from one that has frozen without
        # knowing anything about how long the work should take. The thread is a
        # daemon and does nothing else — if it did, a fault in it could stop the
        # body it exists to watch.
        if beat_path:
            # Intention: beat at the parent's pace. A spawned child does not
            # share the parent's settings, only what it is handed.
            beating = heartbeat.Beating(Path(beat_path), every=beat_every).start()
        # Intention (2026-11-01, Muse-1028): a child's memory can be asked for
        # (state/control/memory.child.request), like the runner's card.
        control = control_from_dump(dump_path)
        if control is not None:
            card = ChildCard(control).start()
        # Intention (BUILD_LOG 2888, Codex 875, Muse 3588): which build this child runs - the code it imported,
        # hashed here in the child, never read from the disk afterwards. It never raises.
        loaded = loaded_receipt(target)
        value = target(*args, **(kwargs or {}))
        try:
            queue.put(("ok", value, since(before), loaded))
        except Exception as exc:  # a result that cannot cross the boundary
            queue.put(("error", f"result could not be returned: {exc!r}", since(before), loaded))
    except BaseException as exc:
        # Intention (2026-10-16): A CHILD'S ERROR SAYS WHERE, like an inline
        # one (_where). The picture maker failed three times with only
        # "float() argument must be ... not 'NoneType'" in the record and an
        # empty dump file. The whole traceback now goes into the dump file the
        # record already points at.
        _write_traceback(handle, exc)
        try:
            queue.put(("error", repr(exc), since(before)))
        except Exception as exc:
            noted("warp2/record/supervisor.py:_child", exc)
    finally:
        if card is not None:
            card.stop()
        if beating is not None:
            beating.stop()
        if late is not None:
            late.stop()
        if handle:
            handle.close()


class Supervisor:
    """Start a body, watch it against its deadline, and be able to stop it.

    Intention: one owner of "is this still running and should it be". The
    pathway decides whether an action may run; this decides only what happens
    to it while it does.
    """

    def __init__(self, deadlines, stop, diagnostics_dir: Path, start_method: str | None = None, room=None) -> None:
        """Intention: keep the deadlines, the stop, the diagnostics folder, and how child processes are started;
        the room each child waits for and is fenced to (BUILD_LOG 1481), and where its measured peak is kept."""
        self.deadlines = deadlines
        self.stop = stop
        self.diagnostics = ensure_dir(Path(diagnostics_dir))
        from warp2.room.peaks import Peaks
        self.peaks = Peaks(Path(diagnostics_dir).parent / "room" / "peaks.json")
        self.room = room
        # Intention: the platform's own default — fork where it exists, spawn on
        # Windows. Named as a setting because a body that is not picklable needs
        # fork, and that is a property of the work, not of the supervisor.
        self.start_method = start_method or multiprocessing.get_start_method()
        # Intention (BUILD_LOG 1471): the card is shared with the start gate; its marks live beside the
        # diagnostics, in the same state folder (state/locks/card).
        self.turn = CardTurn(self.diagnostics.parent)

    # Intention: the isolation decision, made from measurement — and from the
    # verb's TYPICAL cost, not from its deadline, which is floored so that fast
    # work is not cancelled on a twitch. A verb that
    # costs less than a few times the price of starting a child is run inline,
    # because paying more to watch something than it costs to do it is not
    # adaptive, it is ceremony.
    def should_isolate(self, verb: str) -> bool:
        cost = self.deadlines.cost(verb)
        if cost["basis"] == "unmeasured":
            return True
        if cost["seconds"] >= self.spawn_cost() * ISOLATE_WHEN_TIMES_SPAWN:
            return True
        # Intention (BUILD_LOG 1482): A STEP THAT GROWS THE RUNNER MORE THAN A CHILD COSTS RUNS IN A CHILD. Measured
        # 2026-10-29 to 11-09: the runner held 5.9 GB typically and 29 GB at its peak, from work run inside it. Run
        # in a child, the same work is fenced to its room and gives all of it back when it ends.
        return self.peaks.need("inline:" + str(verb)) > self.child_memory()

    def can_isolate(self, target, args: tuple = (), kwargs: dict | None = None) -> bool:
        """Whether this body can cross the selected process boundary.

        Intention: ON SPAWN, ASK BEFORE STARTING. Windows must pickle the body
        and everything handed to it; a local worker, lambda, or object holding
        an open store cannot make that trip. Those are legitimate bodies when
        the caller owns their state, so the caller may deliberately run them
        inline. An explicit request for isolation is still strict and still
        returns an error in :meth:`run` when the body cannot cross.
        """
        if self.start_method != "spawn":
            return True
        try:
            pickle.dumps((target, args, kwargs or {}), protocol=pickle.HIGHEST_PROTOCOL)
        except (AttributeError, TypeError, pickle.PickleError):
            return False
        return True

    # Intention: what starting a child actually costs on THIS machine, measured
    # once and remembered. Windows spawn is an order of magnitude dearer than
    # Linux fork, and a constant written by someone on one of them would be
    # wrong on the other.
    def spawn_cost(self) -> float:
        if self.start_method in _SPAWN_COST:
            return _SPAWN_COST[self.start_method]
        ctx = multiprocessing.get_context(self.start_method)
        started = time.monotonic()
        proc = ctx.Process(target=_noop)
        proc.start()
        proc.join()
        cost = max(time.monotonic() - started, 0.001)
        _SPAWN_COST[self.start_method] = cost
        return cost

    def child_memory(self) -> int:
        """The memory a bare child holds on this machine, measured once.

        Intention (BUILD_LOG 1482): the price of isolating by memory, the way spawn_cost is its price in time - an
        inline step that grows the runner by more than this is cheaper in a child.
        """
        if self.start_method in _CHILD_MEMORY:
            return _CHILD_MEMORY[self.start_method]
        import psutil
        ctx = multiprocessing.get_context(self.start_method)
        ready, done = ctx.Event(), ctx.Event()
        proc = ctx.Process(target=_rest, args=(ready, done))
        proc.start()
        held = 0
        try:
            if ready.wait(max(1.0, self.spawn_cost() * float(heartbeat.GONE_MULTIPLE))):
                from warp2.room.inline import committed  # same unit as an inline step's growth (BUILD_LOG 2857)
                held = committed(psutil.Process(proc.pid).memory_info())
        except Exception:  # fault: ok - a child that cannot be read leaves the price unknown, so no step moves by it
            held = 0
        finally:
            done.set()
            proc.join(timeout=GRACE_SECONDS)
            if proc.is_alive():
                proc.kill()
        _CHILD_MEMORY[self.start_method] = held or (1 << 62)
        return _CHILD_MEMORY[self.start_method]

    def run(self, verb: str, target, args: tuple = (), kwargs: dict | None = None,
            isolate: bool | None = None) -> dict:
        """Run one body and report what became of it.

        Intention: every path out of here returns the same shape, including the
        paths where nothing ran. An outcome that is missing because the action
        never started is the outcome that goes unrecorded, and unrecorded is how
        WARP ended up with mechanisms nobody could prove had ever fired.
        """
        if self.stop.raised():
            return self._outcome(verb, "halted", seconds=0.0, error="STOP is raised")
        _step_entered()  # BUILD_LOG 2886: counted for the steps a child step can say ran beside it
        try:
            return self._run(verb, target, args, kwargs, isolate)
        finally:
            _step_left()

    def _run(self, verb: str, target, args: tuple, kwargs: dict | None, isolate: bool | None) -> dict:
        """Intention: the body of run() - the isolation decision, the card turn, and the body run inline or in a
        child; split out (BUILD_LOG 2886) only so run() can count the step in flight around it."""
        if isolate is None:
            isolated = self.should_isolate(verb) and self.can_isolate(target, args, kwargs)
        else:
            isolated = isolate
        # Intention (BUILD_LOG 1471): A CHILD STEP WAITS WHILE A START GATE HAS THE CARD, before its clock
        # starts, so the wait is said on the outcome and never taught to the step's measured cost.
        # Intention (BUILD_LOG 3028): unless the body says it never touches the card (`uses_card = False`). The gate
        # waits for every mark on the card, and it is there because a deploy's tests failed on "CUDA error: out of
        # memory" - a body with no card work in it cannot cause that, so holding the gate behind it buys nothing.
        # Measured 2026-12-16: keep_in_the_pieces_book, which imports no torch anywhere under it, held the card for
        # nearly three hours of processor work with a gate behind it. A body says this of itself, so a body that
        # says nothing is treated as before.
        mark, card_wait, waited_for = (None, 0.0, [])
        if isolated and bool(getattr(target, "uses_card", True)):
            mark, card_wait, waited_for = self.turn.step(verb, self.stop)
            if mark is None and self.stop.raised():
                got = self._outcome(verb, "halted", seconds=0.0, error="STOP raised while waiting for the card")
                got["card_wait_seconds"], got["card_waited_for"] = card_wait, waited_for
                return got
        started = time.monotonic()
        # Intention (2026-10-17): EVERY ERROR THIS STEP STEPPED PAST GOES ON
        # ITS RECORD — counted here in this process, plus whatever an isolated
        # child counted in its own and sent back.
        before = snapshot()
        if not isolated:
            got = self._inline(verb, target, args, kwargs, started)
        else:
            try:
                got = self._isolated(verb, target, args, kwargs, started)
            finally:
                if mark is not None:
                    mark.take_away()
            if waited_for:
                got["card_wait_seconds"], got["card_waited_for"] = card_wait, waited_for
        got["stepped_past"] = joined(since(before), got.get("stepped_past", {}))
        return got

    # -- the two ways a body runs -------------------------------------------

    # Intention: inline, for work too cheap to be worth watching from outside.
    # It is still recorded, still stamped, still bounded — the only thing it
    # lacks is the ability to be cancelled, which is the honest trade for work
    # that finishes in the time a child takes to start.
    # Intention (2026-10-09, check F7): CTRL+C AND EXIT ARE A PERSON OR THE
    # PROCESS ENDING THE RUN, NOT A STEP'S ERROR. Catching BaseException wrote
    # them down as an error and the loop went on, so the halt WARP3.bat offers
    # did not halt. Only `Exception` is a step's own failure; the rest is said
    # where it happened and then let through (the resume layer still writes
    # its receipt on the way out).
    def _inline(self, verb, target, args, kwargs, started) -> dict:
        from warp2.room.inline import InlineGrowth
        growth = InlineGrowth(self.peaks, verb)
        try:
            value = target(*args, **(kwargs or {}))
            got = self._finish(verb, "ok", started, value=value, isolated=False)
        except Exception as exc:
            got = self._finish(verb, "error", started, error=repr(exc), isolated=False,
                               dump=self._where(verb, exc))
        except BaseException as exc:
            self._where(verb, exc)
            raise
        got["memory"] = growth.ended()
        return got

    def _where(self, verb, exc) -> Path | None:
        """Where an inline body failed, written beside the other dumps.

        Intention: AN ERROR THAT SAYS WHERE. Measured 2026-09-25:
        assemble_webs failed with "string indices must be integers, not
        'str'" and nothing in the record said which line. The whole traceback
        is written to diagnostics/error_<verb>.txt — one file per verb, the
        latest failure only, so it cannot pile up — and the record points at it.
        """
        import traceback
        try:
            path = self.diagnostics / f"error_{str(verb).replace('/', '_')}.txt"
            path.write_text(f"{now_iso()} {verb}\n" + "".join(
                traceback.format_exception(type(exc), exc, exc.__traceback__)), encoding="utf-8")
            return path
        except Exception:
            return None

    # Intention: isolated, for everything else. The parent holds the clock and
    # the stop; the child holds the work. The polling interval is derived from
    # the deadline rather than fixed, so a two-second body is watched closely
    # and an hour-long one is not woken a thousand times for nothing.
    def _start_grace(self) -> float:
        """How long a child may take to say its first word, on this machine.

        Intention: measured, never written down — the spawn cost of a bare
        child, or the longest first beat seen, whichever is more, times the
        same multiple that turns silence into gone.
        """
        seen = max(self.spawn_cost(), _FIRST_BEAT.get(self.start_method, 0.0))
        return seen * float(heartbeat.GONE_MULTIPLE)

    def _learn_first_beat(self, seconds: float) -> None:
        """Intention: keep the longest start seen, so the grace only grows to fit."""
        _FIRST_BEAT[self.start_method] = max(_FIRST_BEAT.get(self.start_method, 0.0), float(seconds))

    def _isolated(self, verb, target, args, kwargs, started) -> dict:
        """Intention: run the work in a child process watched by its heartbeat; end it only when it goes silent
        (frozen) or the stop is raised, and return its outcome."""
        ctx = multiprocessing.get_context(self.start_method)
        queue = ctx.Queue(1)
        dump = self.diagnostics / f"late_{verb.replace('/', '_')}_{int(time.time())}.txt"
        # Intention: THE BEAT REPLACES THE PREDICTION. What used to be here was
        # `deadlines.stages(verb)` — a measured mean plus four spreads, times
        # three — and a body was cancelled for exceeding it whether or not it
        # was doing anything. That is a guess about the future used as grounds
        # to kill work, and it killed training twice in one run at 602 s with a
        # complete dataset. The child says it is there; this watches that, and
        # nothing else decides whether it is frozen.
        watching = heartbeat.Watching(heartbeat.beat_path(heartbeat.scratch(), verb),
                                      grace=self._start_grace())
        # Intention (BUILD_LOG 1481): THE CHILD WAITS FOR ITS ROOM. What it was measured to need must fit what the
        # WARP may take now (warp2/room/); it is then fenced to that room, so it cannot push the machine into the
        # page file (measured 2026-10-30: 37 GB held on a 16 GB machine).
        # Intention (Andrew, 2026-11-29 19:00: "it should adapt to what is there with what it is doing"; BUILD_LOG
        # 2458): A STEP THAT SIZES ITS OWN WORK NEITHER WAITS NOR IS REFUSED. It is handed the room there is and
        # takes pieces that fit it (warp2/room/mine.py my_room, asked again for every piece). Measured on the live
        # warp 2026-11-30 15:41-15:42: `find_what_needs_tags` was refused for needing 1,067 MB,
        # `dehydrate_what_is_not` for 3,015 MB, and `learn_from_the_mines` was refused TWICE while needing nothing
        # at all - all three size their own work, and all three had work waiting.
        from warp2.room.by_itself import refused, room_for
        # Intention (BUILD_LOG 2895): short of the step's measured need, the runner lets go of its Eye first.
        from warp2.room.inline import _give_back
        given = room_for(verb, self._room(), self.stop, self.peaks.need(verb), give_back=_give_back)
        if given["halted"]:
            watching.forget()
            return self._outcome(verb, "halted", time.monotonic() - started, error="STOP raised while waiting for room",
                                 isolated=True)
        if refused(verb, given):
            watching.forget()
            # Intention (BUILD_LOG 2276, Codex 626): a refusal keeps the same look it was decided on - free, owed,
            # new and what the warp held - beside the need, so nought room is said, not guessed from later samples.
            got = self._outcome(verb, "refused", time.monotonic() - started, isolated=True,
                                error=(f"no room for it on this machine now (needs {given['need'] / 2**20:.0f} MB; "
                                       f"the rest of the machine needs what is free)"))
            got["memory"] = _refused_room(given)
            return got
        # Intention: the wait for room is said on the outcome ("memory") and is not counted in the step's own cost.
        started += given["waited"]
        # The child dumps its own stack once it has been quiet long enough to
        # be worth looking at, so a notice always has something to read.
        from warp2.room.machine import idle_threads, thread_env
        from warp2.room.mine import ROOM_ENV
        runner_before = _runner_now()  # BUILD_LOG 2859: the runner's own bytes, before and after its child
        # BUILD_LOG 2975: the child is handed its step's name too (STEP_ENV), put back after start like the rest.
        handed = dict(thread_env(idle_threads()), **{ROOM_ENV: str(int(given["room"])), STEP_ENV: str(verb)})
        was = {name: os.environ.get(name) for name in handed}
        os.environ.update(handed)
        try:
            proc = ctx.Process(
                target=_child,
                args=(queue, target, args, kwargs, str(dump),
                      float(watching.silent), str(watching.path),
                      float(heartbeat.BEAT_SECONDS)),
            )
            note_target_stage(target, "parent_spawn")
            peak_before = _runner_peak()  # BUILD_LOG 2885: the runner's highest commit, read right before the child starts
            steps_before = steps_now()  # BUILD_LOG 2886: which other steps are in flight or begin while the child runs
            proc.start()
            _restore(was)
        except (AttributeError, TypeError, ValueError, OSError) as exc:
            _restore(was)
            # Intention: FOUND BY THE SPAWN-PARITY TEST, WHICH IS WHY IT EXISTS.
            # On Windows a child is spawned, not forked, so the body is pickled
            # — and a lambda, a closure or a bound local cannot be. That failure
            # happens in the PARENT, before anything runs, and unguarded it
            # would escape the one pathway and leave no entry at all: the exact
            # class of silence this whole piece is built to make impossible.
            # Falling back to running it inline is refused on purpose, because
            # an inline body cannot be cancelled and the caller asked for one
            # that could.
            watching.forget()
            return self._finish(
                verb, "error", started, isolated=True,
                error=(f"body cannot be sent to a child process ({exc!r}); "
                       "isolated work must be a module-level function"),
            )
        # Intention (BUILD_LOG 1487): the fence moves with the machine while the child runs (warp2/room/moving.py).
        from warp2.room.moving import MovingFence
        fenced = MovingFence(proc.pid, given["room"])
        try:
            got = self._watch(verb, proc, queue, watching, dump, started, fenced)
        finally:
            peak = fenced.peak()
            fenced.close()
        got["memory"] = self._kept_peak(verb, peak, given, fenced.capped)
        got["memory"].update(runner_bytes(runner_before))
        got["memory"].update(runner_peaks(peak_before))
        got["memory"].update(judged_alone(got["memory"], steps_before))
        return got

    def _room(self):
        """Intention: the room each child waits for - made when first asked, so a supervisor never asked costs nothing."""
        if self.room is None:
            from warp2.room.wait import RoomWait
            self.room = RoomWait()
        return self.room

    def _kept_peak(self, verb, peak: int, given: dict, capped: bool) -> dict:
        """Intention: the child's measured peak kept as what it needs next time, and said beside its outcome."""
        self.peaks.record(verb, peak, given["room"])
        return {"peak_mb": round(peak / 2**20), "room_mb": round(given["room"] / 2**20),
                "needed_mb": round(given["need"] / 2**20), "waited": given["waited"], "fitted": given["fits"],
                "fenced": bool(capped), "gave_back_first": bool(given.get("gave_back_first", False))}

    def _watch(self, verb, proc, queue, watching, dump, started, fenced) -> dict:
        """Intention: watch a started child until it answers, dies, goes quiet, runs off the rails or is halted;
        its memory looked at on every wake where it cannot be read after."""
        # Intention: SHORT, BECAUSE WHAT IS BEING READ IS CHEAP AND THE ANSWER
        # MATTERS AT THE END. Each wake is one `stat` and one queue check; what
        # it buys is how long a body that has ALREADY FINISHED waits before the
        # parent notices. The old interval was the deadline over a hundred, and
        # for an unmeasured verb that was a FULL SECOND of dead time on every
        # isolated action — measured 655 ms against 503 ms per action just by
        # halving it. A twentieth of a second is still nothing to do twenty
        # times a second, and it never delays anybody by more than that.
        interval = min(0.05, max(0.005, float(heartbeat.BEAT_SECONDS) / 4.0))
        notices: list[dict] = []
        result = None
        first_word = None
        while True:
            fenced.look()
            if not queue.empty():
                result = queue.get()
                break
            if not proc.is_alive():
                # Died without answering: a crash inside the child, or a kill
                # from outside. Either way the parent still records an outcome.
                if not queue.empty():
                    result = queue.get()
                break
            elapsed = time.monotonic() - started
            if first_word is None and watching.heard():
                first_word = elapsed
                self._learn_first_beat(first_word)
            if self.stop.raised():
                self._end(proc)
                watching.forget()
                return _named(proc, self._finish(verb, "halted", started, error="STOP raised while running",
                                    notices=notices, dump=dump, isolated=True))
            # Intention: FROZEN. It has stopped saying it is there, so whatever
            # it was doing it is not doing it any more.
            if watching.gone():
                self._end(proc)
                watching.forget()
                return _named(proc, self._finish(verb, "cancelled", started,
                                    error=watching.says(),
                                    notices=notices, dump=dump, isolated=True))
            # Intention: OFF THE RAILS. The master deadline, and the only
            # duration this file holds — for a body that keeps beating and
            # never finishes. It is deliberately far out, because a body that
            # is still alive is not the thing this is for.
            if elapsed >= float(MASTER_SECONDS):
                self._end(proc)
                watching.forget()
                return _named(proc, self._finish(verb, "cancelled", started,
                                    error=(f"still running after {elapsed:.0f}s, past the "
                                           f"master deadline of {float(MASTER_SECONDS):.0f}s"),
                                    notices=notices, dump=dump, isolated=True))
            if watching.late() and not notices:
                # Intention: late is a NOTICE, and it is only useful if it says
                # where. The child has been dumping its own stack since it went
                # quiet this long.
                notices.append({"at": now_iso(), "elapsed": elapsed, "state": "late",
                                "quiet_for": round(watching.quiet_for(), 1),
                                "dump": str(dump) if dump.exists() else ""})
            time.sleep(interval)
        # Intention (codex-482): an answer crosses the queue before child teardown
        # and interpreter finalizers finish. Do not release the next turn while
        # this process still owns memory. The cancellation grace is not an exit
        # deadline for an otherwise completed child; STOP still works here.
        while proc.is_alive():
            fenced.look()
            if self.stop.raised():
                self._end(proc)
            else:
                proc.join(timeout=interval)
        proc.join(timeout=0)
        watching.forget()
        # Intention: the child's own tally of what it stepped past, when it sent one.
        child_tally = result[2] if result and len(result) > 2 and isinstance(result[2], dict) else {}
        if result and result[0] == "ok":
            got = self._finish(verb, "ok", started, value=result[1], notices=notices,
                               dump=dump, isolated=True)
        else:
            error = result[1] if result else f"child ended without a result (exit {proc.exitcode})"
            got = self._finish(verb, "error", started, error=error, notices=notices,
                               dump=dump, isolated=True)
        got["stepped_past"] = child_tally
        got["loaded"] = loaded_block(result)
        return _named(proc, got)

    # -- ending a child ------------------------------------------------------

    # Intention: ask, then insist. A body given no chance to close its files
    # leaves torn state behind; a body given forever is not cancelled at all.
    def _end(self, proc) -> None:
        if proc.is_alive():
            proc.terminate()
            proc.join(timeout=GRACE_SECONDS)
        if proc.is_alive():
            proc.kill()
            proc.join(timeout=GRACE_SECONDS)

    # -- one shape for every outcome ----------------------------------------

    def _finish(self, verb, outcome, started, value=None, error="", notices=None,
                dump: Path | None = None, isolated=False) -> dict:
        """Intention: close one run of work: learn its time if it ended ok, then build the outcome."""
        seconds = time.monotonic() - started
        # Intention: only a body that ran to its own end teaches the deadline
        # anything. Folding a cancellation back in would teach the system that
        # this verb takes exactly as long as the limit it just hit, and the
        # limit would climb forever.
        if outcome == "ok":
            self.deadlines.observe(verb, seconds)
            try:
                self.deadlines.save()
            except OSError:
                pass
        return self._outcome(verb, outcome, seconds, value=value, error=error,
                             notices=notices, dump=dump, isolated=isolated)

    @staticmethod
    def _outcome(verb, outcome, seconds, value=None, error="", notices=None,
                 dump: Path | None = None, isolated=False) -> dict:
        """Intention: the one shape every run of work is reported in."""
        return {
            "verb": verb,
            "outcome": outcome,
            "seconds": round(float(seconds), 4),
            "value": value,
            "error": error,
            "notices": notices or [],
            "isolated": bool(isolated),
            "dump": str(dump) if dump and Path(dump).exists() else "",
        }


# Intention (2026-10-22): A RECEIPT SAYS WHICH CHILD IT WAS. A run the master
# deadline cut off was recorded as "cancelled" with seconds and an error line
# only; the child's own progress (state/work/picture_device.jsonl size lines)
# sits under a mark that starts with the child's process id, and nothing in
# the receipt pointed at it. The id is the join key: a lane mark that starts
# with it, inside this entry's time, is this run.
def _named(proc, got: dict) -> dict:
    """Intention: put the child's process id on an isolated outcome, whatever the outcome was."""
    got["child_pid"] = proc.pid
    return got


def _refused_room(given: dict) -> dict:
    """Intention: what a refused step needed and the one look that refused it, in MB (none when the wait gave none)."""
    reading = given.get("reading") or {}
    said = {"needed_mb": round(given["need"] / 2**20), "room_mb": 0, "waited": given.get("waited", 0.0),
            "fitted": False}
    for name in ("free", "owed", "held", "new"):
        said[f"{name}_mb"] = round(reading[name] / 2**20) if name in reading else None
    said["free_known"] = reading.get("free_known") if reading else None
    said["free_from"] = reading.get("free_from")
    # Intention (BUILD_LOG 2900; Muse 3640): the owed part says whom it is kept for - the program, the most it was
    # seen to hold and what it holds now (owed = most - now) - so the reserve can be graded, not only obeyed.
    to = reading.get("owed_to") if reading else None
    if isinstance(to, dict):
        said["owed_to"] = {"name": to.get("name"),
                           "most_mb": round(to["most"] / 2**20) if type(to.get("most")) is int else None,
                           "now_mb": round(to["now"] / 2**20) if type(to.get("now")) is int else None}
        # Intention (BUILD_LOG 2901; Muse 3645): who the program is, on the same line, when the look carried it -
        # its pid, parent pid and name, and start time - so own-or-outside is checked by parent, not by a later hunt.
        # Intention (BUILD_LOG 2902; Muse 3648): and the chain of its parents with start times, as the look saw it.
        for key in ("pid", "parent_pid", "parent", "started", "chain"):
            if key in to:
                said["owed_to"][key] = to[key]
    return said


# Intention: the cheapest possible child, used only to measure what starting one
# costs. Top level so it can be pickled on the platforms that need to.
def _noop() -> None:
    return None


# Intention (BUILD_LOG 2975; Muse 3815): the setting a child is handed with its step's verb, so what it writes
# (the Eye's save line, projects/behemoth_eye/eye/save_phases.py STEP_ENV - the same text) names the step itself.
STEP_ENV = "WARP3_CHILD_STEP"


def _rest(ready, done) -> None:
    """Intention (BUILD_LOG 1482): a bare child that says it is up and waits, so what it holds can be measured."""
    ready.set()
    done.wait()


def _restore(was: dict) -> None:
    """Intention: the environment settings put back as they were before a child was started with its own."""
    for name, value in was.items():
        if value is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = value


def _runner_now() -> int:
    """Intention (BUILD_LOG 2859, Codex 850): the runner's committed memory now, in the unit an inline step's growth
    is measured in (warp2/room/inline.py committed); nought when it cannot be read."""
    from warp2.room.inline import _own
    return _own()


def _runner_peak() -> tuple:
    """Intention (BUILD_LOG 2885, Muse 3579): the runner's highest commit so far (Windows peak_pagefile, which never
    falls) and the UTC time it was read; (None, time) where the system does not say it."""
    from warp2.room.inline import _own_and_peak
    return _own_and_peak()[1], time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def runner_peaks(before: tuple, after: tuple | None = None) -> dict:
    """Intention (BUILD_LOG 2885, Muse 3579): the runner's lifetime peak read right before its child starts and right
    after it ends, with both read times, beside the child's own peak on the same line. The peak never falls, so a
    higher after-read means the runner set a new high while the child ran (the bar: under 1 GB kept, Muse 3577).
    An unread peak is said as None, never as a size."""
    after = _runner_peak() if after is None else after
    mb = [round(value / 2**20) if value else None for value in (before[0], after[0])]
    rose = None if None in mb else mb[1] - mb[0]
    return {"runner_peak_before_mb": mb[0], "runner_peak_before_at": before[1],
            "runner_peak_after_mb": mb[1], "runner_peak_after_at": after[1], "runner_peak_rose_mb": rose}


def runner_bytes(before: int, after: int | None = None) -> dict:
    """Intention (BUILD_LOG 2859, Codex 850): a step run in a child says the RUNNER's private bytes before and after
    it, beside "isolated", so one record shows whether moving a step to a child kept its growth out of the runner.
    Nought (unread) is said as None, never as a size."""
    after = _runner_now() if after is None else after
    return {"runner_before_mb": round(before / 2**20) if before else None,
            "runner_after_mb": round(after / 2**20) if after else None}


def loaded_block(result) -> dict:
    """Intention (BUILD_LOG 2888, Muse 3588): the child's "loaded" receipt, with the runner's own receipt writer
    (this module and loaded_code.py) hashed as the runner has it loaded - so a changed writer cannot silently change
    what "loaded" means. A child that sent none (it died before its step ran) says so."""
    from warp2.record import loaded_code
    got = result[3] if result and len(result) > 3 and isinstance(result[3], dict) else {"unread": "the child sent none"}
    got = dict(got)
    try:
        got["writer"] = [module_digest(sys.modules[__name__]), module_digest(loaded_code)]
    except Exception as exc:
        got["writer"] = {"unread": repr(exc)}
    return got


def judged_alone(memory: dict, before: dict, after: dict | None = None) -> dict:
    """Intention (BUILD_LOG 2886, Muse 3582): the rise in the runner's lifetime peak is judged against the bar only
    when no other step ran in the runner while the child ran. "steps_beside" counts the steps in flight on other threads
    when the child started plus every step begun until it ended (the child's own thread waits on it meanwhile). The raw
    rise is always kept; a child with steps beside it is set aside with the reason, never passed or failed, and an
    unread peak is said unread. Work outside a step (the beat threads) is not counted - that limit is the check."""
    after = steps_now() if after is None else after
    beside = int(before["others_in_flight"]) + max(0, int(after["begun"]) - int(before["begun"]))
    if memory.get("runner_peak_rose_mb") is None:
        judged = "unread: a runner peak could not be read"
    elif beside:
        judged = f"set aside: {beside} other step(s) ran in the runner while the child ran"
    elif memory["runner_peak_rose_mb"] > 0:
        # Intention (Muse 3586, BUILD_LOG 2888): the tripwire on the written limit - work outside a step (a beat
        # thread, the result being taken back) could have set this; until its cause is named it is not passed.
        judged = (f"set aside: rose {memory['runner_peak_rose_mb']} MB with no step beside it, cause unnamed "
                  f"(child peak {memory.get('peak_mb')} MB)")
    else:
        judged = "alone"
    return {"steps_beside": beside, "runner_peak_judged": judged}
