# WARP3/warp2/record/children.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/children.py
#  Used by   : warp2/gate/proof.py (running a test), warp2/models/backends.py
#              (running a model), warp2/record/writes.py (the survival import).
#  Uses      : warp2/record/quiet.py (no console window, 2026-10-08),
#              warp2/room/{mine,moving}.py (the child's room - BUILD_LOG 1483;
#              its fence moved as it runs - BUILD_LOG 1487),
#              warp2/record/working.py (a child run while it works is read
#              for work at its bounds - BUILD_LOG 1490),
#               warp2/record/stop.py, warp2/settings.py; stdlib os, signal,
#              subprocess, sys, time.
#  Description:
#    Running an outside command so that it can actually be stopped — in its own
#    process group, watched against a deadline and against ALL_STOP, and killed
#    with everything it started.
#  User intention (Andrew):
#    "Stop is a kill switch, never a cooperative flag." WARP measured the exact
#    failure this closes: terminating only the root process left what it had
#    launched alive, and ALL_STOP appeared not to work.
#    2026-11-09 18:49: "use only internal models ... better control of the ram
#    use" - each child is handed the room there is and, on Windows, fenced to
#    it (BUILD_LOG 1483).
#    2026-11-09 22:41: "make the time constraints more adaptive and have it do
#    checks for freezes. We should allow for long times"; 22:49: "can we put
#    something like this everywhere" - the WARP's own long work is ended when
#    it is still, not when it is slow (BUILD_LOG 1490).
# ============================================================================
from __future__ import annotations

import os
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from warp2.record.stop import Stop
from warp2.settings import fraction
from warp2.record.quiet import quiet
from warp2.record.swallowed import noted

# How long a command gets to close its own files after being asked to stop,
# before it is insisted upon. Ask, then insist: a body given no chance leaves
# torn state behind; a body given forever is not cancelled at all.
GRACE_SECONDS = fraction("WARP3_CHILD_GRACE_SECONDS", 3.0, minimum=0.1)

# How often the watcher looks. Derived from the deadline rather than fixed, so
# a two-second command is watched closely and an hour-long one is not woken a
# thousand times for nothing.
MIN_INTERVAL = fraction("WARP3_CHILD_MIN_INTERVAL", 0.02, minimum=0.001)

FINISHED = "finished"
TIMED_OUT = "timed_out"
HALTED = "halted"
UNREACHABLE = "unreachable"

WINDOWS = sys.platform.startswith("win")


