# WARP3/warp2/work/tests/test_loop.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/tests/test_loop.py
#  Used by   : pytest.
#  Uses      : warp2/work/loop.py and everything it assembles.
#  Description:
#    The first real runs. A pass over a real tree, through the real pathway,
#    with a real store — and every stated exit taken at least once.
#  User intention (Andrew):
#    NO DAEMONS, as amended. The test that matters most here is the one that
#    proves no step of a pass escaped the door: every action a pass takes is in
#    the journal, and the journal is the whole of what happened.
# ============================================================================
from __future__ import annotations

import pytest

from warp2.work import loop as loop_mod
from warp2.work import truth
from warp2.util import sha256_hex
from warp2.work.loop import Loop


def _tree(tmp_path):
    root = tmp_path / "tree"
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "thing.py").write_text(
        "# Intention: hold the shrink guard.\n"
        "def hold(n):\n"
        "    return max(1, n)\n",
        encoding="utf-8")
    return root


def _loop(tmp_path, worker=None, run_id="loop"):
    return Loop(_tree(tmp_path), tmp_path / "state", run_id=run_id, worker=worker)


def test_a_pass_runs_and_writes_itself_down(tmp_path):
    """THE FIRST REAL RUN.

    Intention: nothing had ever gone through the pathway. This is the pass —
    index, derive, take, contextualise — and the proof is the journal, not the
    return value.
    """
    machine = _loop(tmp_path)
    report = machine.pass_once(index=True)
    assert report["indexed"] > 0
    assert report["derived"]["offered"] > 0
    assert report["item"].startswith("work:")
    verbs = [entry["verb"] for entry in machine.pathway.entries()]
    assert "index_tree" in verbs and "derive_work" in verbs and "build_context" in verbs


def test_no_step_of_a_pass_escapes_the_door(tmp_path):
    """NO DAEMONS, MADE MECHANICAL.

    Intention: the law is that nothing runs outside the one guarded pathway.
    A guard that records every action it is shown must therefore see the same
    list the journal holds — if a step went around the door, the two disagree.
    """
    seen = []
    machine = Loop(_tree(tmp_path), tmp_path / "state", run_id="guarded",
                   guard=lambda action: seen.append(action["verb"]),
                   worker=lambda item, sliced: {"did": item["item"]})
    machine.pass_once(index=True)
    journalled = [entry["verb"] for entry in machine.pathway.entries()
                  if entry["verb"] != "unconfirmed_from_earlier_run"]
    assert seen == journalled


def test_the_worker_saying_ok_does_not_close_the_unit(tmp_path):
    # Intention: the loop passes the worker's outcome as a CLAIM. A body that
    # ran cleanly and changed nothing never closes the unit as done.
    # Intention (BUILD_LOG 914, Andrew: "A and B, or some sort of hybrid"): an attempt that gave no usable
    # answer is a failed attempt — the unit is set aside as learned-from (not done, not open), and comes back
    # when the model's score rises (reopen_learned).
    machine = _loop(tmp_path, worker=lambda item, sliced: {"did": "nothing at all"})
    report = machine.pass_once(index=True)
    assert report["did"] == "ok"
    assert report["settled"]["passed"] is False
    assert report["settled"]["state"] in ("open", "learned") and report["settled"]["state"] != "done"


def test_a_worker_that_closes_the_gap_closes_the_unit(tmp_path):
    """Intention: the other half of the same rule. The unit closes because the
    store now answers the question differently, and the ledger moves."""
    machine = _loop(tmp_path)

    def worker(item, sliced):
        # Intention: close the gap the item was actually raised for. A worker
        # that always does the same thing would prove nothing about the check.
        if item["kind"] == "test":
            machine.store.assert_fact(item["target"], "has", attr="verified_by",
                                      value="tests/test_thing.py::test_it_holds")
        elif item["kind"] == "connect":
            machine.store.assert_fact("pkg/caller.py", "depends_on", item["target"])
        return {"did": f"closed a {item['kind']} gap"}

    machine.worker = worker
    report = machine.pass_once(index=True)
    assert report["settled"]["state"] == "done"
    assert report["ledger"]["done"] == 1


def test_a_run_stops_for_a_stated_reason(tmp_path):
    # Intention: "it stopped" is not an answer anybody can act on. Every exit
    # has a name, and the name is in the report.
    #
    # WHICH name is not the claim, and pinning one made this test a statement
    # about scheduling instead: units take turns now (2026-09-04), so a short
    # run on a small tree reaches "nothing left" where it used to reach "no
    # progress". Both are named exits and both are correct; an unnamed one is
    # the defect.
    machine = _loop(tmp_path, worker=lambda item, sliced: {"did": "nothing"})
    result = machine.run(passes=6)
    assert result["passes"] <= 6
    assert result["reason"].startswith(("no progress in", "no open work",
                                        "ALL_STOP", "took the"))


def test_the_human_stop_ends_a_run_wherever_it_is(tmp_path):
    """Intention: ALL_STOP is the control surface, and it is checked before a
    pass as well as inside every action. A run that has begun still stops."""
    machine = _loop(tmp_path, worker=lambda item, sliced: {"did": "nothing"})
    machine.pathway.stop.raise_stop("Andrew said so")
    try:
        result = machine.run(passes=3)
        assert result["passes"] == 0
        assert result["reason"] == "ALL_STOP is raised"
    finally:
        machine.pathway.stop.clear()


def test_a_run_stops_when_there_is_nothing_left_to_do(tmp_path):
    # Intention: an empty queue is a real ending, not an idle spin. It is named
    # separately from no-progress because they call for different responses.
    machine = Loop(tmp_path / "empty-tree", tmp_path / "state", run_id="empty")
    (tmp_path / "empty-tree").mkdir()
    result = machine.run(passes=3, index_first=True)
    assert result["reason"] == "no open work"
    assert result["passes"] == 1


def test_the_ceiling_on_passes_is_real(tmp_path, monkeypatch):
    """Intention: a stated ceiling can be argued with; an absent one is a
    promise nobody made. Asked for more than the ceiling, the loop takes the
    ceiling and says that is what it did."""
    monkeypatch.setattr(loop_mod, "MAX_PASSES", 1)
    machine = _loop(tmp_path, worker=lambda item, sliced: {"did": "nothing"})
    result = machine.run(passes=50)
    assert result["passes"] == 1
    assert result["reason"] == "took the 1 passes it was asked for"


