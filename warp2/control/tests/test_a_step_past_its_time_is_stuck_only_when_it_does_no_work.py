# WARP3/warp2/control/tests/test_a_step_past_its_time_is_stuck_only_when_it_does_no_work.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/control/tests/test_a_step_past_its_time_is_stuck_only_when_it_does_no_work.py
#  Used by   : pytest; bench/vm_tests.py; CHECK_FIXES.bat.
#  Uses      : warp2/control/work_done.py (StepWork, LeastShare); warp2/control/{files,supervisor}.py with a
#              stand-in for Windows (no process is touched).
#  Description:
#    Time is the trigger and work is the verdict. A step that ends inside its time leaves the share of a
#    processor it used; the least ever is kept. A step past its time that goes on working is SLOW and is left
#    alone, with what other programs took said beside it. One that does less than any step that ever finished,
#    look after look, is STUCK - and only then does the supervisor ask for the runner to be started again, once
#    for that step. With nothing measured yet it can only be called slow. A healthy runner on time asks nothing.
#  User intention (Andrew, 2026-12-04 00:25): "a system that allocate time and compute to task and uses that to
#    check weather it is not working properly"; (2026-09-11) "take away the deadlines and have it more reactive".
# ============================================================================
from __future__ import annotations

from warp2.control.work_done import SLOW, STUCK, LeastShare, StepWork


class _Clock:
    """Intention: processor seconds handed in by the test - the warp's own and the whole machine's."""

    def __init__(self) -> None:
        self.mine, self.all = 0.0, 0.0

    def family(self, pids) -> float:
        return self.mine

    def machine(self) -> float:
        return self.all


def _on_time(verb: str, since: float) -> dict:
    return {"verb": verb, "since": since, "overdue": False}


def _past(verb: str, since: float) -> dict:
    return {"verb": verb, "since": since, "overdue": True}


def test_a_whole_step_leaves_its_share_and_the_least_is_kept(tmp_path):
    """Intention: what "doing work" has never been less than is measured from steps that ended inside their time."""
    clock = _Clock()
    work = StepWork(tmp_path, 3, clock.family, clock.machine, card=lambda pids: None)
    assert work.look(_on_time("index_tree", 1.0), [1], 0.0) == {"verb": "index_tree"}
    clock.mine = 50.0
    work.look(_on_time("index_tree", 1.0), [1], 100.0)
    work.look(_on_time("do_work", 2.0), [1], 100.0)          # the first step ended: half a processor over its run
    assert LeastShare(tmp_path).said == {"least": 0.5, "of": "index_tree", "steps": 1}
    clock.mine = 250.0
    work.look(_on_time("do_work", 2.0), [1], 200.0)
    work.look(_on_time("mine", 3.0), [1], 200.0)             # two processors: not the least
    assert LeastShare(tmp_path).said == {"least": 0.5, "of": "index_tree", "steps": 2}
    work.look(_on_time("idle", 4.0), [1], 300.0)             # the third step ended having read no processor time
    work.look(_on_time("next", 5.0), [1], 400.0)             # and so did this reading of "idle": a failed reading
    assert LeastShare(tmp_path).said["least"] == 0.5, "a step read as no work at all is not a measure"
    assert work.look({}, [1], 401.0) == {}


def test_past_its_time_and_working_is_slow_and_says_what_others_took(tmp_path):
    """Intention: a long step that is still working is not ended; "starved" is told from "broken"."""
    LeastShare(tmp_path).learn(0.5, "index_tree")
    clock = _Clock()
    work = StepWork(tmp_path, 3, clock.family, clock.machine, card=lambda pids: None)
    assert work.look(_past("sweep_out_slop", 9.0), [1], 0.0)["verdict"] == SLOW
    for look in range(1, 6):
        clock.mine, clock.all = 0.6 * 10 * look, 3.6 * 10 * look
        said = work.look(_past("sweep_out_slop", 9.0), [1], 10.0 * look)
    assert said["verdict"] == SLOW and said["why"] == "past its time and working"
    assert said["share_of_a_processor"] == 0.6 and said["others_share"] == 3.0 and said["looks"] == 5