def run_watched(command, seconds: float, stop: Stop | None = None,
                cwd: str = "", env: dict | None = None, text: str = "",
                quiet_seconds: float = 0.0,
                meaningful_quiet_seconds: float = 0.0,
                while_working: bool = False) -> dict:
    """Run a command that can be stopped, and say how it ended.

    Intention: FOUR ENDINGS, AND THE DIFFERENCE MATTERS TO EVERY CALLER. A
    command that finished, one that ran out of time, one that a person halted,
    and one that could not be started are four different facts — and a runner
    that folds them into "no output" tells the scoreboard, the gate and the
    person the same wrong thing three times.

    `quiet_seconds` bounds SILENCE instead of work. A wall-clock deadline
    cannot tell a child that is working hard from one that is stuck, so it has
    to be set for the worst case and then it cuts off the honest case — which
    is what killed training at exactly 600 s on 2026-09-11 with a complete
    dataset and nothing to show. A child that is still producing output is
    alive; one that has said nothing for this long is not, however little total
    time has passed. `seconds` remains the outer bound, because Andrew must be
    able to say "nothing runs longer than this" and have it be true. 0 keeps
    the old behaviour exactly, so every other caller is unchanged.

    `while_working` (Andrew, 2026-11-09 22:41: "make the time constraints more
    adaptive and have it do checks for freezes. We should allow for long
    times"; 22:49: "can we put something like this everywhere"; BUILD_LOG
    1490) is for the WARP's own long work - a training round, the check of a
    trained model. A child that reaches either bound is then read for work
    (warp2/record/working.py) and is ended only once it has been still - no
    words, no work - for that bound, or has used its set amount of compute
    (22:53: "All work on the warp should use a set amount of compute"): its
    seconds on every processor of this machine. Code a model wrote is never
    run this way: it keeps its time limit.
    """
    stop = stop if stop is not None else Stop()
    started = time.monotonic()
    # Intention: OUTPUT GOES TO A FILE, NOT A PIPE, AND THIS IS NOT A DETAIL.
    # A pipe holds about 64 KB; a command that writes more than that blocks
    # forever waiting for somebody to read it, and the watcher below is in a
    # poll loop that only reads at the end — so the two deadlock and the
    # deadline never fires. Found by a test that asked a command to print
    # 100,000 characters. A temporary file has no such limit and needs no
    # second thread to drain it.
    sink = tempfile.TemporaryFile(mode="w+", encoding="utf-8", errors="replace")
    # Intention: AND THE INPUT IS A FILE FOR THE SAME REASON, IN THE OTHER
    # DIRECTION. The note above says a pipe holds about 64 KB and that a
    # command writing more than that blocks for ever — and then the input was
    # handed over as a pipe and written to BEFORE the watcher below starts. A
    # prompt larger than the buffer blocks the PARENT inside `stdin.write`,
    # where there is no deadline, no ALL_STOP and no journal entry: the whole
    # machine stops with nothing anywhere saying so.
    #
    # MEASURED on Andrew's tree 2026-09-11: `build_context` handed the worker
    # 101,975 bytes, the run wrote `build_context` at 16:54:01 and never wrote
    # another line. A real file has no buffer to fill, so the child reads at
    # its own pace and the parent is never the one that waits.
    # Intention (BUILD_LOG 1483): THE CHILD IS GIVEN THE ROOM THERE IS, AND HELD TO IT. A model answering in its own
    # child loads to fit that room (warp2/room/split_load.py), and on Windows the child is fenced to it
    # (warp2/room/fence.py), so a model cannot take the machine. With no room measured, nothing changes.
    from warp2.room.mine import ROOM_ENV, my_room
    room = my_room()
    if room > 0:
        env = dict(env if env is not None else os.environ, **{ROOM_ENV: str(int(room))})
    feed = None
    if text:
        feed = tempfile.TemporaryFile(mode="w+", encoding="utf-8", errors="replace")
        feed.write(str(text))
        feed.seek(0)
    try:
        proc = subprocess.Popen(
            [str(part) for part in command],
            cwd=cwd or None, env=env,
            stdin=feed if feed is not None else subprocess.DEVNULL,
            stdout=sink, stderr=subprocess.STDOUT, text=True,
            encoding="utf-8", errors="replace",
            # Intention: ITS OWN GROUP, SO IT CAN BE KILLED WITH EVERYTHING IT
            # STARTED. This is the whole reason this file exists. WARP killed
            # root processes and left what they had launched running, and
            # ALL_STOP looked broken to the person who pressed it.
            **_own_group())
    except OSError as exc:
        sink.close()
        if feed is not None:
            feed.close()
        return {"how": UNREACHABLE, "code": None, "said": f"{type(exc).__name__}: {exc}",
                "seconds": 0.0}

    # Intention (BUILD_LOG 1487): the fence moves with the machine while the child runs (warp2/room/moving.py) - a
    # command fenced once to 3 GB hit MemoryError in its tests while 8 GB stood free (measured 2026-11-09 21:42).
    from warp2.room.moving import MovingFence
    fenced = MovingFence(proc.pid, room) if room > 0 else None
    # Intention: the parent is finished with the input the moment the child has
    # it. Closing here rather than in a `finally` far below keeps the handle's
    # life the same length as the thing that needs it.
    if feed is not None:
        feed.close()

    # Intention: ON THE REGISTER WHILE IT RUNS. MEASURED ON THE LIVE TREE
    # 2026-09-12: `Processes().register` is called NOWHERE in this tree, so the
    # register ALL_STOP kills from is always empty and `stop_all()` has always
    # reported "nothing was registered as running" — a kill switch that kills
    # nothing. Andrew's own rule for it is "Stop is a kill switch, never a
    # cooperative flag", and until this line the only thing that could end a
    # child was the loop below noticing the flag itself. It is also what the
    # cockpit's worker list reads, which is why that list is always empty.
    # Intention (BUILD_LOG 2843): REGISTERED BESIDE THE WATCH, NOT BEFORE IT. Measured 2026-12-09 on Andrew's machine:
    # register took 3.77 s (it asks Windows when the process started), and the watch below only began after it - so
    # a child quiet for 2.5 s was never seen to be quiet, and a silence bound shorter than the register's own time
    # could never fire. The register runs on its own thread; the watch starts the moment the child does.
    registering = Registering(_board(), _role(command), proc.pid)
    interval = min(0.5, max(float(MIN_INTERVAL), float(seconds) / 200.0))
    # Intention: WHEN IT LAST SAID ANYTHING, measured from the file the child
    # writes into rather than from a pipe nobody is draining. `fstat` on the
    # descriptor sees what the child has written; the parent's own read
    # position does not move and cannot be used.
    spoke_at, spoken = time.monotonic(), 0
    try:
        return _watch(proc, sink, stop, started, seconds, quiet_seconds,
                      meaningful_quiet_seconds, interval, spoke_at, spoken, fenced,
                      StillChild(proc.pid, started) if while_working else None)
    except BaseException:
        # Intention: THE PARENT GOING AWAY MUST NOT LEAVE THE CHILD RUNNING.
        # There was no `finally` here at all, and the child is deliberately put
        # in its OWN process group — on Windows that means it does not even
        # receive the console's Ctrl+C. So stopping the warp mid-training left
        # a 1.7B fine-tune running with nobody watching it and nothing able to
        # find it. Andrew killed a run exactly this way on 2026-09-12.
        _end(proc)
        # Intention: AND THE OUTPUT FILE IS CLOSED. Every ordinary ending goes
        # out through `_drain`, which closes it — this path does not, so an
        # interrupted parent left the temp file open. One handle per
        # interrupted child is small and it is still a leak, and this is the
        # path taken by the thing a person does most: pressing Ctrl+C.
        _drain(sink)
        raise
    finally:
        if fenced is not None:
            fenced.close()
        registering.done()


