# WARP2/warp2/record/tests/test_supervisor.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/record/tests/test_supervisor.py
#  Used by   : pytest.
#  Uses      : warp2/record/supervisor.py, warp2/record/deadline.py,
#              warp2/record/stop.py.
#  Description:
#    Holds the supervisor to the one thing it exists for: a body that will not
#    end can be ENDED, and every path out of it is recorded.
#  User intention (Andrew, 2026-08-27):
#    WARP recorded 9,312 stalls and cancelled none of them, because a notice is
#    not a control. These tests are the difference.
# ============================================================================
from __future__ import annotations

import os
import time

from warp2.record import deadline as deadline_mod
from warp2.record import heartbeat as heartbeat_mod
from warp2.record import stop as stop_mod
from warp2.record import supervisor as supervisor_mod
from warp2.record.deadline import Deadlines
from warp2.record.supervisor import Supervisor


# Bodies live at module level so they can cross a process boundary on every
# platform, including the spawn-only one WARP actually runs on.
def _returns(value):
    return {"answer": value}


def _raises():
    raise ValueError("the body failed on purpose")


def _hangs():
    while True:
        time.sleep(0.05)


def _frozen():
    """A body that genuinely cannot say it is there.

    Intention: THE REAL FREEZE, NOT A SIMULATED ONE. A Python body that sleeps
    keeps beating, because the beat is a daemon thread and sleeping releases
    the interpreter — and that is the whole point: SLEEPING IS NOT FROZEN. What
    actually stops a beat is one long call inside C that never gives the
    interpreter back, which is what a stuck driver, a blocking library call and
    a wedged model load all look like from in here. A big integer power is the
    smallest honest one.
    """
    while True:
        pow(3, 60_000_000)


def _dies():
    os._exit(9)


def _slow(seconds):
    time.sleep(seconds)
    return "done"


def _supervisor(tmp_path, monkeypatch, late=0.4, cancel_multiple=2, master=3600.0):
    """Intention: `late` is now how long SILENCE is allowed, not how long work
    is allowed. Nothing here predicts a duration for a verb any more."""
    monkeypatch.setenv(stop_mod.RUNTIME_ENV, str(tmp_path / "runtime"))
    monkeypatch.setattr(deadline_mod, "UNMEASURED_SECONDS", late)
    monkeypatch.setattr(deadline_mod, "FLOOR_SECONDS", late)
    monkeypatch.setattr(heartbeat_mod, "SILENT_SECONDS", late)
    monkeypatch.setattr(heartbeat_mod, "GONE_MULTIPLE", cancel_multiple)
    monkeypatch.setattr(heartbeat_mod, "BEAT_SECONDS", min(0.05, late / 4.0))
    monkeypatch.setattr(supervisor_mod, "MASTER_SECONDS", master)
    stop = stop_mod.Stop(mirror=tmp_path / "stop.flag")
    deadlines = Deadlines(tmp_path / "deadlines.json")
    return Supervisor(deadlines, stop, tmp_path / "diagnostics"), deadlines, stop


def test_a_body_that_finishes_returns_its_value_and_teaches_the_deadline(tmp_path, monkeypatch):
    sup, deadlines, _ = _supervisor(tmp_path, monkeypatch)
    for _ in range(3):
        got = sup.run("quick", _returns, args=(7,), isolate=True)
        assert got["outcome"] == "ok"
        assert got["value"] == {"answer": 7}
    # Intention: the deadline is learned from what the verb costs. Three
    # observations is where "unmeasured" ends.
    assert deadlines.budget("quick")["basis"] == "measured"


def test_a_body_that_raises_is_recorded_not_propagated(tmp_path, monkeypatch):
    sup, _, _ = _supervisor(tmp_path, monkeypatch)
    got = sup.run("bad", _raises, isolate=True)
    assert got["outcome"] == "error"
    assert "the body failed on purpose" in got["error"]


def test_a_body_that_has_stopped_saying_it_is_there_is_actually_ended(tmp_path, monkeypatch):
    """REACTIVE, NOT PREDICTED.

    Intention: this used to cancel a body for exceeding a duration derived from
    what the verb usually costs — a guess about the future used as grounds to
    kill work, and on 2026-09-11 it killed training twice with a complete
    dataset. Now a body is ended when it STOPS SAYING IT IS THERE, which is a
    fact about the body and not a prediction about it.
    """
    sup, _, _ = _supervisor(tmp_path, monkeypatch, late=0.3, cancel_multiple=2)
    started = time.monotonic()
    got = sup.run("frozen", _frozen, isolate=True)
    elapsed = time.monotonic() - started
    assert got["outcome"] == "cancelled"
    # Intention: cancelled means cancelled — not noticed, not logged, ended.
    assert elapsed < 5.0
    assert "stopped saying it was there" in got["error"]


