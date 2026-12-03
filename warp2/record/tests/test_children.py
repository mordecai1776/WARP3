# WARP3/warp2/record/tests/test_children.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/tests/test_children.py
#  Used by   : pytest.
#  Uses      : warp2/record/children.py, warp2/record/stop.py.
#  Description:
#    The one thing this file exists for, tested: a command that started other
#    processes is killed WITH them, so ALL_STOP reaches the deepest thing
#    running rather than the shallowest.
#  User intention (Andrew):
#    "Stop is a kill switch, never a cooperative flag." WARP killed root
#    processes, left what they had launched alive, and ALL_STOP looked broken
#    to the person who pressed it.
# ============================================================================
from __future__ import annotations

import os
import sys
import time

import pytest

from warp2.record import children
from warp2.record.children import run_watched
from warp2.record.stop import Stop

# A command that starts a grandchild, prints its pid, and then waits. The
# grandchild outlives its parent unless the whole group is killed.
SPAWNER = (
    "import subprocess, sys, time\n"
    "kid = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])\n"
    "print(kid.pid, flush=True)\n"
    "time.sleep(60)\n"
)


def _alive(pid: int) -> bool:
    if children.WINDOWS:
        return False
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def test_a_command_that_finishes_says_what_it_said():
    done = run_watched([sys.executable, "-c", "print('hello')"], 10)
    assert done["how"] == children.FINISHED
    assert done["code"] == 0
    assert "hello" in done["said"]


def test_four_endings_not_two():
    """Intention: finished, out of time, halted, and could not be started are
    four different facts. A runner that folds them into "no output" tells the
    scoreboard, the gate and the person the same wrong thing three times."""
    assert run_watched([sys.executable, "-c", "import time; time.sleep(30)"],
                       1.0)["how"] == children.TIMED_OUT
    assert run_watched(["a-command-that-is-not-here"], 5)["how"] == children.UNREACHABLE
    assert run_watched([sys.executable, "-c", "raise SystemExit(3)"],
                       10)["code"] == 3


def test_all_stop_reaches_a_command_while_it_is_running(tmp_path, monkeypatch):
    monkeypatch.setenv("WARP3_RUNTIME_DIR", str(tmp_path / "runtime"))
    stop = Stop(mirror=tmp_path / "stop.flag")
    stop.raise_stop("a person said so")
    try:
        halted = run_watched([sys.executable, "-c", "import time; time.sleep(30)"],
                             30.0, stop=stop)
        assert halted["how"] == children.HALTED
        assert "ALL_STOP" in halted["said"]
        assert halted["seconds"] < 5
    finally:
        stop.clear()


@pytest.mark.skipif(children.WINDOWS, reason="pid checks here are posix-shaped")
def test_what_it_started_is_killed_with_it(tmp_path, monkeypatch):
    """THE DEFECT WARP MEASURED, CLOSED.

    Intention: terminating only the root process left what it had launched
    running, so ALL_STOP appeared not to work. The command below starts a
    grandchild that would live for a minute; after the timeout, neither is
    alive.
    """
    monkeypatch.setenv("WARP3_RUNTIME_DIR", str(tmp_path / "runtime"))
    result = run_watched([sys.executable, "-c", SPAWNER], 1.5)
    assert result["how"] == children.TIMED_OUT
    grandchild = int(result["said"].strip().splitlines()[0])
    # Give the group kill a moment to be reaped, then insist it is gone.
    for _ in range(50):
        if not _alive(grandchild):
            break
        time.sleep(0.1)
    assert not _alive(grandchild), "the grandchild outlived the kill"


def test_what_it_managed_to_say_is_kept_even_when_it_is_killed():
    """Intention: a command killed halfway has usually said the most useful
    part already, and throwing that away because it did not finish is throwing
    away the reason it did not."""
    result = run_watched(
        [sys.executable, "-c",
         "print('the useful part', flush=True)\nimport time; time.sleep(30)"], 1.0)
    assert result["how"] == children.TIMED_OUT
    assert "the useful part" in result["said"]


def test_a_command_can_be_given_something_to_read():
    result = run_watched(
        [sys.executable, "-c", "import sys; sys.stdout.write(sys.stdin.read().upper())"],
        10, text="quiet")
    assert result["said"].strip() == "QUIET"