class Registering:
    """A child put on the process register on a thread of its own, and taken off when it has ended."""

    def __init__(self, board, role: str, pid: int) -> None:
        """Intention: the register (None when it cannot be reached), started at once on its own thread."""
        import threading
        self.board, self.pid, self.ok = board, int(pid), False
        self.thread = None
        if board is not None:
            self.thread = threading.Thread(target=self._register, args=(str(role),), daemon=True)
            self.thread.start()

    def _register(self, role: str) -> None:
        """Intention: the child registered; a register that will not take it leaves the run unregistered, as before."""
        try:
            self.board.register(role, self.pid)
            self.ok = True
        except Exception as exc:  # fault: ok a bookkeeper must never be the thing that stops a child (see _board)
            noted("warp2/record/children.py:Registering", exc)

    def done(self) -> None:
        """Intention: the registering finished, then the child taken off the register if it was put on it."""
        if self.thread is not None:
            self.thread.join()
        if self.ok:
            try:
                self.board.unregister(self.pid)
            except Exception as exc:
                noted("warp2/record/children.py:run_watched", exc)


class StillChild:
    """How long a child that runs while it works has been still, read only once a bound is reached."""

    def __init__(self, pid: int, started: float, last_work=None, clock=time.monotonic) -> None:
        """Intention: the child, when it started, and what reads its work (a test hands in its own)."""
        self.pid, self.clock = int(pid), clock
        self.make = last_work
        self.work = None
        self.words_at = started

    def still(self, words_at: float) -> float:
        """Intention: seconds with neither words nor work. The first asking starts the reading (nothing is read
        before a bound is reached, so a child that ends in time costs nothing) and counts as no stillness."""
        self.words_at = max(self.words_at, float(words_at))
        if self.work is None:
            make = self.make
            if make is None:
                from warp2.record.working import LastWork as make
            self.work = make(self.pid)
            return 0.0
        return self.work.still_for(self.words_at)

    def spent(self) -> float:
        """Intention (BUILD_LOG 1490): the processor seconds the child and all it started were seen to use."""
        return self.work.spent() if self.work is not None else 0.0