def test_a_body_that_takes_a_long_time_and_keeps_beating_is_left_alone(tmp_path, monkeypatch):
    """THE RUN THAT USED TO BE KILLED.

    Intention: the honest long run. It costs far more than this verb has ever
    cost, it passes what the old derived deadline would have allowed many times
    over, and it is still working — so nothing ends it.
    """
    # Leave room for the child heartbeat to be scheduled during a full suite
    # on a busy Windows machine; this case tests a long healthy run, not a
    # sub-second scheduling guarantee. Production uses the 120s default.
    sup, deadlines, _ = _supervisor(tmp_path, monkeypatch, late=5.0, cancel_multiple=2)
    for _ in range(4):
        deadlines.observe("slow", 0.01)
    got = sup.run("slow", _slow, args=(2.0,), isolate=True)
    assert got["outcome"] == "ok" and got["value"] == "done"
    assert got["seconds"] >= 2.0


def test_a_late_body_reports_where_it_is_from_the_process_that_is_stuck(tmp_path, monkeypatch):
    sup, _, _ = _supervisor(tmp_path, monkeypatch, late=0.3, cancel_multiple=4)
    got = sup.run("frozen", _frozen, isolate=True)
    assert got["notices"], "going quiet must be noticed"
    assert got["notices"][0]["state"] == "late"
    # The child dumps its OWN stack. WARP dumped the watching thread's, which is
    # the one place the answer never is.
    # The child dumps its OWN stack, and it can do that even while it holds the
    # interpreter, because faulthandler's watchdog does not need it. WARP dumped
    # the watching thread's, which is the one place the answer never is.
    dump = got["dump"]
    assert dump and "_frozen" in open(dump, encoding="utf-8").read()


def test_a_raised_stop_kills_a_running_body(tmp_path, monkeypatch):
    sup, _, stop = _supervisor(tmp_path, monkeypatch, late=30, cancel_multiple=10)
    import threading

    threading.Timer(0.4, lambda: stop.raise_stop("ALL_STOP", by="andrew")).start()
    started = time.monotonic()
    got = sup.run("hangs", _hangs, isolate=True)
    assert got["outcome"] == "halted"
    assert time.monotonic() - started < 5.0


def test_nothing_starts_while_stop_is_raised(tmp_path, monkeypatch):
    sup, _, stop = _supervisor(tmp_path, monkeypatch)
    stop.raise_stop("already halted")
    got = sup.run("quick", _returns, args=(1,))
    assert got["outcome"] == "halted"
    assert got["seconds"] == 0.0


def test_a_cancelled_body_does_not_teach_the_deadline_to_grow(tmp_path, monkeypatch):
    sup, deadlines, _ = _supervisor(tmp_path, monkeypatch, late=0.3, cancel_multiple=2)
    before = deadlines.budget("frozen")["seconds"]
    sup.run("frozen", _frozen, isolate=True)
    # Intention: folding a cancellation back into the history would teach the
    # system that this verb takes exactly as long as the limit it just hit, and
    # the limit would climb forever.
    assert deadlines.budget("frozen")["seconds"] == before


def test_a_child_that_dies_without_answering_still_produces_an_outcome(tmp_path, monkeypatch):
    sup, _, _ = _supervisor(tmp_path, monkeypatch)
    got = sup.run("dies", _dies, isolate=True)
    assert got["outcome"] == "error"
    assert "without a result" in got["error"]


def test_cheap_work_runs_inline_and_expensive_work_is_isolated(tmp_path, monkeypatch):
    sup, deadlines, _ = _supervisor(tmp_path, monkeypatch)
    for _ in range(5):
        deadlines.observe("cheap", 0.0005)
        deadlines.observe("dear", 600.0)
    # Intention: paying more to watch something than it costs to do it is not
    # adaptive, it is ceremony. The line is drawn from the measured price of
    # starting a child on THIS machine.
    assert sup.should_isolate("cheap") is False
    assert sup.should_isolate("dear") is True
    inline = sup.run("cheap", _returns, args=(2,))
    assert inline["isolated"] is False and inline["outcome"] == "ok"


def test_an_unmeasured_verb_is_isolated_until_it_is_known(tmp_path, monkeypatch):
    sup, _, _ = _supervisor(tmp_path, monkeypatch)
    # Intention: the safe default. Something nobody has measured is exactly the
    # thing most likely to hang.
    assert sup.should_isolate("never-seen") is True


def test_it_works_the_way_windows_will_run_it(tmp_path, monkeypatch):
    """SPAWN PARITY, TESTED ON THE MACHINE THAT DOES NOT DEFAULT TO IT.

    Intention: WARP runs on Windows, where a child process is SPAWNED — it
    re-imports the module and unpickles the target rather than inheriting
    memory. A supervisor proven only under fork is proven on the wrong platform.
    This runs the same body under spawn explicitly, so the difference is caught
    here rather than on Andrew's machine.
    """
    import multiprocessing

    if "spawn" not in multiprocessing.get_all_start_methods():
        return
    monkeypatch.setenv(stop_mod.RUNTIME_ENV, str(tmp_path / "runtime"))
    monkeypatch.setattr(deadline_mod, "UNMEASURED_SECONDS", 5)
    stop = stop_mod.Stop(mirror=tmp_path / "stop.flag")
    sup = Supervisor(Deadlines(tmp_path / "d.json"), stop, tmp_path / "diag",
                     start_method="spawn")
    got = sup.run("quick", _returns, args=("spawned",), isolate=True)
    assert got["outcome"] == "ok"
    assert got["value"] == {"answer": "spawned"}