def test_a_command_can_be_given_unicode_to_read():
    result = run_watched(
        [sys.executable, "-c",
         "import sys\n"
         "try:\n"
         "    sys.stdin.reconfigure(encoding='utf-8', errors='replace')\n"
         "    sys.stdout.reconfigure(encoding='utf-8', errors='replace')\n"
         "except Exception:\n"
         "    pass\n"
         "sys.stdout.write(sys.stdin.read().upper())\n"],
        10, text="quiet \u2192 arrow \u2014 emdash")
    assert result["how"] == children.FINISHED
    assert "\u2192" in result["said"]
    assert "\u2014" in result["said"]


def test_a_command_that_says_a_great_deal_does_not_deadlock():
    """THE BUG THAT LOOKED LIKE A HANG.

    Intention: a pipe holds about 64 KB. A command that writes more than that
    blocks forever waiting for somebody to read it — and the watcher only reads
    at the end, so the two deadlock and the deadline never fires. The output
    goes to a temporary file instead, which has no such limit and needs no
    second thread to drain it. Found when a test asked for 100,000 characters
    and the suite stopped.
    """
    result = run_watched(
        [sys.executable, "-c", "import sys; sys.stdout.write('x' * 500000)"], 20)
    assert result["how"] == children.FINISHED
    assert len(result["said"]) == 500000


def test_a_command_given_a_great_deal_to_read_does_not_deadlock():
    """THE SAME BUG, IN THE OTHER DIRECTION — AND THIS ONE STOPPED THE MACHINE.

    Intention: the test above fixed the OUTPUT pipe and the input stayed a pipe
    that the parent wrote to BEFORE the watcher started. A prompt larger than
    the buffer blocks the parent inside `stdin.write`, where there is no
    deadline, no ALL_STOP and no journal entry.

    MEASURED on Andrew's tree 2026-09-11: `build_context` handed the worker
    101,975 bytes, the run wrote `build_context` at 16:54:01 and never wrote
    another line — no `do_work`, no seal, no stop, 65 minutes of silence. The
    child here never reads its input and never exits, which is the shape of an
    inference process that loads its weights before it reads the prompt. With
    the old code this call does not return at all.
    """
    started = time.monotonic()
    result = run_watched(
        [sys.executable, "-c", "import time; time.sleep(30)"], 3.0,
        text="x" * 101_975)
    assert result["how"] == children.TIMED_OUT
    assert time.monotonic() - started < 20, "the deadline never got to fire"


def test_what_it_was_given_to_read_is_still_exactly_what_it_reads():
    """Intention: the cure must not change what the child receives. A file and
    a pipe deliver the same bytes; only who waits is different."""
    result = run_watched(
        [sys.executable, "-c",
         "import sys; data = sys.stdin.read(); sys.stdout.write(str(len(data)))"],
        20, text="y" * 200_000)
    assert result["how"] == children.FINISHED
    assert result["said"].strip() == "200000"


def test_a_child_that_keeps_talking_is_not_cut_off():
    """TRAINING IS THE LONGEST THING THIS MACHINE DOES.

    Intention: a wall-clock deadline cannot tell a child working hard from one
    that is stuck, so it gets set for the worst case and then cuts off the
    honest case. On 2026-09-11 that killed a training run at exactly 602 s with
    a complete 76-example dataset and nothing promoted — and it would have done
    it again every twenty passes for ever.

    Bounding SILENCE cannot do that: a child still producing output is alive,
    however long it takes.
    """
    said_for = 6.0
    result = run_watched(
        [sys.executable, "-c",
         "import sys, time\n"
         "end = time.time() + 6.0\n"
         "while time.time() < end:\n"
         "    sys.stdout.write('WARP3_TRAIN_STEP\\n'); sys.stdout.flush()\n"
         "    time.sleep(0.2)\n"],
        20, quiet_seconds=2.0)
    assert result["how"] == children.FINISHED, result["said"][-200:]
    assert result["seconds"] >= said_for - 1


