# WARP2/warp2/record/tests/test_slow_is_not_frozen.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/record/tests/test_slow_is_not_frozen.py
#  Used by   : pytest.
#  Uses      : warp2/record/working.py, run_tests.py (Watch),
#              warp2/control/commands.py (StillFor, CommandLane, Commands).
#  Description:
#    A thing that is working is left to it however long it takes; a thing
#    that is frozen is ended. A tree that used more processor than the usual
#    process on the machine is working, and one that only polls like the
#    waiting crowd is not - nor, on an empty machine, one that did less than
#    the watcher itself; a real busy child reads as working and a real
#    sleeping one does not. A quiet test that works is not cut off and a
#    quiet test that does nothing is, as frozen. A command sent to run while
#    it works outlives its seconds while it works and is ended once still for
#    them; one sent without the mark is ended at its seconds as before.
#  User intention (Andrew, 2026-11-09 22:41): "make the time constraints more
#    adaptive and have it do checks for freezes. We should allow for long
#    times for things ... the warp seed is worth it." (BUILD_LOG 1489.)
# ============================================================================
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

from warp2.control.commands import CommandLane, Commands, StillFor
from warp2.record.working import Working, tree_of

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))


def _readings(*looks):
    """Intention: a machine that shows each given reading in turn."""
    left = list(looks)
    return lambda: left.pop(0)


def test_a_tree_that_did_more_than_the_usual_process_is_working():
    """Intention: child 20 of 10 used 30 s, the crowd a mean of 1 s: working; then 0.01 s against 1 s: not."""
    crowd = {p: (1, 0.0) for p in range(100, 110)}
    first = {10: (1, 5.0), 20: (10, 0.0), 99: (1, 0.0), **crowd}
    busy = {10: (1, 5.0), 20: (10, 30.0), 99: (1, 0.5), **{p: (1, 1.0) for p in crowd}}
    polls = {10: (1, 5.0), 20: (10, 30.01), 99: (1, 1.0), **{p: (1, 2.0) for p in crowd}}
    work = Working(10, read=_readings(first, busy, polls), me=99)
    assert tree_of(10, first) == {10, 20}
    assert work.moved() and work.used == 30.0 and work.usual == 1.0
    assert not work.moved() and round(work.used, 2) == 0.01


def test_on_an_empty_machine_a_wait_that_only_polls_is_not_working():
    """Intention: nothing else runs (the crowd used nothing); the tree polled for 0.05 s while the watcher, which
    only waits and looks, used 0.4 s: not working. A tree that used 20 s is."""
    first = {10: (1, 0.0), 99: (1, 0.0), 50: (1, 0.0)}
    polls = {10: (1, 0.05), 99: (1, 0.4), 50: (1, 0.0)}
    works = {10: (1, 20.05), 99: (1, 0.8), 50: (1, 0.0)}
    work = Working(10, read=_readings(first, polls, works), me=99)
    assert not work.moved() and work.usual == 0.0 and round(work.mine, 2) == 0.4
    assert work.moved() and work.used == 20.0


def test_a_real_busy_child_is_working_and_a_real_sleeping_one_is_not():
    """Intention: on this machine - a child that counts is working; a child that sleeps is not."""
    busy = subprocess.Popen([sys.executable, "-c", "import time\nend=time.time()+20\nwhile time.time()<end: pass"])
    asleep = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(20)"])
    try:
        time.sleep(1.0)
        a, b = Working(busy.pid), Working(asleep.pid)
        time.sleep(2.0)
        assert a.moved() and a.used > 0.5
        assert not b.moved()
    finally:
        busy.kill(); asleep.kill()
    print(f"\n  [OK] the busy child used {a.used:.1f} s of processor in 2 s; the usual process used {a.usual:.3f} s; "
          f"the sleeping child used {b.used:.3f} s")


class _Child:
    """A stand-in pytest: a pid, and whether it was ended."""
    pid = 4242

    def __init__(self):
        self.killed = False

    def kill(self):
        self.killed = True


class _Work:
    """A stand-in reader of work: says what it is told to."""

    def __init__(self, pid, does=True):
        self.pid, self.does, self.used, self.usual = pid, does, 7.0, 0.1

    def moved(self):
        return self.does


def test_a_quiet_test_that_works_is_not_cut_off_and_one_that_does_nothing_is(monkeypatch):
    """Intention: 20 quiet minutes of work: never frozen. Then the work stops: frozen from then on, cut past the
    limit, and said to be frozen."""
    import run_tests
    clock = [1000.0]
    monkeypatch.setattr(run_tests.time, "monotonic", lambda: clock[0])
    said = []
    watch = run_tests.Watch(said.append, limit=600.0)
    watch.child = _Child()
    watch.working = _Work(4242, does=True)
    for _ in range(20):
        clock[0] += 60.0
        watch.look_for_work()
        assert watch.frozen_for() == 0.0 and "working: 7 s of processor" in watch.work_said
    watch.working.does = False
    for _ in range(11):
        clock[0] += 60.0
        watch.look_for_work()
    assert watch.frozen_for() == 660.0 and "no work seen for 11.0 min" in watch.work_said
    watch.cut_off(watch.frozen_for())
    assert watch.child.killed and "frozen 11.0 min (no words, no work)" in said[-1]