def test_the_ledger_is_what_the_run_reports(tmp_path):
    """THE AUDIT'S SECOND RULE, IN THE LOOP ITSELF.

    Intention: a change is only an improvement if the scoreboard moves. The run
    reports the ledger before and after and the difference between them, so a
    run that closed nothing cannot read as a busy one.
    """
    machine = _loop(tmp_path, worker=lambda item, sliced: {"did": "nothing"})
    result = machine.run(passes=3)
    assert result["before"]["done"] == 0
    # A worker that does nothing cannot close a gap. Anything that DID close
    # closed because its own condition came true — `describe` work is decided
    # by code, not by this worker — and the ledger has to account for it either
    # way: before, after, and the difference, with no way to report motion that
    # did not happen.
    assert result["closed"] == result["after"]["done"] - result["before"]["done"]
    assert result["after"]["open"] > 0


def test_the_reading_used_is_judged_by_how_the_work_went(tmp_path):
    """THE TAG NETWORK REFINING ITSELF, ON A REAL UNIT.

    Intention: Andrew — "well use and how well it did". The pass picks a
    reading by weight, and afterwards the reading carries the outcome of the
    work it informed. One pass must move exactly the reading that was used.
    """
    machine = _loop(tmp_path, worker=lambda item, sliced: {"did": "nothing"})
    before = {name.name: machine.tagnet.weight(name.name, "context")
              for name in machine.tagnet.configurations()}
    report = machine.pass_once(index=True)
    assert report["reading"] in before
    after = machine.tagnet.weight(report["reading"], "context")
    assert after != before[report["reading"]]
    untouched = [n for n in before if n != report["reading"]]
    assert machine.tagnet.weight(untouched[0], "context") == before[untouched[0]]


# Intention: the rule under test is "the slice is about the work's target",
# and a literal string would only restate today's fixture. Asked of the queue,
# so the test moves with the data rather than with a copy of it.
def report_target(machine, item: str) -> str:
    """Intention: the target the queue holds for a work item, open or closed as learned (2026-11-21: a failed attempt
    settles as "learned" since BUILD_LOG 911, so the item is no longer among the open ones; its target is the object
    of its "derives" fact)."""
    for row in machine.queue.open_items():
        if row["item"] == item:
            return str(row.get("target") or item)
    derived = machine.store.current(subject=item, relation="derives")   # the target, as the queue wrote it at offer
    if derived:
        return str(derived[0]["object"])
    facts = machine.store.current(subject=item, attr="target")
    return str(facts[0]["value"]) if facts else item


def test_the_worker_is_handed_the_context_as_lines(tmp_path):
    """Intention: the slice is rendered once, by the loop, because that is the
    form it is actually read in and the shape should be one decision.

    The worker's answer is read from what it RETURNS, not from anything it
    touched: the worker's body is the one step that runs in a supervised child,
    so what it did to this process's memory did not happen here. That is the
    trade isolation makes, and a test that forgot it would pass by accident.
    """
    machine = _loop(tmp_path, worker=lambda item, sliced: {"saw": sliced.get("text", "")[:60]})
    report = machine.pass_once(index=True)
    assert report["did"] == "ok"
    entry = [e for e in machine.pathway.entries() if e["verb"] == "do_work"][0]
    assert entry["value"]["saw"].startswith("# context for ")
    # AND IT IS ABOUT THE WORK'S SUBJECT, NOT ITS TICKET. This line used to
    # read `# context for work:` and passed for two days while the model on the
    # other end was handed forty facts of queue bookkeeping — when it was
    # raised, its rank, how many attempts it had had — and nothing whatever
    # about the code it was asked to write a test for. Measured on the
    # 2026-08-31 run: 60 attempts, 0 closed, every one importing a module named
    # `Artifact` that has never existed here. The header names the thing.
    assert not entry["value"]["saw"].startswith("# context for work:")
    assert report["focus"] == report_target(machine, report["item"])


def test_refinement_fires_when_a_unit_closes_not_on_a_timer(tmp_path):
    """Intention: a term only goes empty when something was invalidated, and
    two terms only become identical when something changed what they cover. A
    unit closing is when both may just have happened, so that is when this
    runs — through the door, with an entry to show for it."""
    machine = _loop(tmp_path)

    def worker(item, sliced):
        # Intention: THE UNIT HAS TO ACTUALLY CLOSE. This test used to hand in
        # a worker that did nothing and still expect the trigger to fire, and
        # it passed — because the emission read "was anything settled" rather
        # than "did anything close". Closing the gap here is what makes the
        # test about the sentence in its own name.
        if item["kind"] == "test":
            machine.store.assert_fact(item["target"], "has", attr="verified_by",
                                      value="tests/test_thing.py::test_it_holds")
        elif item["kind"] == "connect":
            machine.store.assert_fact("pkg/caller.py", "depends_on", item["target"])
        return {"did": f"closed a {item['kind']} gap"}

    machine.worker = worker
    report = machine.pass_once(index=True)
    assert report["settled"]["state"] == "done"
    # WHAT FOLLOWS WHAT IS DECLARED ON THE THING, not driven by the loop. The
    # unit closing is the event; refinement, the proof recheck, the rerank and
    # the tidy of action memory are hung on it, and the energy is the unit that
    # closed.
    #
    # `refine_procedural` joined this list on 2026-09-10 and this line was not
    # moved with it, so the suite went red on a change that was correct. It
    # belongs here for the same reason `refine` does: a unit closing is when a
    # procedure has just gained an outcome, which is the only moment its shape
    # is worth reconsidering — and it is the ONLY moment action memory writes
    # anything at all, because recording an outcome deliberately writes nothing.
    assert report["fired"]["trigger"] == "on_close"
    assert report["fired"]["admitted"] is True
    assert set(report["fired"]["fired"]) == {"refine", "recheck_proofs", "rerank",
                                             "refine_procedural"}
    assert report["fired"]["failed"] == []
    assert "refine_terms" in [entry["verb"] for entry in machine.pathway.entries()]


def test_a_pass_that_settled_nothing_buys_no_follow_on(tmp_path):
    """Intention: the energy is a real reason bringing its own fuel. A pass that
    closed nothing has no reason to make anything else happen, and a cascade
    that fires anyway is a loop with extra steps."""
    root = tmp_path / "tree"
    (root / "pkg").mkdir(parents=True)
    machine = Loop(root, tmp_path / "state", run_id="quiet")
    report = machine.pass_once(index=False)
    assert report["item"] == ""
    assert report["fired"] == {}


def test_a_pass_says_how_much_of_the_store_the_network_can_find(tmp_path):
    # Intention: the number that says whether the overgraph is doing its job. A
    # layer covering a third of the store will fail two searches in three, and
    # a loop that never reports it is a loop nobody can catch at it.
    machine = _loop(tmp_path, worker=lambda item, sliced: {"did": "nothing"})
    report = machine.pass_once(index=True)
    assert "covered" in report["coverage"] or report["coverage"] != {}