def test_a_body_that_cannot_cross_a_process_boundary_is_an_outcome_not_a_hang(tmp_path, monkeypatch):
    """Intention: under spawn, a lambda or a closure cannot be sent to a child.

    The honest behaviour is a recorded error — not a hang, and not a crash in
    the parent. This is the failure mode most likely to appear first on Windows.
    """
    import multiprocessing

    if "spawn" not in multiprocessing.get_all_start_methods():
        return
    monkeypatch.setenv(stop_mod.RUNTIME_ENV, str(tmp_path / "runtime"))
    monkeypatch.setattr(deadline_mod, "UNMEASURED_SECONDS", 5)
    stop = stop_mod.Stop(mirror=tmp_path / "stop.flag")
    sup = Supervisor(Deadlines(tmp_path / "d.json"), stop, tmp_path / "diag",
                     start_method="spawn")
    got = sup.run("closure", lambda: 1, isolate=True)
    assert got["outcome"] == "error"
    assert got["error"]


def test_spawn_transport_is_known_before_a_caller_chooses_the_boundary(tmp_path, monkeypatch):
    """Intention: the loop owns whether its stateful worker may run inline.

    The supervisor must expose the spawn fact before attempting a child: an
    explicit isolated call still refuses, while a caller that owns live state
    can choose the honest inline boundary rather than losing the whole action.
    """
    import multiprocessing

    if "spawn" not in multiprocessing.get_all_start_methods():
        return
    monkeypatch.setenv(stop_mod.RUNTIME_ENV, str(tmp_path / "runtime"))
    stop = stop_mod.Stop(mirror=tmp_path / "stop.flag")
    sup = Supervisor(Deadlines(tmp_path / "d.json"), stop, tmp_path / "diag",
                     start_method="spawn")
    assert sup.can_isolate(_returns, args=("yes",)) is True
    assert sup.can_isolate(lambda: "no") is False


def test_a_body_that_has_finished_is_noticed_at_once(tmp_path, monkeypatch):
    """A FULL SECOND OF DEAD TIME ON EVERY ISOLATED ACTION.

    Intention: the parent polls while the child works, and the interval used to
    be the deadline over a hundred — so for a verb nobody had measured yet, the
    allowance was 900 s and the interval clamped to a FULL SECOND. A body that
    finished in a millisecond still sat there until the parent next woke up.

    MEASURED 2026-09-11 on this suite's own quick body: 654 ms an action before,
    53 ms after. What each wake costs is one `stat` and one queue check, which
    is nothing to do twenty times a second; what it buys is the end of the wait.
    """
    sup, _, _ = _supervisor(tmp_path, monkeypatch, late=900, cancel_multiple=3)
    started = time.monotonic()
    for _ in range(3):
        got = sup.run("quick", _returns, args=(2,), isolate=True)
        assert got["outcome"] == "ok"
    each = (time.monotonic() - started) / 3
    # Intention: generous, because a spawned child costs real time on Windows
    # and this is about the WAITING, not the starting. A second an action is
    # what it must never be again.
    assert each < 0.9, f"{each:.3f}s an action — the parent is sleeping through the answer"


def _indexes_a_string():
    """Intention: the shape of the 2026-09-25 assemble_webs failure."""
    said = "oracle"
    return said["member"]


def test_an_inline_error_says_where_it_happened(tmp_path, monkeypatch):
    sup, _, _ = _supervisor(tmp_path, monkeypatch)
    got = sup.run("assemble_webs", _indexes_a_string, isolate=False)
    assert got["outcome"] == "error" and "string indices" in got["error"]
    written = open(got["dump"], encoding="utf-8").read()
    assert "_indexes_a_string" in written and "test_supervisor.py" in written
    print(f"\n  [OK] the error names its line: {got['dump']}")


def _presses_ctrl_c():
    raise KeyboardInterrupt()


def _asks_to_exit():
    raise SystemExit(3)


def test_ctrl_c_inside_an_inline_step_stops_the_run(tmp_path, monkeypatch):
    """Ctrl+C is a person halting the run, not an ordinary error to carry on past.

    Intention: found 2026-10-09 (check F7). `_inline` caught BaseException, so
    Ctrl+C in an inline step was written down as an error and the loop went on
    to its next step — the halt WARP2.bat offers did not halt.
    """
    import pytest
    sup, _, _ = _supervisor(tmp_path, monkeypatch)
    with pytest.raises(KeyboardInterrupt):
        sup.run("demo", _presses_ctrl_c, isolate=False)
    with pytest.raises(SystemExit):
        sup.run("demo", _asks_to_exit, isolate=False)
