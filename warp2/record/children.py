# WARP2/warp2/record/children.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/record/children.py
#  Used by   : warp2/gate/proof.py (running a test), warp2/models/backends.py
#              (running a model), warp2/record/writes.py (the survival import).
#  Uses      : warp2/record/quiet.py (no console window, 2026-10-08),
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
GRACE_SECONDS = fraction("WARP2_CHILD_GRACE_SECONDS", 3.0, minimum=0.1)

# How often the watcher looks. Derived from the deadline rather than fixed, so
# a two-second command is watched closely and an hour-long one is not woken a
# thousand times for nothing.
MIN_INTERVAL = fraction("WARP2_CHILD_MIN_INTERVAL", 0.02, minimum=0.001)

FINISHED = "finished"
TIMED_OUT = "timed_out"
HALTED = "halted"
UNREACHABLE = "unreachable"

WINDOWS = sys.platform.startswith("win")


def run_watched(command, seconds: float, stop: Stop | None = None,
                cwd: str = "", env: dict | None = None, text: str = "",
                quiet_seconds: float = 0.0,
                meaningful_quiet_seconds: float = 0.0) -> dict:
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
    board = _board()
    if board is not None:
        try:
            board.register(_role(command), proc.pid)
        except Exception:
            board = None
    interval = min(0.5, max(float(MIN_INTERVAL), float(seconds) / 200.0))
    # Intention: WHEN IT LAST SAID ANYTHING, measured from the file the child
    # writes into rather than from a pipe nobody is draining. `fstat` on the
    # descriptor sees what the child has written; the parent's own read
    # position does not move and cannot be used.
    spoke_at, spoken = time.monotonic(), 0
    try:
        return _watch(proc, sink, stop, started, seconds, quiet_seconds,
                      meaningful_quiet_seconds, interval, spoke_at, spoken)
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
        if board is not None:
            try:
                board.unregister(proc.pid)
            except Exception as exc:
                noted("warp2/record/children.py:run_watched", exc)


def _watch(proc, sink, stop, started, seconds, quiet_seconds,
           meaningful_quiet_seconds, interval,
           spoke_at, spoken) -> dict:
    """Wait for the child, and say how it ended.

    Intention: lifted out whole so the waiting has one exit and the caller can
    wrap it. Nothing here changed.
    """
    meaningful_at = started
    meaningful_seen = 0
    while True:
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
            if quiet >= float(quiet_seconds):
                _end(proc)
                said = _drain(sink)
                return {"how": TIMED_OUT, "code": None,
                        "said": said + (f"\nit said nothing for {quiet:.1f}s "
                                        f"(silence is bounded at {float(quiet_seconds):.1f}s) "
                                        f"after running {elapsed:.1f}s"),
                        "seconds": round(elapsed, 3)}
        if elapsed >= float(seconds):
            _end(proc)
            said = _drain(sink)
            return {"how": TIMED_OUT, "code": None,
                    "said": said + f"\nit did not finish inside {float(seconds):.1f}s",
                    "seconds": round(elapsed, 3)}
        time.sleep(interval)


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