def test_ranks_move_when_the_evidence_moves(tmp_path):
    """Intention: not on a timer. Once a kind of work has a done-rate that is
    changing, the items already waiting should feel it without being raised
    again — and the move is recorded with its reason."""
    machine = _loop(tmp_path, worker=lambda item, sliced: {"did": "nothing"})
    machine.run(passes=8)
    machine.rerank()
    reasons = machine.store.current(attr="rank_reason")
    assert all("progress moved" in fact["value"] for fact in reasons)


def test_the_worker_is_told_the_rules_it_will_be_judged_by(tmp_path):
    """THE GATE'S CENTRAL IDEA, CLOSED IN THE LOOP.

    Intention: WARP's most expensive failure was a correct rule stated in one
    place and checked in another — the gate said "test does not import artifact
    module" 23 times to a model that had never been shown that requirement.
    Here one context is built per unit and used for BOTH the telling and the
    judging, so there is no path by which they can be about different things.
    """
    machine = _loop(tmp_path, worker=lambda item, sliced: {"told": sliced.get("obligations", "")})
    report = machine.pass_once(index=True)
    entry = [e for e in machine.pathway.entries() if e["verb"] == "do_work"][0]
    told = entry["value"]["told"]
    assert told.startswith("1. ")
    # Every line the gate can refuse for is a line the worker was shown.
    from warp2.gate.contracts import contract_for
    contract = contract_for(entry["work_kind"])
    for clause in contract.clauses:
        assert clause.line(entry["context"]) in told


def test_the_gate_refuses_work_that_breaks_its_contract(tmp_path):
    """Intention: the gate is the DEFAULT guard, not something a caller
    remembers to pass. A worker that writes an empty function is refused at the
    door, and the refusal is a recorded outcome with every unmet obligation in
    it — not a crash, and not a silent pass."""
    def lazy(item, sliced):
        return {"content": "def hold(n):\n    pass\n"}

    machine = _loop(tmp_path)
    machine.worker = lazy
    # The worker's answer is not what is judged; what is judged is the action,
    # so the loop declares the content on the action itself.
    verdict = machine.gate.judge({
        "work_kind": "build", "target": "pkg/thing.py",
        "content": "def hold(n):\n    pass\n"})
    assert verdict["accepted"] is False
    assert any("empty function bodies" in issue for issue in verdict["issues"])


def test_a_pass_reports_the_gates_own_standing(tmp_path):
    # Intention: WARP's acceptance rate fell from 42% to 6% over eleven days
    # and nothing reported it. A pass says where the gate stands, every time.
    machine = _loop(tmp_path, worker=lambda item, sliced: {"did": "nothing"})
    report = machine.pass_once(index=True)
    assert set(report["gate"]) >= {"clauses", "unpassable", "inert",
                                   "unactionable", "judged", "accepted"}


def test_a_test_unit_closes_only_when_its_test_actually_runs_and_passes(tmp_path):
    """THE HONEST CLOSE, END TO END.

    Intention: the `test` kind's check asks the store whether anything verifies
    the target, and the only thing that puts that fact there is a real run
    bound to real bytes. A worker that writes a working test closes its unit;
    the same worker writing `assert True` does not, because the gate refuses
    the file before it is ever run.
    """
    root = tmp_path / "tree"
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "shrink.py").write_text(
        "# Intention: hold the shrink guard at one.\n"
        "def hold(number):\n"
        "    return max(1, number)\n", encoding="utf-8")

    def worker(item, sliced):
        (root / "pkg" / "test_shrink.py").write_text(
            "import shrink\n\n"
            "def test_the_shrink_guard_holds_at_one():\n"
            "    assert shrink.hold(0) == 1\n", encoding="utf-8")
        return {"test": "pkg/test_shrink.py"}

    machine = Loop(root, tmp_path / "state", run_id="proving", worker=worker)
    machine.store.assert_fact("pkg/shrink.py", "has", attr="user_intention",
                              value="hold the shrink guard at one")
    for _ in range(6):
        report = machine.pass_once(index=(machine.passes_taken == 0))
        if report["proved"].get("outcome"):
            break
    assert report["proved"]["outcome"] == "passed"
    assert report["settled"]["state"] == "done"
    assert machine.store.current(subject="pkg/shrink.py", attr="verified_bytes")


def test_a_proof_stops_being_true_when_the_file_moves(tmp_path):
    # Intention: WARP never looked at its receipts again, so an edited file
    # still read as verified and the loop would never raise work for it.
    root = tmp_path / "tree"
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "shrink.py").write_text("def hold(n):\n    return max(1, n)\n",
                                            encoding="utf-8")
    (root / "pkg" / "test_shrink.py").write_text(
        "import shrink\n\ndef test_the_guard_holds():\n    assert shrink.hold(0) == 1\n",
        encoding="utf-8")
    machine = Loop(root, tmp_path / "state", run_id="drift")
    assert machine.proof.check("pkg/shrink.py", "pkg/test_shrink.py")["passed"] is True
    assert machine.recheck_proofs() == {"checked": 1, "still_true": 1, "dropped": 0}

    (root / "pkg" / "shrink.py").write_text("def hold(n):\n    return max(2, n)\n",
                                            encoding="utf-8")
    assert machine.recheck_proofs() == {"checked": 1, "still_true": 0, "dropped": 1}
    assert machine.store.current(subject="pkg/shrink.py", attr="verified_by") == []


def test_the_worker_returns_what_it_wants_written_and_the_loop_puts_it_down(tmp_path):
    """THE WHOLE CHAIN, IN ONE TEST.

    Intention: the worker returns content; the gate judges that exact content
    against the obligations the worker was shown; the gateway refuses a path
    this kind may not write, keeps the previous bytes and confirms the new ones
    by looking. The worker never touches disk — which is also the only
    arrangement that works, because its body runs in a supervised child and a
    child's writes to this process's record did not happen here.
    """
    root = tmp_path / "tree"
    (root / "projects").mkdir(parents=True)
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "thing.py").write_text(
        "# Intention: hold the shrink guard.\ndef hold(n):\n    return max(1, n)\n",
        encoding="utf-8")

    def worker(item, sliced):
        return {"files": {"projects/made.py":
                          "def hold(number):\n    return max(1, number) + 1\n"}}

    machine = Loop(root, tmp_path / "state", run_id="writing", worker=worker)
    report = machine.pass_once(index=True)
    assert [entry["outcome"] for entry in report["wrote"]] == ["written"]
    assert (root / "projects" / "made.py").exists()
    assert machine.writes.versions("projects/made.py")


