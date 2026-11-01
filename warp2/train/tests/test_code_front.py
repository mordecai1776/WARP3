# WARP2/warp2/train/tests/test_code_front.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/tests/test_code_front.py
#  Used by   : pytest (RUN_TESTS.bat).
#  Uses      : warp2/train/code_front.py, warp2/train/rule_scores.py,
#              warp2/train/outputs.py, warp2/work/{queue,truth,reopen}.py,
#              warp2/store/store.py.
#  Description:
#    The hybrid Andrew chose (2026-10-29): the gate's rules are a front,
#    simplest first; a complaint reads back to its rule; a model's level per
#    rule comes from the gate's grades of its writes; a failed code attempt
#    sets the unit down as learned (not open, not sunk); it comes back when a
#    model's level on its rules rises, ranked front first; open units with a
#    refusal behind them are set down at once.
#  User intention (Andrew, 2026-10-29 03:19): "Maybe we can do A and B, or
#    some sort of hybrid of the two." BUILD_LOG 911.
# ============================================================================
"""Tests for the code front and the learned set-down."""
from __future__ import annotations

from warp2.store.store import Store
from warp2.train.code_front import RULE_ORDER, code_front, rule_of, rules_of, simplest
from warp2.train.outputs import Outputs
from warp2.train.rule_scores import RuleScores
from warp2.work import reopen, truth
from warp2.work.queue import LEARNED, WorkQueue


def test_the_rules_are_a_front_simplest_first_and_a_complaint_finds_its_rule():
    front = code_front()
    assert front.order[:2] == ("answers", "parses") and front.position("carries_its_header") < front.position("no_empty_bodies")
    assert rule_of("no usable answer: the model returned no file to write") == "answers"
    assert front.position("uses_every_parameter") < front.position("has_tests")
    assert rule_of("- the file's header: first line should be the pathway") == "carries_its_header"
    assert rule_of("parameter declared and never used: hold(context); use it or drop it") == "uses_every_parameter"
    assert rule_of("empty function bodies: review_group") == "no_empty_bodies"
    assert rule_of("this is byte-identical to the file that was refused; change it") == "changes_something"
    assert rule_of("relative imports need a package, and x is not in one") == "relative_imports_need_a_package"
    assert rule_of("something the gate never says") is None
    found = rules_of("update was refused for 2 unmet obligations:\n- empty function bodies: f\n- the file's header: x")
    assert found == ["carries_its_header", "no_empty_bodies"], "front first"
    assert simplest(["has_tests", "no_empty_bodies"]) == "no_empty_bodies" and simplest(["zzz"]) is None
    assert len(set(RULE_ORDER)) == len(RULE_ORDER)


def _graded(tmp_path, model, verdicts):
    """Intention: a model's writes graded by the gate — each verdict a list of faults ([] = passed)."""
    outputs = Outputs(tmp_path / "state")
    for i, faults in enumerate(verdicts):
        outputs.keep(model, f"prompt {i}", f"answer {i} by {model}", kind="build", about=f"f{i}.py")
        outputs.graded_pending(model, passed=not faults, faults=faults, how="gate", kind="build", about=f"f{i}.py")
    return outputs


def test_rule_scores_read_each_models_level_from_the_gates_grades(tmp_path):
    outputs = _graded(tmp_path, "small", [["the file's header: x"], ["the file's header: y"], []])
    _graded(tmp_path, "big", [[], [], []])
    scores = RuleScores(outputs)
    assert scores.error("small", "carries_its_header") > scores.error("small", "no_empty_bodies") == 0.0
    assert scores.error("nobody", "parses") is None and scores.level("nobody", ["parses"]) is None
    assert scores.level("big", ["carries_its_header"]) == 1.0
    assert scores.best_level(["carries_its_header"]) == ("big", 1.0)
    assert scores.worst_rule("small") == "carries_its_header", "its worst rule, nearest the front"
    assert scores.worst_rule("big") == "answers", "all equal: the front"


def _world(tmp_path):
    store = Store(tmp_path / "state", run="t", view_path=tmp_path / "view.sqlite3")
    return store, WorkQueue(store)


def test_a_refused_code_attempt_sets_the_unit_down_as_learned_not_open(tmp_path):
    store, q = _world(tmp_path)
    q.offer("build:projects/p/thing.py", "build", "projects/p/thing.py", verification="thing.py exists and is proven")
    item = "work:build:projects/p/thing.py"
    _graded(tmp_path, "small", [["the file's header: x"]])
    store.assert_fact(item, "has", attr="last_complaint",
                      value="update was refused for 1 unmet obligation:\n- the file's header: first line")
    store.assert_fact(item, "has", attr="refused_model", value="small")
    said = truth.settle(q, item, claimed=True)
    assert said["state"] == LEARNED and said["learned"]["rules"] == ["carries_its_header"]
    assert q.open_items() == [] and q.learned_items()[0]["item"] == item
    assert q.learned_items()[0]["level"] is not None and q.learned_items()[0]["model"] == "small"
    # Intention: a unit nothing has tried (no complaint on record) stays open and counts its attempt as before.
    q.offer("build:projects/p/other.py", "build", "projects/p/other.py", verification="other.py exists")
    said = truth.settle(q, "work:build:projects/p/other.py", claimed=True)
    assert said["state"] == "open" and said["attempts"] == 1