def test_a_quiet_test_that_never_stops_working_runs_out_of_its_set_amount_of_compute(monkeypatch):
    """Intention (BUILD_LOG 1490): limit 600 s on 2 processors is 1,200 processor seconds; a quiet test using 100 a
    minute has not spent it at 11 minutes and has at 12; words start the count again."""
    import run_tests
    from warp2.record import working
    monkeypatch.setattr(working.os, "cpu_count", lambda: 2)
    watch = run_tests.Watch(lambda line: None, limit=600.0)
    watch.child = _Child()
    watch.working = _Work(4242, does=True)
    watch.working.used = 100.0
    for _ in range(11):
        watch.look_for_work()
    assert not watch.spent_it()
    watch.look_for_work()
    assert watch.spent_it()
    watch.cut_off_spent()
    assert watch.child.killed and watch.cut
    watch.heard("test_x PASSED")
    assert watch.compute == 0.0 and not watch.spent_it()


class _Hands:
    """Which commands were ended."""

    def __init__(self):
        self.ended = []

    def alive(self, pid):
        return True

    def end(self, pid, force, tree):
        self.ended.append(pid)
        return "ended"


class _Running:
    """A stand-in child that never ends by itself."""
    pid = 77

    def poll(self):
        return None


def _lane(tmp_path, clock, works):
    """Intention: a lane on stand-ins whose commands do work while `works[0]` is true."""
    root = tmp_path
    (root / "state" / "control" / "commands").mkdir(parents=True)
    (root / "state" / "control" / "commands" / "callers.json").write_text(json.dumps(["Claude"]), encoding="utf-8")
    hands = _Hands()

    def popen(argv, **kwargs):
        return _Running()

    class Reader:
        def __init__(self, pid):
            self.pid = pid

        def moved(self):
            return works[0]

    lane = CommandLane(root, root / "state", hands=hands, popen=popen, clock=lambda: clock[0], stale=60.0,
                       still=StillFor(working=Reader))
    return lane, hands, Commands(root / "state")


def test_a_command_sent_to_run_while_it_works_outlives_its_seconds_and_ends_once_still(tmp_path):
    """Intention: 10 s asked; working for 100 s it is left; still for 10 s it is ended and says so."""
    clock, works = [1000.0], [True]
    lane, hands, commands = _lane(tmp_path, clock, works)
    cid = commands.send("Claude", "echo long work", seconds=10, while_working=True)
    lane.look()
    for _ in range(20):
        clock[0] += 5.0
        lane.look()
    assert hands.ended == [] and commands.result(cid) is None
    works[0] = False
    clock[0] += 5.0
    lane.look()
    assert hands.ended == []
    clock[0] += 5.0
    lane.look()
    assert hands.ended == [77]
    assert commands.result(cid)["outcome"] == "ended: still for 10 s (no words, no work)"


def test_a_marked_command_that_never_stops_working_runs_out_of_its_set_amount_of_compute(tmp_path, monkeypatch):
    """Intention (BUILD_LOG 1490): 10 s asked on 2 processors is 20 processor seconds past its seconds."""
    from warp2.record import working
    monkeypatch.setattr(working.os, "cpu_count", lambda: 2)
    clock, works = [1000.0], [True]
    lane, hands, commands = _lane(tmp_path, clock, works)
    cid = commands.send("Claude", "echo a loop", seconds=10, while_working=True)
    lane.look()
    clock[0] += 11.0
    lane.look()
    lane.still.readers[cid].total = 19.0
    clock[0] += 5.0
    lane.look()
    assert hands.ended == []
    lane.still.readers[cid].total = 20.0
    clock[0] += 5.0
    lane.look()
    assert hands.ended == [77]
    assert commands.result(cid)["outcome"] == "ended: used its set amount of compute (20 of 20 processor seconds)"


def test_a_command_without_the_mark_is_ended_at_its_seconds_as_before(tmp_path):
    """Intention: the sender's bound is kept."""
    clock, works = [1000.0], [True]
    lane, hands, commands = _lane(tmp_path, clock, works)
    cid = commands.send("Claude", "echo bounded", seconds=10)
    lane.look()
    clock[0] += 11.0
    lane.look()
    assert hands.ended == [77] and commands.result(cid)["outcome"] == "ended at its deadline"