def test_the_gate_stops_bad_content_at_the_door_before_it_is_written(tmp_path):
    # Intention: the refusal happens at the door, so nothing reaches disk and
    # the record says why. A refused write is a result, not a crash.
    root = tmp_path / "tree"
    (root / "projects").mkdir(parents=True)
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "thing.py").write_text(
        "# Intention: hold the shrink guard.\ndef hold(n):\n    return max(1, n)\n",
        encoding="utf-8")

    def lazy(item, sliced):
        return {"files": {"projects/made.py": "def hold(n):\n    pass  # TODO: later\n"}}

    machine = Loop(root, tmp_path / "state", run_id="refusing", worker=lazy)
    report = machine.pass_once(index=True)
    assert [entry["outcome"] for entry in report["wrote"]] == ["refused"]
    assert not (root / "projects" / "made.py").exists()
    refusal = [e for e in machine.pathway.entries() if e["verb"] == "write_file"][0]
    assert refusal["outcome"] == "refused"
    assert "empty function bodies" in refusal["error"]


def test_an_area_of_a_project_is_built_and_the_unit_closes(tmp_path):
    """THE WHOLE SYSTEM, POINTED OUTWARD, IN ONE TEST.

    Intention: this is the thing WARP3 exists to do, and every piece is in the
    path — a project states an area and what it is for; sourcing raises it as
    build work above everything else; the loop tells the worker the obligations
    it will be judged by; the gate judges the content against them, including
    whether it realises the intention; the write gateway refuses a forbidden
    path and keeps the previous bytes; and the unit closes because the file is
    on disk, not because anybody said it was.
    """
    root = tmp_path / "tree"
    root.mkdir()
    machine = Loop(root, tmp_path / "state", run_id="apex")
    machine.projects.open("APEX", intention="the architecture")
    made = machine.projects.add_area(
        "APEX", "Shrink Guard", "hold the shrink number at one")

    def worker(item, sliced):
        # A stand-in for a model: it writes something that realises the stated
        # intention, using the intention's own words, as the obligations ask.
        # Intention: with the header this tree requires on every file (#126),
        # in the tree's own form, and a note on its one part — the gate's
        # rule is the tree's rule since fix 7.2 (2026-10-15).
        return {"files": {item["target"]:
                          f"# WARP3/{item['target']}\n"
                          "#\n"
                          f"#  Pathway   : WARP3/{item['target']}\n"
                          "#  Used by   : nothing yet.\n"
                          "#  Uses      : nothing.\n"
                          "#  Description: holds the shrink number at one.\n"
                          "#  User intention: hold the shrink number at one.\n"
                          "def hold(shrink_number):\n"
                          '    """Intention: the shrink number is held at one."""\n'
                          "    return max(1, shrink_number)\n"}}

    machine.worker = worker
    report = machine.pass_once(index=False)
    assert report["item"].endswith(made["artifact"])
    assert [entry["outcome"] for entry in report["wrote"]] == ["written"]
    assert (root / made["artifact"]).is_file()
    assert report["settled"]["state"] == "open"
    assert not machine.projects.realised(made["artifact"])
    assert machine.projects.state("APEX")["built"] == 1
    # Intention: and the proof is asked for at once, ahead of the build, so
    # the next pass writes the test instead of rebuilding the file (2026-09-24).
    asked = report["proof_asked"]
    assert asked["offered"] is True
    unit = f"work:test:{asked['subject']}"
    assert machine.store.current(subject=unit, attr="state")[0]["value"] == "open"
    assert float(machine.store.current(subject=unit, attr="rank")[0]["value"]) > 0.8
    # Intention: asked once — building again does not raise a second proof.
    from warp2.work.prove_next import after_build
    assert after_build(machine.store, machine.queue, made["artifact"])["offered"] is False


def test_a_model_that_writes_the_wrong_thing_does_not_close_the_area(tmp_path):
    """Intention: the first file WARP ever built passed every clause and had
    nothing to do with what it was for. The intention travels to the artifact,
    the obligation is stated to the worker, and the gate refuses the file that
    ignores it — so the area stays open, which is the truth."""
    root = tmp_path / "tree"
    root.mkdir()
    machine = Loop(root, tmp_path / "state", run_id="wrong")
    machine.projects.open("APEX", intention="the architecture")
    machine.projects.add_area("APEX", "Input Representation",
                              "convert arbitrary modalities into fixed representations")

    def elsewhere(item, sliced):
        return {"files": {item["target"]:
                          "import hashlib\n\n"
                          "def digest_of_myself():\n"
                          "    return hashlib.sha256(b'').hexdigest()\n"}}

    machine.worker = elsewhere
    report = machine.pass_once(index=False)
    assert [entry["outcome"] for entry in report["wrote"]] == ["refused"]
    # Intention (2026-11-21): a failed attempt now settles as "learned" (Andrew 2026-10-29, BUILD_LOG 911 - closed as
    # learned from, raised again when a model's score on its kind rises), never as done.
    assert report["settled"]["state"] == "learned"
    assert machine.projects.state("APEX")["built"] == 0
    refusal = [e for e in machine.pathway.entries() if e["verb"] == "write_file"][0]
    assert "does not mention what it is for" in refusal["error"]


def test_a_unit_code_can_do_is_done_without_a_model(tmp_path):
    """THE 0.9% DEFECT, CLOSED AT ITS OTHER DOOR.

    Intention: WARP recorded which kinds of work were decidable without a model
    and then had nothing that decided them, so those units could only ever be
    attempted and set down. Here the loop has no worker at all and still closes
    one, because the kind's own contract says it does not need one.
    """
    root = tmp_path / "tree"
    (root / "pkg").mkdir(parents=True)
    machine = Loop(root, tmp_path / "state", run_id="handy")
    assert machine.worker is None
    # A subject that arrived through a RELATION, which is the class that needs
    # describing: the store distils an ATTRIBUTE into the tag network the
    # moment it is written, so a thing with one is already findable.
    machine.store.assert_fact("pkg/hidden.py", "defines", "pkg/hidden.py::run")

    closed = 0
    for _ in range(8):
        report = machine.pass_once(index=False)
        if report["settled"].get("state") == "done":
            closed += 1
        if machine.overgraph.terms_of("pkg/hidden.py"):
            break
    assert closed, "nothing closed, though a hand could have done it"
    assert machine.overgraph.terms_of("pkg/hidden.py")
    assert machine.queue.ledger()["done"] == closed


def test_a_need_is_looked_into_and_the_unit_closes(tmp_path):
    """RESEARCH, END TO END, THROUGH THE LOOP.

    Intention: a stated intention raises a need; sourcing sees it; a hand goes
    and looks because looking is code rather than a model; the source is
    checked before it counts; and the unit closes because the need is no longer
    open — answered or set down, because both are real answers.
    """
    root = tmp_path / "tree"
    (root / "pkg").mkdir(parents=True)
    page = {"url": "https://arxiv.org/abs/2511.09803",
            "text": "Retrieval as a decision, measured. " * 40}
    machine = Loop(root, tmp_path / "state", run_id="research",
                   fetch=lambda question: [page])
    machine.store.assert_fact("pkg/thing.py", "has", attr="user_intention",
                              value="hold the shrink guard at one")
    machine.needs.raise_need("pkg/thing.py",
                             "does retrieving always beat retrieving sometimes")

    closed = False
    for _ in range(8):
        report = machine.pass_once(index=False)
        if report["item"].startswith("work:research:"):
            closed = report["settled"]["state"] == "done"
            break
    assert closed, "the research unit did not close"
    found = machine.look.findings("pkg/thing.py")
    assert len(found) == 1
    assert found[0]["sources"] == [page["url"]]
    assert found[0]["confidence"] < 1000
    assert machine.needs.standing()["answered"] == 1


