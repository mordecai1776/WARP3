# WARP3/warp2/record/tests/test_the_warps_own_work_runs_while_it_works.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/tests/test_the_warps_own_work_runs_while_it_works.py
#  Used by   : pytest.
#  Uses      : warp2/record/children.py (run_watched, StillChild),
#              warp2/record/working.py (LastWork), warp2/control/preflight.py
#              (_waited), warp2/train/{runner,candidate_check}.py (their source).
#  Description:
#    The WARP's own long work is ended when it is still, never for being
#    slow: a real child that works past its seconds finishes; a real child
#    that sleeps past them is ended and said to have been still; without the
#    mark a working child is ended at its seconds as before (so code a model
#    wrote keeps its limit). Work is looked for as often as a look is worth.
#    Work has a set amount of compute - its seconds on every processor - and
#    a loop that never stops, which never looks still, runs out of it.
#    The start gate past its patience is waited for while it works and ended
#    as hung after a whole patience with none. A training round and the check
#    of a trained model are run this way; the sandbox for written code is not.
#  User intention (Andrew, 2026-11-09 22:41): "make the time constraints more
#    adaptive and have it do checks for freezes. We should allow for long
#    times"; 22:49: "can we put something like this everywhere"; 22:53: "All
#    work on the warp should use a set amount of compute and be built to do
#    so." (BUILD_LOG 1490.)
# ============================================================================
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from warp2.record.children import FINISHED, TIMED_OUT, StillChild, run_watched
from warp2.record.working import LastWork

ROOT = Path(__file__).resolve().parents[3]
BUSY = "import time\nend = time.time() + 6\nwhile time.time() < end: pass\nprint('worked')"


def test_a_real_child_that_works_past_its_seconds_finishes():
    """Intention: 2 s asked, 6 s of work: with the mark it finishes and its words are there."""
    done = run_watched([sys.executable, "-c", BUSY], seconds=2, while_working=True)
    assert done["how"] == FINISHED and "worked" in done["said"] and done["seconds"] > 5
    print(f"\n  [OK] asked for 2 s, worked {done['seconds']:.1f} s, finished")


def test_a_real_child_that_sleeps_past_its_seconds_is_ended_as_still():
    """Intention: 2 s asked, a 60 s sleep: ended once still for 2 s more, and said so."""
    done = run_watched([sys.executable, "-c", "import time; time.sleep(60)"], seconds=2, while_working=True)
    assert done["how"] == TIMED_OUT and "still (no words, no work)" in done["said"] and done["seconds"] < 30
    print(f"\n  [OK] a sleeping child was ended as still after {done['seconds']:.1f} s")


def test_without_the_mark_a_working_child_is_ended_at_its_seconds():
    """Intention: the hard limit stands for every caller that did not ask - code a model wrote among them."""
    done = run_watched([sys.executable, "-c", BUSY], seconds=2)
    assert done["how"] == TIMED_OUT and "did not finish inside 2.0s" in done["said"]


class _Reader:
    """A stand-in reader of work that counts its looks."""
    looks = 0

    def __init__(self, pid):
        self.pid, self.does = pid, True

    def moved(self):
        _Reader.looks += 1
        return self.does


class _Pace:
    """A pace that is due when told."""

    def __init__(self):
        self.is_due = True

    def due(self):
        return self.is_due

    def began(self):
        return 0.0

    def ended(self, started):
        pass


def test_work_is_looked_for_only_when_a_look_is_due_and_stillness_counts_from_the_last_sign():
    """Intention: no look while none is due; work seen moves the mark; words count as a sign too."""
    clock = [100.0]
    pace = _Pace()
    _Reader.looks = 0
    last = LastWork(7, working=_Reader, pace=pace, clock=lambda: clock[0])
    clock[0] = 130.0
    pace.is_due = False
    assert last.at() == 100.0 and _Reader.looks == 0
    pace.is_due = True
    assert last.at() == 130.0 and _Reader.looks == 1
    last.reader.does = False
    clock[0] = 190.0
    assert last.at() == 130.0
    child = StillChild(7, started=100.0, last_work=lambda pid: last, clock=lambda: clock[0])
    assert child.still(100.0) == 0.0, "the first asking starts the reading"
    assert child.still(100.0) == 60.0
    assert child.still(170.0) == 20.0, "words at 170 are a later sign than work at 130"
    assert child.still(195.0) == 0.0, "words after the latest look: not still"


