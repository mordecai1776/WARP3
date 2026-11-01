# WARP2/warp2/train/tests/test_outputs.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/tests/test_outputs.py
#  Used by   : pytest.
#  Uses      : warp2/train/outputs.py, warp2/train/outputs_web.py,
#              warp2/train/outputs_backfill.py, warp2/models/fleet.py,
#              warp2/make/judges.py, warp2/train/held_out.py,
#              warp2/work/loop.py (Loop._grade_write), warp2/train/
#              training_blocks.py, warp2/store/store.py (temp folders only).
#  Description:
#    Nothing a model says is thrown away: every answer is kept as it is
#    given, graded by the gate, the judges (weighted by competence) or a
#    check with every fault, and taken into the training web in the KG
#    once. The journals' old judged writes are taken in too.
#  User intention (Andrew, 2026-09-25): "Everything every model does should
#    be kept as training the fails can be just as important as the pass."
#    "Nothing should ever be just gone from after creation."
# ============================================================================
from __future__ import annotations

import json
from types import SimpleNamespace

from warp2.make.judges import Judges
from warp2.make.ledger import make_ledger
from warp2.models.fleet import Fleet
from warp2.store.store import Store
from warp2.train.outputs import GRADED, KEPT, Outputs, output_id
from warp2.train.outputs_backfill import UNKNOWN, Backfill
from warp2.train.outputs_web import OutputsWeb, block_id
from warp2.train.training_blocks import TrainingBlockIngestor
from warp2.work.loop import Loop


def _outputs(tmp_path):
    """Intention: a fresh record in a temp state folder."""
    Outputs._open.clear()
    return Outputs.for_state(tmp_path / "state")


def test_every_answer_the_fleet_gives_is_kept(tmp_path):
    outputs = _outputs(tmp_path)
    from warp2.store.tagnet import TagNet
    fleet = Fleet(TagNet(Store(tmp_path / "fleet")))
    fleet.enlist("m1", lambda prompt: "def f():\n    return 1\n")
    fleet.outputs = outputs
    assert fleet.ask("m1", "write f") == "def f():\n    return 1\n"
    kept = outputs.rows(KEPT)
    assert len(kept) == 1 and kept[0]["model"] == "m1"
    assert outputs.evidence.text(kept[0]["answer"]).startswith("def f()")
    assert outputs.evidence.text(kept[0]["prompt"]) == "write f"
    print("\n  [OK] the answer was kept the moment it was given, prompt and answer both")


def test_a_refused_write_grades_every_answer_that_made_it_with_every_fault(tmp_path):
    outputs = _outputs(tmp_path)
    for part in ("part one", "part two"):
        outputs.keep("m1", "p", part)
    host = SimpleNamespace(fleet=SimpleNamespace(outputs=outputs))
    said = {"outcome": "refused",
            "said": "build was refused for 2 unmet obligations:\n- uses names it never imports: Sprite\n- tests contain no assertion"}
    Loop._grade_write(host, {"model": "m1"}, {"kind": "build"}, "projects/x.py", said, {})
    grades = outputs.rows(GRADED)
    assert len(grades) == 2 and all(g["passed"] is False for g in grades)
    assert grades[0]["faults"] == ["uses names it never imports: Sprite", "tests contain no assertion"]
    assert outputs.pending["m1"] == []
    print("\n  [OK] a refused file: both answers that made it kept as fails, with both faults by name")


def test_the_judged_work_and_every_judge_are_graded(tmp_path):
    outputs = _outputs(tmp_path)

    class Judging:
        outputs = None

        def names(self, kind=""):
            return ["a", "b", "c"]

        def ask(self, model, prompt):
            said = {"a": json.dumps({"score": 0.9, "right": True, "why": "fine"}),
                    "b": json.dumps({"score": 0.3, "right": False, "why": "wrong"}),
                    "c": "We are given a task and I think about it at length"}[model]
            self.outputs.keep(model, prompt, said)
            return said
    fleet = Judging()
    fleet.outputs = outputs
    verdict = Judges(fleet, make_ledger(tmp_path)).judge("task", "x.py", "the work", [], maker="m", everyone=True)
    grades = {g["id"]: g for g in outputs.rows(GRADED)}
    work = grades[output_id("m", "the work")]
    assert work["how"] == "judges" and work["score"] == verdict["score"] and set(work["by"]) == {"a", "b"}
    unread = [g for g in grades.values() if g.get("faults") == ["its judgement could not be read"]]
    assert len(unread) == 1
    near = grades[output_id("a", json.dumps({"score": 0.9, "right": True, "why": "fine"}))]
    assert 0.0 <= near["score"] <= 1.0
    print(f"\n  [OK] the work graded {work['score']} by the judges' weight; each judge graded against it, "
          f"the unreadable one as a fail")


def test_a_held_out_answer_is_graded_by_how_far_it_got(tmp_path):
    from warp2.train.held_out import HeldOutBench
    outputs = _outputs(tmp_path)
    outputs.keep("cand", "job", "an answer")
    bench = HeldOutBench(tmp_path, tmp_path / "state")
    bench.outputs, bench.model = outputs, "cand"
    bench._grade({"gate_passed": True, "test_passed": False, "test_said": "assert 1 == 2 failed",
                  "kind": "test", "target": "t.py"}, ["one", "two", "three", "four"])
    grade = outputs.rows(GRADED)[0]
    assert grade["score"] == 0.5 and grade["passed"] is False and len(grade["faults"]) == 5
    print("\n  [OK] half way (gate yes, test no): score 0.5, all four faults and the test's words kept")