def test_what_the_gate_proves_becomes_something_the_tree_knows_works(tmp_path):
    """Intention: WARP's cookbook had to be seeded by hand and then nothing was
    ever added to it by the loop that was proving things all day. A proof
    passing IS the promotion, at the one moment it is provably true."""
    machine = _loop(tmp_path, run_id="promotes")
    # The gate's own facts, written the way proof.py writes them.
    body = (machine.root / "pkg" / "thing.py").read_bytes()
    machine.store.assert_fact("pkg/thing.py", "has", attr="verified_by",
                              value="pkg/test_thing.py")
    machine.store.assert_fact(
        "pkg/thing.py", "has", attr="verified_bytes",
        value=f"{sha256_hex(body)}:{sha256_hex(b'the test')}")

    kept = machine.remember("pkg/thing.py")
    assert kept["recipe"].startswith("recipe:")
    assert machine.cookbook.body(kept["recipe"]) == body
    assert machine.cookbook.state(kept["recipe"]) == "serving"


def test_the_loop_says_why_a_proven_thing_was_not_kept(tmp_path):
    """Intention: a cookbook that silently never grows is exactly the failure
    this answers. A refusal is reported, not swallowed."""
    machine = _loop(tmp_path, run_id="refuses")
    assert machine.remember("") == {}
    said = machine.remember("pkg/thing.py")
    assert "nothing has verified" in said["not_kept"]


def test_a_recipe_counts_as_used_only_when_the_worker_says_so(tmp_path):
    """Intention: counting an offer as a use would make take-up a measure of
    how often the cookbook spoke — the number that already looked healthy in
    WARP while nothing was being reached for."""
    machine = _loop(tmp_path, run_id="counts")
    body = (machine.root / "pkg" / "thing.py").read_bytes()
    machine.store.assert_fact("pkg/thing.py", "has", attr="verified_by", value="t.py")
    machine.store.assert_fact(
        "pkg/thing.py", "has", attr="verified_bytes",
        value=f"{sha256_hex(body)}:{sha256_hex(b'the test')}")
    made = machine.remember("pkg/thing.py")["recipe"]

    offered = {"recipes": [{"recipe": made, "about": ["pkg/thing.py"],
                            "summary": "", "bytes": len(body), "served": 0}]}
    # Offered and ignored.
    assert machine.recipes_used(offered, {"value": {}}, True)["used"] == []
    # Offered and reached for.
    said = machine.recipes_used(offered, {"value": {"used_recipes": [made]}}, True)
    assert said["used"] == [made]
    # And a name it was never offered cannot be claimed.
    stolen = machine.recipes_used(offered, {"value": {"used_recipes": ["recipe:nope"]}}, True)
    assert stolen["used"] == []


def test_a_unit_of_work_is_a_test_of_the_model_that_did_it(tmp_path):
    """Intention: WARP's learned measure ran 293 times against one tag in five
    weeks because it needed a separate examination nobody built. Here the work
    itself is the test, and a hand is not scored — code that always does the
    same thing has nothing to learn."""
    machine = _loop(tmp_path, run_id="learns")
    machine.store.assert_fact("phrase:shrink guard", "derives", "pkg/thing.py")
    item = {"item": "work:one", "target": "pkg/thing.py", "kind": "describe"}

    # A hand leaves no model name, so nothing is scored.
    assert machine.learned_from(item, {"value": {"files": {}}}, {}) == {}

    said = machine.learned_from(item, {"value": {"model": "mini"}},
                                {"settled": {"passed": True}, "looked": {}})
    assert said["model"] == "mini" and said["score"] == 1000
    assert machine.learned.report()["models"] == 1


def test_a_score_comes_from_a_measurement_where_there_is_one(tmp_path):
    """Intention: ROW 7.25, which the projection built for 7.20 opened against
    THIS TREE on its first run. WARP recorded 45,533 scores taking 12 distinct
    values with 80.4% exactly 1000 — a stall that named a hung function scored
    full marks — and nothing ever said the number carried no information."""
    machine = _loop(tmp_path, run_id="sure")
    # Nothing measured: the constant stands, and says it is the constant.
    assert machine.sureness(600) == (600, "unmeasured")
    assert machine.sureness(600, measured=None) == (600, "unmeasured")
    assert machine.sureness(600, measured="not a number") == (600, "unmeasured")

    # Something measured: the measurement stands, and says where it came from.
    assert machine.sureness(600, measured=930, why="the fleet") == (930, "the fleet")
    # And zero is a reading, not a fault — the guard's floor is 1.
    assert machine.sureness(600, measured=0, why="nothing closed")[0] == 1
    assert machine.sureness(600, measured=5000, why="over")[0] == 1000


def test_nothing_finished_measures_nothing_rather_than_a_middle(tmp_path):
    """Intention: a rate with no denominator is the easiest way to sound
    certain about nothing."""
    machine = _loop(tmp_path, run_id="none")
    assert machine.queue.reliability("describe") is None
    assert machine.sureness(600, measured=machine.queue.reliability("describe"))[1] \
        == "unmeasured"


def test_the_record_of_what_closed_is_what_the_score_reads(tmp_path):
    """Intention: the confidence that a kind of work can be done is a
    measurement the record already held — done against done-plus-sunk — and
    nothing was reading it."""
    machine = _loop(tmp_path, run_id="reads")
    for index in range(3):
        machine.store.assert_fact(f"work:describe:a{index}", "has",
                                  attr="kind", value="work")
        machine.store.assert_fact(f"work:describe:a{index}", "has",
                                  attr="work_kind", value="describe")
        machine.store.assert_fact(f"work:describe:a{index}", "has",
                                  attr="state", value="done")
    machine.store.assert_fact("work:describe:b", "has", attr="kind", value="work")
    machine.store.assert_fact("work:describe:b", "has", attr="work_kind", value="describe")
    machine.store.assert_fact("work:describe:b", "has", attr="state", value="sunk")

    assert machine.queue.reliability() == 750        # three of four closed
    score, basis = machine.sureness(400, measured=machine.queue.reliability(),
                                    why="how much of this kind has closed")
    assert score == 750 and basis == "how much of this kind has closed"