def test_stillness_is_only_known_at_a_look_so_a_working_child_is_not_ended_between_two():
    """Intention (measured on the PC, BUILD_LOG 1490): looks 10 s apart, a 2 s bound, work seen at every look - the
    time since the last look is never counted as stillness."""
    clock = [0.0]
    pace = _Pace()
    last = LastWork(7, working=_Reader, pace=pace, clock=lambda: clock[0])
    for at in (10.0, 20.0, 30.0):
        clock[0] = at
        pace.is_due = True
        assert last.still_for() == 0.0
        pace.is_due = False
        clock[0] = at + 9.0
        assert last.still_for() == 0.0, "nine seconds after a look that saw work is not nine seconds of stillness"
    last.reader.does = False
    clock[0], pace.is_due = 40.0, True
    assert last.still_for() == 10.0


def test_the_watchers_own_reading_is_not_counted_as_its_waiting():
    """Intention (measured on the PC, BUILD_LOG 1490): a reading that costs the watcher as much processor as the
    child used between two readings must not make a working child read as doing no more than its watcher."""
    import os
    import time as real_time
    from warp2.record.working import Working
    me = os.getpid()
    used = {"child": 0.0, "me": 0.0}

    def costly():
        end = real_time.process_time() + 0.3
        while real_time.process_time() < end:
            pass
        used["me"] += 0.3
        used["child"] += 0.25
        return {10: (1, used["child"]), me: (1, used["me"]), 50: (1, 0.0)}

    work = Working(10, read=costly, me=me)
    assert work.moved() and work.mine < work.used, (work.mine, work.used)


def test_work_has_a_set_amount_of_compute_and_a_loop_that_never_stops_runs_out_of_it(monkeypatch):
    """Intention: 2 s asked on a machine counted as one processor is 2 processor seconds; a real child that
    never stops working is ended when it has used them, and said so. On 12 processors the amount is 24."""
    from warp2.record import working
    assert working.compute_for(2, processors=lambda: 12) == 24.0
    monkeypatch.setattr(working.os, "cpu_count", lambda: 1)
    done = run_watched([sys.executable, "-c", "while True: pass"], seconds=2, while_working=True)
    assert done["how"] == TIMED_OUT and "used its set amount of compute" in done["said"], done["said"]
    assert done["seconds"] < 60
    print(f"\n  [OK] a loop that never stops was ended after {done['seconds']:.1f} s: {done['said'].strip()}")


class _Gate:
    """A stand-in gate that ends after so many waits."""
    pid = 5

    def __init__(self, waits, code=0):
        self.waits, self.code, self.asked = waits, code, 0

    def wait(self, timeout=None):
        self.asked += 1
        if self.asked > self.waits:
            return self.code
        raise subprocess.TimeoutExpired("gate", timeout)

    def kill(self):
        pass


def test_the_start_gate_is_waited_for_while_it_works_and_ended_after_a_whole_patience_with_none(tmp_path, monkeypatch):
    """Intention: five patiences of work and it passes; a gate that does nothing is ended as hung and named."""
    from warp2.control import preflight
    clock = [0.0]

    class Work:
        def __init__(self, pid):
            self.seen = 0.0

        def still_for(self, words_at=0.0):
            return clock[0] - self.seen

        def spent(self):
            return 0.0

    made = []

    def working(pid):
        made.append(Work(pid))
        return made[-1]

    gate = _Gate(waits=5)
    orig_wait = gate.wait

    def wait(timeout=None):
        clock[0] += 100.0
        if made:
            made[-1].seen = clock[0]
        return orig_wait(timeout)
    gate.wait = wait
    assert preflight._waited(tmp_path, gate, 100.0, last_work=working) is True
    assert gate.asked == 6
    ended = []
    monkeypatch.setattr(preflight.Hung, "end", lambda self, process: ended.append(process.pid))
    clock[0], made[:] = 0.0, []
    hung = _Gate(waits=99)
    first = hung.wait

    def idle(timeout=None):
        clock[0] += 100.0
        return first(timeout)
    hung.wait = idle
    assert preflight._waited(tmp_path, hung, 100.0, last_work=working) is False
    assert ended == [5] and hung.asked == 2
    assert "ran past its patience" in (tmp_path / "state" / "diagnostics" / "preflight_hung.txt").read_text()


def test_a_training_round_and_its_check_run_while_they_work_and_written_code_keeps_its_limit():
    """Intention: the two long jobs of the WARP's own are marked; the sandbox for code a model wrote is not."""
    for path in ("warp2/train/runner.py", "warp2/train/candidate_check.py"):
        assert "while_working=True" in (ROOT / path).read_text(encoding="utf-8"), path
    for path in ("warp2/makers/sandbox.py", "warp2/train/attempt.py", "warp2/gate/proof.py"):
        assert "while_working" not in (ROOT / path).read_text(encoding="utf-8"), path