def test_the_record_goes_into_the_training_web_once(tmp_path):
    outputs = _outputs(tmp_path)
    oid = outputs.keep("m1", "p", "answer")
    outputs.graded(oid, passed=False, faults=["no assertion"], how="gate")
    store = Store(tmp_path / "state")
    web = OutputsWeb(tmp_path / "state", TrainingBlockIngestor(tmp_path / "state", store), store)
    first = web.turn()
    assert (first["lines"], first["blocks"]) == (2, 1) and first["grade_facts"] >= 3
    assert store.current(subject=f"block:{block_id(oid)}", attr="faults")[0]["value"] == "no assertion"
    assert web.turn()["lines"] == 0
    print(f"\n  [OK] one answer, one block in the web; its fail and fault on the block; nothing taken twice")


def test_the_journals_old_writes_are_taken_in_once(tmp_path):
    state = tmp_path / "state"
    (state / "journals").mkdir(parents=True)
    rows = [{"verb": "write_file", "outcome": "refused", "content": "x = 1\n", "work_kind": "build",
             "target": "projects/a.py", "stamp": {"model": ""},
             "error": "build was refused for 1 unmet obligation:\n- tests contain no assertion"},
            {"verb": "write_file", "outcome": "ok", "content": "y = 2\n", "work_kind": "build",
             "target": "projects/b.py", "stamp": {"model": ""}}]
    (state / "journals" / "continuous.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    _outputs(tmp_path)
    said = Backfill(state).run()
    assert said == {"did": "taken in", "taken": 2, "refused": 1}
    grades = Outputs.for_state(state).rows(GRADED)
    assert grades[0]["faults"] == ["tests contain no assertion"] and grades[1]["passed"] is True
    assert Outputs.for_state(state).rows(KEPT)[0]["model"] == UNKNOWN
    assert Backfill(state).run()["did"] == "nothing"
    print("\n  [OK] the journals' refused and accepted writes taken in once, with their faults")


def test_a_graded_answer_is_an_outcome_in_the_action_web(tmp_path):
    from warp2.store.procedural import ProceduralMemory
    outputs = _outputs(tmp_path)
    store = Store(tmp_path / "state")
    memory = ProceduralMemory(store)
    good = outputs.keep("a", "p", "judgement one", kind="judge:task")
    bad = outputs.keep("b", "p", "judgement two", kind="judge:task")
    built = outputs.keep("m", "p", "a file", kind="build")
    tested = outputs.keep("m", "p", "a test", kind="test")
    outputs.graded(tested, passed=True, how="gate")
    outputs.graded(good, passed=True, how="judges")
    outputs.graded(bad, passed=False, faults=["its judgement could not be read"], how="judges")
    outputs.graded(built, passed=False, faults=["no assertion"], how="gate")
    said = OutputsWeb(tmp_path / "state", TrainingBlockIngestor(tmp_path / "state", store), store, memory).turn()
    graph = memory.get("action:answer:judge:task")
    assert said["actions"] == 3 and graph is not None
    edges = {e.target: e for e in graph.outgoing("give_the_answer")}
    assert edges["accepted"].success_count == 1 and edges["not_accepted"].failure_count == 1
    assert "judgement" in " ".join(edges["not_accepted"].failure_terms) or edges["not_accepted"].pitfalls
    assert memory.get("action:answer:build") is not None, "build had no action graph at all; now it has one"
    assert memory.get("action:answer:test") is None, "test is the loop's to record, not counted twice"
    print("\n  [OK] two judgements (one accepted, one not) and a refused build, each on its own small action "
          "graph; the test left to the loop's graph")


def test_a_pass_teaches_its_answer_and_a_fail_teaches_judging_it_never_copying(tmp_path):
    from warp2.train.outputs_rows import OutputsRows
    from warp2.train.weights import Weighing
    outputs = _outputs(tmp_path)
    good = outputs.keep("m", "write add", "def add(a, b):\n    return a + b\n", kind="build", about="p/add.py")
    bad = outputs.keep("m", "write sub", "def sub(a, b):\n    pass\n", kind="build", about="p/sub.py")
    outputs.keep("m", "say hi", "hi")  # never graded: kept, not trained on yet
    outputs.graded(good, passed=True, score=0.9, how="judges")
    outputs.graded(bad, passed=False, faults=["function body is empty"], how="gate")
    outputs.graded(bad, score=0.2, how="judges")
    rows = {r["output"]: r for r in OutputsRows(tmp_path / "state").examples()}
    assert set(rows) == {good, bad}
    assert rows[good]["instruction"] == "write add" and "return a + b" in rows[good]["response"]
    assert "was not accepted" in rows[bad]["instruction"] and "pass" in rows[bad]["instruction"]
    assert "def sub" not in rows[bad]["response"], "a failed answer is never the thing taught"
    assert "- function body is empty" in rows[bad]["response"] and "Score: 0.20" in rows[bad]["response"]
    weigh = Weighing(None)
    assert weigh.by_temp(rows[good]) > 1.0 and weigh.by_temp(rows[bad]) > 1.0
    assert weigh.by_temp({"temp_weight": 0.1}) < 1.0 and weigh.by_temp({}) == 1.0
    print("\n  [OK] the pass teaches its answer (weight up for 0.9); the fail teaches its score and fault, "
          "its code never the target; the ungraded one waits")


def test_a_new_grade_moves_the_training_plan_so_it_can_buy_a_round(tmp_path):
    from warp2.train.runner import TrainingRunner
    outputs = _outputs(tmp_path)
    runner = TrainingRunner(tmp_path / "state")
    before = runner.plan_training("gate_compliance")["dataset_fingerprint"]
    outputs.graded(outputs.keep("m", "p", "a"), passed=False, faults=["x"], how="gate")
    after = runner.plan_training("gate_compliance")
    assert after["graded_answers"] == 1 and after["dataset_fingerprint"] != before
    print("\n  [OK] one new grade moved the plan's fingerprint, so the loop will train on it")