def test_every_altering_action_says_where_its_score_came_from(tmp_path):
    """Intention: an action carrying NO basis at all is indistinguishable from
    one nobody thought about, which is how every score in WARP came to be a
    constant nobody questioned. Mechanical work declares itself unmeasured out
    loud rather than by omission."""
    machine = _loop(tmp_path, run_id="basis")
    machine.pass_once(index=True)
    scored = [entry for entry in machine.pathway.entries()
              if entry.get("mutating") and entry.get("score")]
    assert scored
    assert all(entry.get("basis") for entry in scored), \
        [entry["verb"] for entry in scored if not entry.get("basis")]


def test_a_unit_about_a_project_still_names_a_real_module_to_import(tmp_path):
    """THE `Artifact` THAT NEVER EXISTED, PREVENTED.

    Intention: measured on the 2026-08-31 live run. Every test unit was raised
    against `project:x`, which is not a module, so `obligation_context` set no
    artifact_module, so `imports_artifact` spoke nothing, and the work was told
    "write the test that shows the artifact works" with no artifact named. In
    sixty consecutive attempts the model imported a class called `Artifact`
    that has never existed anywhere in this tree. The gate's own most expensive
    lesson repeated on a new unit shape: an obligation that names a thing must
    carry the thing, and the thing was knowable the whole time.
    """
    machine = _loop(tmp_path)
    machine.projects.open("Pkg", intention="hold the shrink guard")
    home = machine.projects.home("Pkg")
    (home / "thing.py").write_text(
        "def hold(number):\n    return max(1, number)\n", encoding="utf-8")
    machine.indexer.index()
    machine.projects.join_homes()

    chosen = machine.artifact_of("project:pkg")
    assert chosen == "projects/pkg/thing.py"
    context = machine.obligation_context(
        {"target": "project:pkg", "kind": "test", "item": "work:test:project:pkg"})
    assert context["artifact_module"] == "thing"
    assert "hold" in context["required_names"]
    # And the obligation the work is SHOWN now carries the name, which is the
    # whole of the fix: the line and the check are one object either way, but a
    # line that names nothing cannot be complied with.
    from warp2.gate.contracts import obligations
    assert "thing" in obligations("test", context)


def test_a_test_is_never_chosen_as_the_thing_to_be_tested(tmp_path):
    """Intention: writing a test against a test is how a loop keeps busy
    without touching what it was asked to prove. Package markers are excluded
    for the same reason — an empty `__init__.py` has nothing to assert about."""
    machine = _loop(tmp_path)
    machine.projects.open("Pkg", intention="hold the shrink guard")
    home = machine.projects.home("Pkg")
    (home / "tests").mkdir(parents=True, exist_ok=True)
    (home / "__init__.py").write_text("VERSION = 1\n", encoding="utf-8")
    (home / "tests" / "test_thing.py").write_text(
        "def test_it():\n    assert 1 == 1\n", encoding="utf-8")
    machine.indexer.index()
    machine.projects.join_homes()
    assert machine.artifact_of("project:pkg") == ""


def test_the_already_proven_file_is_the_last_place_another_test_is_needed(tmp_path):
    """Intention: go where the learning is — the same rule the queue ranks by.
    An unproven module outranks a verified one by a whole order rather than by
    a tiebreak, however much the verified one defines."""
    machine = _loop(tmp_path)
    machine.projects.open("Pkg", intention="hold the shrink guard")
    home = machine.projects.home("Pkg")
    (home / "big.py").write_text(
        "def one():\n    return 1\n\ndef two():\n    return 2\n", encoding="utf-8")
    (home / "small.py").write_text("def three():\n    return 3\n", encoding="utf-8")
    machine.indexer.index()
    machine.projects.join_homes()
    assert machine.artifact_of("project:pkg") == "projects/pkg/big.py"
    machine.store.assert_fact("projects/pkg/big.py", "has",
                              attr="verified_by", value="projects/pkg/tests/test_big.py")
    assert machine.artifact_of("project:pkg") == "projects/pkg/small.py"


def test_work_that_cannot_succeed_is_set_down_before_it_costs_a_model_call(tmp_path):
    """MEASURED WASTE, CLOSED AT THE ONLY POINT IT IS FREE TO CLOSE.

    Intention: on the 2026-09-04 run `project:uhe` had no module, so "write a
    test against it" could never be satisfied. The gate refused it every time
    with "no artifact was named for this work", and the attempt cap sank it
    only after three tries — three model calls at about 130 s each, spent to
    learn something the record knew before the first one. Sourcing stopped
    RAISING work like this on 2026-08-31; this is the same question asked of
    the items that were already in the queue.
    """
    called = []

    def worker(item, sliced):
        called.append(item)
        return {"did": "something"}

    machine = _loop(tmp_path, worker=worker)
    machine.projects.open("empty", intention="a project with nothing in it")
    machine.queue.offer("test:project:empty", "test", "project:empty",
                        verification="a test exists")

    report = machine.pass_once(index=False)

    assert called == [], "the worker was never asked"
    assert "no module" in report["stopped"]
    assert report["did"] == "not attempted"
    assert report["settled"]["state"] == "sunk", "sunk is a real result, not a hidden one"


def test_a_unit_with_a_real_artifact_is_still_attempted(tmp_path):
    """Intention: the check above must not become a general excuse. It answers
    only for the case the record can settle alone, and anything it cannot
    settle goes to the doer exactly as before — a guard that quietly stops real
    work is worse than the waste it was written to prevent."""
    machine = _loop(tmp_path, worker=lambda item, sliced: {"did": "something"})
    home = machine.projects.open("real", intention="a project with a module")["home"]
    module = machine.root / home / "thing.py"
    module.parent.mkdir(parents=True, exist_ok=True)
    module.write_text("# Intention: hold the thing at one.\n"
                      "def thing(n):\n    return max(1, n)\n", encoding="utf-8")
    machine.projects.add_area("real", "thing", "hold the thing at one")
    machine.indexer.index()

    # The precise claim: the record can see a module here, so the guard has
    # nothing to say and the unit goes to whichever doer the kind calls for.
    assert machine.artifact_of("project:real") == "projects/real/thing.py"
    assert machine.cannot_succeed(
        {"kind": "test", "target": "project:real"}) == ""

    report = machine.pass_once(index=False)
    assert report.get("did") != "not attempted"
    assert "no module" not in str(report.get("stopped", ""))


def test_the_guard_only_speaks_about_test_work(tmp_path):
    """Intention: `connect` and `describe` work against a project is not asking
    for a module and must not be judged by whether one exists. Stated as its
    own case because the cheapest way to get this wrong is a check that reads
    only the target and forgets the kind."""
    machine = _loop(tmp_path, worker=lambda item, sliced: {"did": "x"})
    machine.projects.open("empty", intention="a project with nothing in it")

    assert machine.cannot_succeed(
        {"kind": "test", "target": "project:empty"}), "test work: refused"
    for kind in ("connect", "describe", "research", "build"):
        assert machine.cannot_succeed(
            {"kind": kind, "target": "project:empty"}) == "", kind
    # Concrete targets must exist too; the fixture contains this real module.
    assert machine.cannot_succeed(
        {"kind": "test", "target": "pkg/thing.py"}) == ""