def _watch(proc, sink, stop, started, seconds, quiet_seconds,
           meaningful_quiet_seconds, interval,
           spoke_at, spoken, fenced=None, still=None) -> dict:
    """Wait for the child, and say how it ended.

    Intention: lifted out whole so the waiting has one exit and the caller can
    wrap it. Nothing here changed. (BUILD_LOG 1487: on every wake the child's
    fence is looked at, and moved when a move is due.)
    """
    meaningful_at = started
    meaningful_seen = 0
    while True:
        if fenced is not None:
            fenced.look()
        code = proc.poll()
        if code is not None:
            return {"how": FINISHED, "code": code, "said": _drain(sink),
                    "seconds": round(time.monotonic() - started, 3)}
        elapsed = time.monotonic() - started
        if stop.raised():
            _end(proc)
            said = _drain(sink)
            return {"how": HALTED, "code": None,
                    "said": said + "\nALL_STOP was raised while it ran",
                    "seconds": round(elapsed, 3)}
        if quiet_seconds:
            try:
                grown = os.fstat(sink.fileno()).st_size
            except OSError:
                grown = spoken
            if grown != spoken:
                spoken, spoke_at = grown, time.monotonic()
            if meaningful_quiet_seconds:
                try:
                    sink.flush()
                    sink.seek(0)
                    text = sink.read()
                    sink.seek(0, 2)
                    meaningful = "\n".join(line for line in text.splitlines()
                                             if line.strip() not in ("", "."))
                    if len(meaningful) != meaningful_seen:
                        meaningful_seen = len(meaningful)
                        meaningful_at = time.monotonic()
                except (OSError, ValueError):
                    pass
                if time.monotonic() - meaningful_at >= float(meaningful_quiet_seconds):
                    _end(proc)
                    said = _drain(sink)
                    return {"how": TIMED_OUT, "code": None,
                            "said": said + (f"\nno meaningful output for {time.monotonic() - meaningful_at:.1f}s"
                                             " (heartbeat-only output)"),
                            "seconds": round(time.monotonic() - started, 3)}
            quiet = time.monotonic() - spoke_at
            if quiet >= float(quiet_seconds) and (still is None or still.still(spoke_at) >= float(quiet_seconds)):
                _end(proc)
                said = _drain(sink)
                return {"how": TIMED_OUT, "code": None,
                        "said": said + (f"\nit said nothing for {quiet:.1f}s "
                                        f"(silence is bounded at {float(quiet_seconds):.1f}s) "
                                        f"after running {elapsed:.1f}s"),
                        "seconds": round(elapsed, 3)}
        if elapsed >= float(seconds) and still is not None:
            # Intention (BUILD_LOG 1490): SLOW IS NOT FROZEN. Past its seconds the WARP's own work is ended only
            # once it has been still for the bound that applies to stillness - its silence bound, else its seconds.
            bound = float(quiet_seconds or seconds)
            quiet_for = still.still(spoke_at)
            # Intention (Andrew, 2026-11-09 22:53: "All work on the warp should use a set amount of compute and be
            # built to do so"; BUILD_LOG 1490): AND IT HAS A SET AMOUNT OF COMPUTE - its seconds on every processor
            # of this machine. Work that is slow because the machine is busy still gets all of it; a thing stuck
            # in a loop, which never looks still, runs out of it.
            from warp2.record.working import compute_for
            if still.spent() >= compute_for(seconds):
                _end(proc)
                said = _drain(sink)
                return {"how": TIMED_OUT, "code": None,
                        "said": said + (f"\nit used its set amount of compute ({still.spent():.0f} of "
                                        f"{compute_for(seconds):.0f} processor seconds) after running {elapsed:.1f}s"),
                        "seconds": round(elapsed, 3)}
            if quiet_for >= bound:
                _end(proc)
                said = _drain(sink)
                return {"how": TIMED_OUT, "code": None,
                        "said": said + (f"\nit was still (no words, no work) for {quiet_for:.1f}s "
                                        f"after running {elapsed:.1f}s"),
                        "seconds": round(elapsed, 3)}
        elif elapsed >= float(seconds):
            _end(proc)
            said = _drain(sink)
            return {"how": TIMED_OUT, "code": None,
                    "said": said + f"\nit did not finish inside {float(seconds):.1f}s",
                    "seconds": round(elapsed, 3)}
        # Intention (2026-11-22, measured: 8.5 s of a 16 s settle_ready pass was this wait, six short gate looks
        # each ending just after a look and waited on until the next): the wait ends the moment the child does,
        # and otherwise lasts the same `interval` as before - the same looks between, none of the time after.
        try:
            proc.wait(timeout=interval)
        except subprocess.TimeoutExpired:  # fault: ok still running - the next look comes after the same interval
            pass