def test_a_child_that_goes_quiet_is_ended_and_the_silence_is_named():
    """Intention: the other half. A trainer that has printed nothing for longer
    than the bound is stuck, whatever the total elapsed time says — and the
    refusal has to name the silence, not a total, or the next person reads it
    as "it needed more time" and widens the wrong number."""
    started = time.monotonic()
    result = run_watched(
        [sys.executable, "-c",
         "import sys, time\n"
         "sys.stdout.write('WARP3_TRAIN_BEGIN\\n'); sys.stdout.flush()\n"
         "time.sleep(60)\n"],
        600, quiet_seconds=2.0)
    assert result["how"] == children.TIMED_OUT
    assert "said nothing for" in result["said"]
    assert time.monotonic() - started < 30, "the silence bound never fired"


def test_bounding_silence_is_off_unless_it_is_asked_for():
    """Intention: every other caller in the tree passes no quiet bound and must
    behave exactly as it did — the total is still the total."""
    started = time.monotonic()
    result = run_watched([sys.executable, "-c", "import time; time.sleep(30)"], 2.0)
    assert result["how"] == children.TIMED_OUT
    assert "did not finish inside" in result["said"]
    assert time.monotonic() - started < 20


def test_a_child_never_outlives_the_parent(tmp_path, monkeypatch):
    """THE ONE ANDREW HIT ON 2026-09-12.

    Intention: there was no `finally` around the wait loop at all, and the
    child is deliberately put in its OWN process group — on Windows that means
    it does not even receive the console's Ctrl+C. So killing the warp
    mid-training left a fine-tune running with nobody watching it. Whatever
    takes the parent out of the loop, the child is ended on the way past.
    """
    import warp2.record.children as children

    ended = []
    monkeypatch.setattr(children, "_end", lambda proc: ended.append(proc.pid))

    real_watch = children._watch

    def interrupted(*args, **kwargs):
        raise KeyboardInterrupt("a person pressed ctrl-c")

    monkeypatch.setattr(children, "_watch", interrupted)
    try:
        children.run_watched([sys.executable, "-c", "import time; time.sleep(30)"], 30.0)
    except KeyboardInterrupt:
        pass
    else:
        raise AssertionError("the interrupt must still reach the caller")
    assert ended, "the child was left running"
    monkeypatch.setattr(children, "_watch", real_watch)


def test_a_running_child_is_on_the_register(tmp_path, monkeypatch):
    """Intention: MEASURED ON THE LIVE TREE — `Processes().register` was called
    nowhere, so the register ALL_STOP kills from was always empty and
    `stop_all()` always reported "nothing was registered as running". A kill
    switch that cannot reach a running child is not one."""
    import warp2.record.children as children
    from warp2.record.processes import Processes

    monkeypatch.setenv("WARP3_RUNTIME_DIR", str(tmp_path))
    seen = {}

    class Board:
        def register(self, role, pid):
            seen["role"], seen["pid"] = role, pid

        def unregister(self, pid):
            seen["gone"] = pid

    monkeypatch.setattr(children, "_board", lambda: Board())
    done = children.run_watched([sys.executable, "-c", "print('hi')"], 20.0)
    assert done["how"] == children.FINISHED
    assert seen["role"] == "child:python" or seen["role"].startswith("child:")
    assert seen["gone"] == seen["pid"], "it must come off the register when it ends"


def test_the_register_never_stops_a_child_running(tmp_path, monkeypatch):
    """Intention: a bookkeeper must never be the thing that stops work. If the
    register will not open or will not write, the child runs anyway — which is
    exactly where this tree already was."""
    import warp2.record.children as children

    class Broken:
        def register(self, role, pid):
            raise OSError("the register is unreadable")

        def unregister(self, pid):
            raise OSError("still unreadable")

    monkeypatch.setattr(children, "_board", lambda: Broken())
    done = children.run_watched([sys.executable, "-c", "print('hi')"], 20.0)
    assert done["how"] == children.FINISHED
    assert "hi" in done["said"]


def test_a_child_is_named_by_what_it_runs():
    """Intention: a person reading the cockpit needs to know WHICH child, and
    "python.exe" is every one of them."""
    from warp2.record.children import _role
    assert _role(["python", "-m", "warp2.train.finetune", "x"]) == "child:warp2.train.finetune"
    assert _role(["/usr/bin/python3", "-I", "runner.py"]) == "child:python3"
    assert _role([]) == "child:unknown"