def test_missing_file_is_set_down_without_inference(tmp_path):
    """Intention: stale file work must not purchase tests of nonexistent code."""
    called = []
    machine = _loop(tmp_path, worker=lambda *args: called.append(args))
    wondered = []
    machine.wonder.stuck = lambda *args: wondered.append(args)
    machine.queue.offer("test:projects/gone.py", "test", "projects/gone.py",
                        verification="a test exists")
    report = machine.pass_once(index=False)
    assert called == []
    assert wondered == []
    assert report["did"] == "not attempted"
    assert report["settled"]["state"] == "sunk"


def test_area_preflight_uses_current_artifact_and_refuses_outside_tree(tmp_path):
    """Intention: resolve canonical area paths without guessing by basename."""
    machine = _loop(tmp_path)
    machine.store.assert_fact("area:demo/core", "has", attr="artifact", value="pkg/thing.py")
    assert machine.cannot_succeed({"kind": "test", "target": "area:demo/core"}) == ""
    (machine.root / "pkg/thing.py").unlink()
    assert machine.cannot_succeed({"kind": "test", "target": "area:demo/core"})
    outside = tmp_path / "outside.py"
    outside.write_text("x = 1")
    assert machine.cannot_succeed({"kind": "test", "target": str(outside)})


def test_a_unit_that_stayed_open_buys_no_follow_on_either(tmp_path):
    """THE 2 HOURS 25 MINUTES OF REFINEMENT THAT REFINED NOTHING.

    Intention: `report["settled"]` is a dict on every settled pass, including
    the ones that only raised the attempt count, so the trigger used to fire at
    full energy whatever happened. MEASURED on the 2026-08-29..09-04 run:
    `refine_terms` — hung on this trigger, and whose own docstring says it
    fires at the close of a unit — ran 95 times for 2 h 25 m, 14% of the run's
    step time, and confirmed nothing and retired nothing on any of them.
    Nothing had closed. Done and sunk are closings; open is not.
    """
    machine = _loop(tmp_path, worker=lambda item, sliced: {"did": "nothing at all"})
    report = machine.pass_once(index=True)
    # Intention (2026-11-21): a failed attempt now settles as "learned" (Andrew 2026-10-29, BUILD_LOG 911 - closed as
    # learned from, raised again when a model's score on its kind rises), never as done.
    assert report["settled"]["state"] == "learned"
    assert report["fired"]["admitted"] is False
    assert report["fired"]["fired"] == []
    assert "refine_terms" not in [entry["verb"] for entry in machine.pathway.entries()]


def test_setting_a_unit_down_is_a_closing_too(tmp_path):
    """Intention: sunk is a real result, not a failure to hide — a term can go
    empty because a unit was set down exactly as it can because one closed, so
    the refinement has the same reason to run."""
    # Intention: units take turns now, so three passes are three DIFFERENT
    # units rather than three attempts at one. Run until something actually
    # sinks — bounded, so a loop that never sinks anything fails rather than
    # hangs — and check the trigger fired on that pass.
    machine = _loop(tmp_path, worker=lambda item, sliced: {"did": "nothing at all"})
    sank = None
    for _ in range(int(truth.MAX_ATTEMPTS) * 12):
        report = machine.pass_once(index=True)
        if (report.get("settled") or {}).get("state") == "sunk":
            sank = report
            break
    assert sank is not None, "nothing was ever set down"
    assert sank["fired"]["admitted"] is True


def test_a_unit_nobody_could_be_seated_for_does_not_spend_an_attempt(tmp_path):
    """`SUNK` HAS TO KEEP MEANING "LOOKED AT AND CANNOT BE CLOSED".

    Intention: the worker returns an empty `model` when the fleet could seat
    nobody for a kind — no prompt was built and no model was called, so the
    unit is exactly where it was. Settling it anyway spends one of its three
    attempts on the machine's condition rather than on the work, and three
    passes of that sinks a whole queue during a GPU hiccup or a model that
    failed to load.
    """
    machine = _loop(tmp_path, worker=lambda item, sliced: {
        "model": "", "files": {}, "said": "no model can do this kind of work"})
    report = machine.pass_once(index=True)
    assert report["item"]
    assert "no model" in report["did"]
    assert "no attempt was counted" in report["stopped"]
    assert report["ledger"]["done"] == 0 and report["ledger"]["sunk"] == 0
    attempts = machine.store.current(subject=report["item"], attr="attempts")
    assert not attempts, "an attempt was counted for work nobody was asked to do"


def test_a_model_that_was_reached_and_failed_still_spends_one(tmp_path):
    """Intention: the other side of the same line. A model that answered badly
    has told us something about the work, and the fleet's own weighting is what
    stops choosing it — so that IS an attempt, and the cap must still bite."""
    machine = _loop(tmp_path, worker=lambda item, sliced: {
        "model": "some-model", "files": {}, "said": "RuntimeError: it fell over"})
    report = machine.pass_once(index=True)
    # Intention (2026-11-21): a failed attempt now settles as "learned" (Andrew 2026-10-29, BUILD_LOG 911 - closed as
    # learned from, raised again when a model's score on its kind rises), never as done.
    assert report["settled"]["state"] == "learned"
    assert report["settled"]["attempts"] == 1


def test_describing_a_governed_file_is_not_writing_to_it(tmp_path):
    """THE EIGHT REFUSALS THE FIRST REAL RUN THREW IN FIVE MINUTES.

    Intention: `do_work` declared the unit's target as the thing it produced,
    for every kind — so a `describe` unit about `warp2/record/locks.py` claimed
    to produce that file and the governed-path guard refused the action. The
    unit then burned its three attempts and sank, and the tag network could
    never reach the record's own code. Describing a file does not produce it,
    and the contract already says so.
    """
    machine = _loop(tmp_path)
    said = machine.what_it_produces({"kind": "describe",
                                     "item": "work:describe:warp2/record/locks.py",
                                     "target": "warp2/record/locks.py"})
    assert said == ("work:describe:warp2/record/locks.py",)
    machine.pathway.guard({"verb": "do_work", "mutating": True,
                           "target": "work:describe:warp2/record/locks.py",
                           "produced": list(said)})