def _board():
    """The process register, or nothing if it cannot be reached.

    Intention: a bookkeeper must never be the thing that stops a child being
    launched. If the register will not open, the run goes ahead unregistered —
    which is exactly where this tree already was.
    """
    try:
        from warp2.record.processes import Processes
        return Processes()
    except Exception:
        return None


def _role(command) -> str:
    """What to call this child on the register.

    Intention: a person reading the cockpit needs to know WHICH child, and
    "python.exe" is every one of them. The module after `-m` is the answer for
    everything this tree launches — the trainer, the proof runner, the model
    backends — and the executable's own name is the fall-back.
    """
    parts = [str(one) for one in (command or ())]
    for at, part in enumerate(parts):
        if part == "-m" and at + 1 < len(parts):
            return "child:" + parts[at + 1]
    return "child:" + (Path(parts[0]).stem if parts else "unknown")


# Intention: one place the platform difference lives. On POSIX a new session
# gives the child its own process group; on Windows a new process group is the
# equivalent, and both are what make a group kill possible later.
def _own_group() -> dict:
    if WINDOWS:
        # Intention (2026-10-08): and no window of its own — a child of a
        # process with no console (the window, a watcher-started runner) got a
        # new console that flashed up and closed (warp2/record/quiet.py).
        from warp2.record.quiet import flags as no_window
        return {"creationflags": no_window(getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))}
    return {"start_new_session": True}


# Intention: ask the whole group, then insist on the whole group. Falling back
# to the single process is deliberate — a kill that reaches one thing is better
# than a kill that raises and reaches nothing.
def _end(proc):
    _signal_group(proc, gentle=True)
    _wait(proc, float(GRACE_SECONDS))
    if proc.poll() is None:
        _signal_group(proc, gentle=False)
        _wait(proc, float(GRACE_SECONDS))
    return proc


# Intention: the group first, the single process only as a fall-back. A kill
# that reaches one thing is better than a kill that raises and reaches nothing
# — but reaching one thing is the failure WARP measured, so it is never the
# first attempt.
def _signal_group(proc, gentle: bool) -> None:
    if WINDOWS:
        try:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                           capture_output=True, timeout=float(GRACE_SECONDS),
                           shell=False, **quiet())
            return
        except (OSError, subprocess.SubprocessError):
            pass
        _alone(proc, gentle)
        return
    try:
        os.killpg(os.getpgid(proc.pid),
                  signal.SIGTERM if gentle else signal.SIGKILL)
    except (OSError, ProcessLookupError):
        _alone(proc, gentle)


# Intention: the fall-back, named so a reader can see it is the lesser path.
def _alone(proc, gentle: bool) -> None:
    try:
        proc.terminate() if gentle else proc.kill()
    except OSError:
        pass


# Intention: waiting for a process that is already gone is not an error, and
# neither is one that outlasts the wait — the caller escalates either way.
def _wait(proc, seconds: float) -> None:
    try:
        proc.wait(timeout=seconds)
    except subprocess.TimeoutExpired:
        pass


# Intention: whatever it managed to say, however it ended. A command killed
# halfway through has usually said the most useful part already, and throwing
# that away because it did not finish is throwing away the reason it did not.
def _drain(sink) -> str:
    try:
        sink.seek(0)
        said = sink.read() or ""
    except (OSError, ValueError):
        said = ""
    finally:
        try:
            sink.close()
        except OSError:
            pass
    return said
