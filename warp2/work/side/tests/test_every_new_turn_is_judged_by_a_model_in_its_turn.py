# WARP3/warp2/work/side/tests/test_every_new_turn_is_judged_by_a_model_in_its_turn.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_every_new_turn_is_judged_by_a_model_in_its_turn.py
#  Used by   : pytest; bench/vm_tests.py; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/turn_judge.py; warp2/train/outputs.py; warp2/work/side/turns.py.
#  Description:
#    The judge goes over what is new from now on: it starts at the journal's end and reads only what is written
#    after. One model at a time takes the seat, in turn. A turn that gave nothing is a failure on the record of
#    the model that did it, with the judge and the reason; an improvement and a proof of the best possible pass.
#    A judge never judges its own turn - it is held for the next judge, as is a line it gave no verdict for.
#  User intention (Andrew, 2026-12-04 00:46): "set these kind of results as failures and tack them on the models
#    recorded ... each model take turns playing the role of judged ... The pass conditions should be improvement
#    or proof best possible on current machine"; "make the judge a new warp step that goes over anything new".
# ============================================================================
from __future__ import annotations

import json

from warp2.train.outputs import Outputs
from warp2.work.side import turn_judge
from warp2.work.side.turn_judge import JudgeTurnsStep


class _Shared:
    """Intention: what the step reads of the runner - the state folder and where a told line goes."""

    def __init__(self, state) -> None:
        self.state, self.root, self.loop, self.told = state, state.parent, None, []

    def tell(self, said: str, **more) -> None:
        self.told.append(said)


class _Judge(JudgeTurnsStep):
    """Intention: the step with stand-in models - what each says as judge is handed in by the test."""

    def __init__(self, shared, says: dict) -> None:
        super().__init__(shared)
        self.says, self.asked = dict(says), []

    def names(self) -> list:
        return ["small", "large"]

    def room(self, judge: str) -> int:
        return 40000   # fault: ok a stand-in model's prompt room, in characters

    def ask(self, judge: str, prompt: str) -> str:
        self.asked.append((judge, prompt))
        return self.says.get(judge, "")


def _write(state, entries: list) -> None:
    """Intention: finished turns added to the journal, a line each."""
    folder = state / "journals"
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / "continuous.jsonl").open("a", encoding="utf-8") as out:
        for entry in entries:
            out.write(json.dumps(entry) + "\n")


def _turn(seq: int, verb: str, value, model: str = "") -> dict:
    """Intention: one finished turn as the journal writes it."""
    return {"seq": seq, "verb": verb, "outcome": "ok", "target": "work:queue", "value": value,
            "stamp": {"model": model}}


def test_what_a_judge_writes_is_read_line_by_line_and_the_doer_is_found():
    """Intention: a number and one of the three words is a verdict; anything else is not."""
    said = turn_judge.read_verdicts("1. FAILED - it asked for nothing\n2) improved: a note was written\n"
                                    "I think 3 is fine\n4 - BEST POSSIBLE - the limit is shown")
    assert said == {1: ("FAILED", "it asked for nothing"), 2: ("IMPROVED", "a note was written"),
                    4: ("BEST POSSIBLE", "the limit is shown")}
    assert turn_judge.doer_of(_turn(1, "do_work", {"model": "large"}), ["small"]) == "large"
    assert turn_judge.doer_of(_turn(1, "improve_itself", {"said": "small asked for 0 things"}), ["small"]) == "small"
    assert turn_judge.doer_of(_turn(1, "index_tree", {"seen": 3}), ["small"]) == "the warp"
    assert turn_judge.doer_of(_turn(1, "do_work", {}, model="small"), ["large"]) == "small"