def test_work_that_does_make_a_file_still_names_it(tmp_path):
    """Intention: the other half. A kind whose contract lets it write outside
    `state/**` is making the artifact, so it says so — and the guard still
    refuses it when that artifact is one of the governed files."""
    from warp2.record.guards import Refusal

    machine = _loop(tmp_path)
    said = machine.what_it_produces({"kind": "build",
                                     "item": "work:build:warp2/gate/guard.py",
                                     "target": "warp2/gate/guard.py"})
    assert said == ("warp2/gate/guard.py",)
    with pytest.raises(Refusal):
        machine.pathway.guard({"verb": "do_work", "mutating": True,
                               "target": "work:build:warp2/gate/guard.py",
                               "produced": list(said)})


def test_worker_files_are_written_executed_and_bound_to_proof(tmp_path):
    root = tmp_path / 'tree'
    source = root / 'projects' / 'clamp' / 'src' / 'clamp.py'
    source.parent.mkdir(parents=True)
    source.write_text('def hold(n):\n    return max(1, n)\n', encoding='utf-8')
    machine = Loop(root, tmp_path / 'state', worker=lambda *args: {})
    artifact = 'projects/clamp/src/clamp.py'
    test = 'projects/clamp/tests/test_clamp.py'
    content = 'from clamp import hold\n\ndef test_hold():\n    assert hold(-2) == 1\n    assert hold(5) == 5\n'
    item = {'kind': 'test', 'target': artifact, 'item': 'work:test:clamp'}
    done = {'value': {'files': {test: content}}}
    wrote = machine.put_down(item, done, {'artifact_module': 'clamp'}, 'integration')
    assert wrote[0]['outcome'] == 'written', wrote
    result = machine.prove(item, done, 'integration', wrote)
    assert result.get('passed'), result
    assert truth._test_done(machine.store, artifact)[0]
    assert machine.store.current(subject=artifact, attr='verified_bytes')
    machine.close()


def test_run_finishes_index_backlog_and_bounds_continuous_reports(tmp_path, monkeypatch):
    machine = _loop(tmp_path, worker=lambda *args: {})
    indexes = []
    def step(index=False):
        indexes.append(index)
        return {'stopped': '', 'more_to_index': len(indexes) < 3,
                'settled': {'state': 'done'}}
    monkeypatch.setattr(machine, 'pass_once', step)
    machine.run(passes=4)
    assert indexes == [True, True, True, False]
    machine.close()


def test_area_artifact_is_resolved_and_existing_tests_are_reused_once(tmp_path):
    root = tmp_path / 'tree'
    folder = root / 'projects' / 'clamp'
    (folder / 'tests').mkdir(parents=True)
    (folder / 'clamp.py').write_text('def hold(n):\n    return max(1, n)\n', encoding='utf-8')
    (folder / 'tests' / 'test_clamp.py').write_text('from clamp import hold\ndef test_hold():\n    assert hold(0) == 1\n', encoding='utf-8')
    machine = Loop(root, tmp_path / 'state', worker=lambda *args: {})
    machine.store.assert_fact('area:clamp/main', 'has', attr='artifact', value='projects/clamp/clamp.py')
    item = {'kind': 'test', 'target': 'area:clamp/main', 'item': 'work:test:area:clamp/main'}
    assert machine.obligation_context(item)['artifact_path'] == 'projects/clamp/clamp.py'
    assert machine._existing_test(item) == 'projects/clamp/tests/test_clamp.py'
    assert machine._existing_test(item) == ''
    machine.close()


def test_the_obligation_context_can_always_be_preserved(tmp_path):
    """THE CRASH THAT ENDED A RUN, MADE UNREPEATABLE.

    Intention: measured on the live record. The 2026-09-05 run took eight
    passes and ended with `ValueError: preserving that would not be exact at
    $.required_names (a tuple becomes a list)` — because this context is handed
    to the pathway as evidence, evidence goes through `encode_exact`, and
    `encode_exact` refuses a tuple rather than hand back an almost-copy. That
    is the store's exactness promise working exactly as designed; the defect
    was a context that could not keep it.

    So the guard is not "required_names is a list" — it is that the WHOLE
    context survives being preserved, whatever key is added to it next.
    """
    from warp2.util import encode_exact

    machine = _loop(tmp_path)
    machine.projects.open("Pkg", intention="hold the shrink guard")
    home = machine.projects.home("Pkg")
    (home / "thing.py").write_text(
        "def hold(number):\n    return max(1, number)\n", encoding="utf-8")
    (home / "other.py").write_text(
        "def release(number):\n    return number + 1\n", encoding="utf-8")
    machine.indexer.index()
    machine.projects.join_homes()

    seen = {}
    for kind in ("build", "test", "revise", "connect"):
        context = machine.obligation_context(
            {"target": "project:pkg", "kind": kind,
             "item": f"work:{kind}:project:pkg"})
        # It raises rather than returns, which is why the run died instead of
        # degrading. No assertion needed beyond it not raising.
        encode_exact(context)
        seen[kind] = context
        assert context["required_names"] == sorted(context["required_names"])
    # And the same project answers the same way whatever the work is called.
    assert len({tuple(one["required_names"]) for one in seen.values()}) == 1


def test_a_restarted_run_does_its_steps_again_instead_of_replaying_them(tmp_path):
    """Intention: found 2026-10-09 (check A1). The pass count starts at 0 in
    every run, so pass N of a new run had the receipt key of pass N of the last
    run and was handed its answer without running — 100 times for the asked
    picture in one live journal. Each run now carries its own epoch."""
    ran = []
    tree = _tree(tmp_path)
    first = Loop(tree, tmp_path / "state", run_id="loop")
    second = Loop(tree, tmp_path / "state", run_id="loop")
    assert first.this_pass() != second.this_pass()
    for machine in (first, second):
        done = machine.pathway.act("count_a_turn", lambda: ran.append(1) or len(ran),
                                   target="test:replay", mutating=True, isolate=False, score=100,
                                   occurrence=machine.this_pass())
        assert done["outcome"] == "ok"
    assert len(ran) == 2


def test_two_turns_of_one_step_in_one_pass_both_run(tmp_path):
    """Intention: the urgent turn and the round's turn of one step in the same
    pass shared an occurrence, so the second was a replay (check A1)."""
    from types import SimpleNamespace
    from warp2.work.side.turns import SideTurns
    machine = _loop(tmp_path)
    turns = SideTurns(machine, score=100)
    ran = []

    class _Step:
        verb, target, produced = "demo_step", "test:demo", ()

        def child(self):
            return None

        def __call__(self):
            ran.append(1)
            return {"did": len(ran)}

    cadence = SimpleNamespace(took_its_turn=lambda v: None, that_took=lambda v: 0.0)
    turns._learn_from = lambda *a, **k: None
    one = turns._run(_Step(), cadence, machine.this_pass())
    two = turns._run(_Step(), cadence, machine.this_pass())
    assert one["outcome"] == two["outcome"] == "ok" and len(ran) == 2
    assert one["verb"] == "demo_step"
