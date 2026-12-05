# WARP3/warp2/work/side/tests/test_a_judged_failure_is_acted_on.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_a_judged_failure_is_acted_on.py
#  Used by   : pytest; bench/vm_tests.py; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/{judged_failures,turn_judge,turns}.py; warp2/control/work_done.py.
#  Description:
#    A step the judge called a failure is kept by name until its next turn and is then treated as a step that
#    broke: it is counted as failed and a fix for its own file is offered; it is taken once, and a pass ends its
#    run. A step the supervisor cut is a failure with no model asked. A step past its time whose processes hold
#    the graphics card is slow, not stuck.
#  User intention (Andrew, 2026-12-04 01:17): "Then cover the things you mentioned were not in there."
# ============================================================================
from __future__ import annotations

import json

from warp2.work.side.judged_failures import JudgedFailures


def test_a_failure_waits_by_the_step_s_name_is_taken_once_and_a_pass_ends_it(tmp_path):
    """Intention: kept until acted on; counted in a row; cleared when the step is judged to have improved."""
    held = JudgedFailures(tmp_path)
    held.failed("improve_itself", "it asked for nothing", "large")
    held.failed("improve_itself", "turned down again", "small")
    taken = JudgedFailures(tmp_path).take("improve_itself")
    assert taken["count"] == 2 and taken["why"] == "turned down again" and taken["by"] == "small"
    assert JudgedFailures(tmp_path).take("improve_itself") is None, "acted on once"
    assert JudgedFailures(tmp_path).take("never judged") is None
    JudgedFailures(tmp_path).passed("improve_itself")
    assert JudgedFailures(tmp_path).said == {}


class _Failures:
    def __init__(self) -> None:
        self.failed_with, self.worked_for = [], []

    def failed(self, verb, error="", seconds=0.0):
        self.failed_with.append((verb, error))
        return 1.0

    def worked(self, verb):
        self.worked_for.append(verb)


class _Repair:
    def __init__(self) -> None:
        self.offered = []

    def offer(self, verb, broke_at, error, weight, before=None):
        self.offered.append((verb, dict(broke_at), error))
        return {"offered": True}


def test_the_side_lane_treats_a_judged_failure_as_a_step_that_broke(tmp_path):
    """Intention: the step's next "ok" turn is not a success while a judged failure waits for it."""
    from warp2.work.side.turn_judge import JudgeTurnsStep
    from warp2.work.side.turns import SideTurns
    state = tmp_path / "state"
    JudgedFailures(state).failed("judge_what_is_new", "it gave nothing", "large")

    class _Shared:
        pass

    shared = _Shared()
    shared.state, shared.root = state, tmp_path

    class _Lane:
        pass

    lane = _Lane()
    lane.shared, lane.failures, lane.repair = shared, _Failures(), _Repair()
    step, done = JudgeTurnsStep(shared), {}
    assert SideTurns._judged_a_failure(lane, step, done, 12.0, {}) is True
    assert lane.failures.failed_with == [("judge_what_is_new", "judged a failure by large: it gave nothing")]
    verb, where, error = lane.repair.offered[0]
    assert verb == "judge_what_is_new" and where["function"] == "body" and "it gave nothing" in error
    assert done["repair"] == {"offered": True} and done["judged_failure"]["count"] == 1
    assert SideTurns._judged_a_failure(lane, step, {}, 12.0, {}) is False, "nothing waits now"


def test_a_step_the_supervisor_cut_is_a_failure_with_no_model_asked(tmp_path):
    """Intention: a cut step writes no journal line, so the judge reads the record of what restarts lost."""
    from warp2.train.outputs import Outputs
    from warp2.work.side.turn_judge import JudgeTurnsStep

    class _Shared:
        def __init__(self, state) -> None:
            self.state, self.root, self.loop, self.told = state, state.parent, None, []

        def tell(self, said, **more) -> None:
            self.told.append(said)

    class _Judge(JudgeTurnsStep):
        def names(self) -> list:
            return ["small"]

        def room(self, judge: str) -> int:
            return 40000   # fault: ok a stand-in model's prompt room, in characters

        def ask(self, judge: str, prompt: str) -> str:
            raise AssertionError("no model is asked about a step that was cut")

    state = tmp_path / "state"
    step = _Judge(_Shared(state))
    step.body()                                                    # the first look stands at the end of both records
    (state / "control").mkdir(parents=True, exist_ok=True)
    with (state / "control" / "restart_losses.jsonl").open("a", encoding="utf-8") as out:
        out.write(json.dumps({"when": "2026-12-04 01:00:00", "who": "supervisor", "verb": "sweep_out_slop",
                              "ran_seconds": 6262.5, "usual_seconds": 3620.7,
                              "lost": "the step's receipt (its journal line was never written)"}) + "\n")
    said = step.body()
    assert said["cut_steps_failed"] == 1
    assert JudgedFailures(state).take("sweep_out_slop")["by"] == "the supervisor"
    assert [row.get("passed") for row in Outputs.for_state(state).rows("graded")] == [False]
    assert step.body()["cut_steps_failed"] == 0
    from warp2.record.kept_file import write_kept
    write_kept(state / "control" / "supervision.json", {
        "state": "healthy", "working": "slow",
        "step_overdue": {"verb": "learn_pictures", "since": 9.0, "running_seconds": 5000.0, "usual_seconds": 900.0},
        "step_work": {"verb": "learn_pictures", "verdict": "slow", "why": "past its time and working",
                      "share_of_a_processor": 0.6, "others_share": 3.0}})
    assert step.body()["slow_steps_failed"] == 1 and step.body()["slow_steps_failed"] == 0, "once for that run"
    slow = [row for row in Outputs.for_state(state).rows("graded")][-1]
    assert slow.get("passed") is False and "others took 3.0" in json.dumps(slow)
    assert JudgedFailures(state).take("learn_pictures")["by"] == "the supervisor"


def test_a_step_whose_processes_hold_the_graphics_card_is_slow_not_stuck(tmp_path):
    """Intention: work on the card shows little processor time; the card in use by the warp is not a stuck step."""
    from warp2.control.work_done import SLOW, STUCK, LeastShare, StepWork
    LeastShare(tmp_path).learn(0.5, "index_tree")
    step = {"verb": "train_eye", "since": 3.0, "overdue": True}
    for card, expected in ((lambda pids: True, SLOW), (lambda pids: False, STUCK), (lambda pids: None, STUCK)):
        # Intention (BUILD_LOG 2645): a sliver of processor time at each look, not none - no time at all with a
        # fresh beat is a reading that failed and is never called stuck. This test fed it none and so failed
        # from 2645 until it was run again on 2026-12-04.
        used = iter(range(1, 100))  # fault: ok more slivers than the test takes looks
        work = StepWork(tmp_path, 2, family=lambda pids: next(used) / 1000.0, machine=lambda: 0.0, card=card)  # fault: ok a thousandth of a second a look is far under the half a processor learned above
        work.look(step, [1], 0.0)
        verdicts = [work.look(step, [1], 10.0 * look) for look in range(1, 4)]
        assert verdicts[-1]["verdict"] == expected
        if expected == SLOW:
            assert verdicts[-1]["why"] == "past its time with little processor work, but its processes hold the graphics card"