def test_only_what_is_new_is_judged_each_verdict_goes_on_the_doer_s_record_and_the_seat_moves_on(tmp_path):
    """Intention: starts at the journal's end; a turn that gave nothing is a failure on its model's record."""
    state = tmp_path / "state"
    _write(state, [_turn(1, "improve_itself", {"said": "old, before the judge began"}, model="large")])
    step = _Judge(_Shared(state), {"small": "1. FAILED - it asked for nothing to be looked up\n2. IMPROVED - a file was made",
                                   "large": "1. BEST POSSIBLE - the limit is shown"})
    assert not step.behind() and step.body()["judged"] == 0, "nothing is new yet: the months behind are not gone over"
    _write(state, [_turn(2, "improve_itself", {"said": "asked for 0 things"}, model="large"),
                   _turn(3, "make_code", {"wrote": 1}, model="large"),
                   _turn(4, "review_research", {"said": "skipped"}, model="small"),
                   _turn(5, "judge_what_is_new", {"judged": 0})])
    assert step.behind()
    first = step.body()
    assert first["judge"] == "large", "the seat moved on after the first turn"
    assert first["judged"] == 1 and first["best_possible"] == 1 and first["held_for_the_next_judge"] == 2, \
        "large's own two turns are held for the next judge; the judging's own turn is not judged"
    second = step.body()
    assert second["judge"] == "small" and second["failed"] == 1 and second["improved"] == 1
    assert second["held_for_the_next_judge"] == 0 and not step.behind()
    graded = [row for row in Outputs.for_state(state).rows("graded")]
    failed = [row for row in graded if row.get("passed") is False]
    assert len(graded) == 3 and len(failed) == 1
    assert "it asked for nothing to be looked up" in json.dumps(failed[0])
    from warp2.record.kept_file import read_kept
    kept = read_kept(state / "work" / "turn_judge.json", dict)
    assert kept["models"]["large"] == {"IMPROVED": 1, "BEST POSSIBLE": 0, "FAILED": 1}
    assert kept["models"]["small"] == {"IMPROVED": 0, "BEST POSSIBLE": 1, "FAILED": 0}


def test_a_line_the_judge_gave_no_verdict_for_waits_for_the_next_judge_and_the_step_is_the_warps_own(tmp_path):
    """Intention: silence from a judge is not a pass; and the judge is a step of the warp."""
    from warp2.work.side.turns import ORDER
    state = tmp_path / "state"
    step = _Judge(_Shared(state), {"small": "nothing I can say", "large": "1. FAILED - nothing came of it"})
    step.body()
    _write(state, [_turn(2, "wire_the_kg", {"linked": 0})])
    assert step.body() == {"judge": "large", "judged": 1, "improved": 0, "best_possible": 0, "failed": 1,
                           "held_for_the_next_judge": 0, "asked": 1, "judge_can_read": 2, "tags_repaired": 0,
                           "cut_steps_failed": 0, "slow_steps_failed": 0}
    _write(state, [_turn(3, "wire_the_kg", {"linked": 0})])
    held = step.body()
    assert held["judge"] == "small" and held["judged"] == 0 and held["held_for_the_next_judge"] == 1
    assert JudgeTurnsStep in ORDER and JudgeTurnsStep.verb == "judge_what_is_new"


def test_a_thing_given_to_a_model_for_the_first_time_is_judged_too(tmp_path):
    """Intention (Andrew, 2026-12-04 00:49: "they should judge anything new to the model in use"): a KG part new to
    a model is marked when it is sent, judged by another model, and the verdict is written on the part."""
    from warp2.store.helped import Helped
    from warp2.store.parts_sent import PartsSent
    from warp2.store.store import Store
    state = tmp_path / "state"
    store = Store(tmp_path / "store", run="new", view_path=tmp_path / "view.sqlite3")
    try:
        store.assert_fact("finding:f", "has", attr="summary", value="the reader drops the last byte")
        sent = PartsSent(Helped(store))
        first = sent.record("build", "small", True, [{"subject": "finding:f", "weight": 1.0}])
        assert first["new_to_the_model"] == 1
        assert sent.record("build", "small", True, [{"subject": "finding:f", "weight": 1.0}])["new_to_the_model"] == 0
        assert sent.record("build", "", True, [{"subject": "finding:g", "weight": 1.0}])["new_to_the_model"] == 0
        shared = _Shared(state)
        shared.loop = type("Loop", (), {"store": store, "fleet": None})()
        step = _Judge(shared, {"small": "", "large": "1. IMPROVED - it names the fault the work was about"})
        assert step.behind()
        assert step.body()["held_for_the_next_judge"] == 1, "small does not judge what was new to itself"
        said = step.body()
        assert said["judge"] == "large" and said["improved"] == 1 and "NEW TO small: finding:f" in step.asked[-1][1]
        assert "the reader drops the last byte" in step.asked[-1][1] and "build work that passed" in step.asked[-1][1]
        word = store.current(subject="finding:f", attr="judged_new_to:small")[0]["value"]
        assert word == "IMPROVED by large: it names the fault the work was about"
        on_record = [row for row in Outputs.for_state(state).rows("graded")]
        assert len(on_record) == 1 and on_record[0].get("passed") is True, "it is on the model's record too"
        assert not step.behind() and step.new_to_models(5, 200) == []   # fault: ok a stand-in room for the look
    finally:
        store.close()