def test_a_learned_unit_comes_back_when_a_models_level_on_its_rules_rises(tmp_path):
    store, q = _world(tmp_path)
    q.offer("build:projects/p/thing.py", "build", "projects/p/thing.py", verification="thing.py exists and is proven")
    item = "work:build:projects/p/thing.py"
    outputs = _graded(tmp_path, "small", [["the file's header: x"]])
    store.assert_fact(item, "has", attr="last_complaint", value="- the file's header: x\n- empty function bodies: f")
    truth.settle(q, item, claimed=True)
    was = q.learned_items()[0]["level"]
    # Nothing has moved: it stays learned.
    said = reopen.reopen_learned(q, RuleScores(outputs))
    assert said["reopened"] == 0 and q.open_items() == []
    # The model gets better at the header: it comes back, ranked by the simplest rule it failed.
    for i in range(6):
        outputs.keep("small", f"p{i}", f"better {i}", kind="build", about="g.py")
        outputs.graded_pending("small", passed=True, faults=[], how="gate", kind="build", about="g.py")
    said = reopen.reopen_learned(q, RuleScores(outputs))
    assert said["reopened"] == 1 and said["units"][0]["first"] == "carries_its_header"
    assert said["units"][0]["now"] > was
    assert [i["item"] for i in q.open_items()] == [item] and q.learned_items() == []
    rank = store.current(subject=item, attr="rank")[0]["value"]
    assert float(rank) > 0.0


def test_open_units_with_a_refusal_behind_them_are_set_down_at_once(tmp_path):
    store, q = _world(tmp_path)
    q.offer("build:projects/p/a.py", "build", "projects/p/a.py", verification="a.py exists")
    q.offer("build:projects/p/b.py", "build", "projects/p/b.py", verification="b.py exists")
    q.offer("practice:small:syntax", "practice", "skill:syntax", verification="small passes syntax")
    store.assert_fact("work:build:projects/p/a.py", "has", attr="last_complaint", value="- empty function bodies: f")
    store.assert_fact("work:practice:small:syntax", "has", attr="last_complaint", value="- empty function bodies: f")
    outputs = _graded(tmp_path, "small", [[]])
    said = reopen.reopen_learned(q, RuleScores(outputs))
    assert said["set_aside"] == 1 and said["set_aside_units"][0]["rules"] == ["no_empty_bodies"]
    left = sorted(i["item"] for i in q.open_items())
    assert left == ["work:build:projects/p/b.py", "work:practice:small:syntax"], "untried and practice stay open"
    # Intention: set down and held down — sourcing cannot raise it again while its target is unchanged.
    from warp2.work import settled
    assert settled.held_down(store, "work:build:projects/p/a.py")


def test_an_empty_answer_on_a_code_unit_is_written_down_as_the_first_rule_failed(tmp_path):
    """Intention (BUILD_LOG 911): no file to judge is the refusal "answers" — complaint, model, mistake and grade."""
    from types import SimpleNamespace
    from warp2.work.loop import Loop
    store, q = _world(tmp_path)
    q.offer("build:projects/p/thing.py", "build", "projects/p/thing.py", verification="thing.py exists")
    outputs = Outputs(tmp_path / "state")
    outputs.keep("small", "p", "nothing", kind="build", about="projects/p/thing.py")
    noted_mistakes = []
    fake = SimpleNamespace(store=store, mistakes=SimpleNamespace(note=lambda t, c: noted_mistakes.append((t, c))),
                           fleet=SimpleNamespace(outputs=outputs))
    item = {"item": "work:build:projects/p/thing.py", "kind": "build", "target": "projects/p/thing.py"}
    Loop._no_answer(fake, item, {"model": "small"})
    assert "no usable answer" in store.current(subject=item["item"], attr="last_complaint")[0]["value"]
    assert store.current(subject=item["item"], attr="refused_model")[0]["value"] == "small"
    assert noted_mistakes and RuleScores(outputs).error("small", "answers") == 1.0
    # And settle now sets the unit down as learned on "answers".
    said = truth.settle(q, item["item"], claimed=True)
    assert said["state"] == LEARNED and said["learned"]["rules"] == ["answers"]
    # A unit that is not code is left alone.
    Loop._no_answer(fake, {"item": "work:confirm:x", "kind": "confirm", "target": "x"}, {"model": "small"})
    assert store.current(subject="work:confirm:x", attr="last_complaint") == []