def test_past_its_time_and_doing_nothing_is_stuck_after_enough_looks(tmp_path):
    """Intention: stuck is said only after as many looks as the supervisor asks for, and only against a measure."""
    clock = _Clock()
    blind = StepWork(tmp_path / "none", 3, clock.family, clock.machine, card=lambda pids: None)
    blind.look(_past("do_work", 4.0), [1], 0.0)
    for look in range(1, 6):
        clock.mine += 0.001   # fault: ok a stand-in sliver of processor time, so the reading is a real one
        said = blind.look(_past("do_work", 4.0), [1], 10.0 * look)
    assert said["verdict"] == SLOW and "no whole step has been measured" in said["why"]
    LeastShare(tmp_path).learn(0.5, "index_tree")
    work = StepWork(tmp_path, 3, clock.family, clock.machine, card=lambda pids: None)
    work.look(_past("do_work", 5.0), [1], 0.0)
    verdicts = []
    for look in range(1, 5):
        clock.mine += 0.001   # fault: ok a stand-in sliver of processor time: far under the least, but a real reading
        verdicts.append(work.look(_past("do_work", 5.0), [1], 10.0 * look)["verdict"])
    assert verdicts == [SLOW, SLOW, STUCK, STUCK]


def test_no_processor_time_at_all_is_a_reading_that_failed_not_a_stuck_step(tmp_path):
    """Intention (BUILD_LOG 2645): look after look of exactly nought is never called stuck - the reading failed."""
    clock = _Clock()
    LeastShare(tmp_path).learn(0.5, "index_tree")
    work = StepWork(tmp_path, 3, clock.family, clock.machine, card=lambda pids: None)
    work.look(_past("derive_work", 5.0), [1], 0.0)
    said = [work.look(_past("derive_work", 5.0), [1], 10.0 * look) for look in range(1, 8)]
    assert all(one["verdict"] == SLOW for one in said) and "could not be read" in said[-1]["why"]


class _Hands:
    """Intention: a pretend Windows with one runner registered and no start in its gate."""

    def registered(self):
        return [{"pid": 77, "role": "run"}]

    def starting(self):
        return []


def test_the_supervisor_asks_for_a_restart_only_for_a_stuck_step_and_once(tmp_path, monkeypatch):
    """Intention: slow is said and left alone; stuck is said, is not called working, and is acted on once."""
    import json
    from warp2.control import supervisor as sup
    from warp2.control.files import ControlFiles
    monkeypatch.setenv("WARP3_RUNTIME_DIR", str(tmp_path / "runtime"))
    files = ControlFiles(tmp_path / "state")
    files.ready()
    files.expected.write_text("expected", encoding="utf-8")
    files.runner_beat.parent.mkdir(parents=True, exist_ok=True)
    files.runner_beat.write_text("beat", encoding="utf-8")
    now = [files.runner_beat.stat().st_mtime]
    step = {"verb": "do_work", "since": 5.0, "overdue": True, "running_seconds": 9000.0, "usual_seconds": 3000.0}
    monkeypatch.setattr("warp2.control.overdue.step_in_flight", lambda state: dict(step))
    LeastShare(files.dir).learn(0.5, "index_tree")
    clock = _Clock()
    watcher = sup.RunnerSupervisor(clock=lambda: now[0])
    watcher.work = StepWork(files.dir, sup.MISSING_OBSERVATIONS, clock.family, clock.machine, card=lambda pids: None)
    asked = []
    for _ in range(sup.MISSING_OBSERVATIONS + 3):
        asked.append(watcher.observe(files, _Hands()))
        now[0] += 10.0
        clock.mine += 0.001   # fault: ok a stand-in sliver of processor time, so the reading is a real one
        files.runner_beat.write_text("beat", encoding="utf-8")
        import os
        os.utime(files.runner_beat, (now[0], now[0]))
    acted = [one for one in asked if one is not None]
    assert len(acted) == 1 and acted[0]["automatic"] and acted[0]["who"] == "supervisor"
    assert "do_work" in acted[0]["why"] and "doing less work than any step that ever finished" in acted[0]["why"]
    said = json.loads(files.supervision.read_bytes())
    assert said["step_work"]["verdict"] == STUCK and said["working"] == STUCK and said["step_overdue"]["verb"] == "do_work"
    step["overdue"] = False
    step["since"] = 6.0
    assert watcher.observe(files, _Hands()) is None
    assert json.loads(files.supervision.read_bytes())["working"] == "as usual"
