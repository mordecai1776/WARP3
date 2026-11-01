# WARP2/warp2/work/tests/test_session.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/tests/test_session.py
#  Used by   : pytest.
#  Uses      : warp2/work/session.py, warp2/work/loop.py.
#  Description:
#    The sitting held to the number WARP could not fix: 257 opens and 125
#    seals. Every session ends, including the ones that end badly.
#  User intention (Andrew):
#    The hand: open → health → act → close → seal.
# ============================================================================
from __future__ import annotations

import pytest

from warp2.work.loop import Loop
from warp2.work.session import Session, sittings


def _machine(tmp_path, run_id="sitting"):
    root = tmp_path / "tree"
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "thing.py").write_text(
        "# Intention: hold the shrink guard.\ndef hold(n):\n    return max(1, n)\n",
        encoding="utf-8")
    return root, Loop(root, tmp_path / "state", run_id=run_id)


def test_a_sitting_opens_with_its_health_and_ends_with_a_seal(tmp_path):
    """Intention: health is the FIRST work of any session, so nothing is
    touched before the state of the thing touching it is known and written
    down. And the seal is the last link, so one sitting is findable in a lane
    that holds a thousand."""
    root, machine = _machine(tmp_path)
    with Session(machine, role="run", note="a first sitting") as sitting:
        assert sitting.report["health"]["score"] == 1.0
        machine.pass_once(index=True)
    summary = sitting.report["summary"]
    assert summary["role"] == "run"
    assert summary["passes"] == 1
    assert summary["actions"] > 0
    assert summary["ended_because"] == "the work finished"
    verbs = [entry["verb"] for entry in machine.pathway.entries()]
    assert verbs[0] == "open_session" and verbs[-1] == "seal_session"


def test_a_sitting_that_crashes_still_has_an_end(tmp_path):
    """257 OPENS AND 125 SEALS. HALF OF WARP'S SITTINGS HAD NO END.

    Intention: an unsealed session is a run whose boundary nobody can find, so
    "what did that afternoon do" has no answer and every recovery has to guess
    where to start reading. The one that ends by crashing is exactly the one
    somebody will need most, and an ordinary close would never write it.
    """
    root, machine = _machine(tmp_path)
    with pytest.raises(RuntimeError):
        with Session(machine, role="run"):
            raise RuntimeError("something went wrong mid-sitting")
    last = machine.pathway.entries()[-1]
    assert last["verb"] == "seal_session"
    assert "RuntimeError" in last["ended_because"]
    assert "something went wrong" in last["ended_because"]


def test_health_is_a_score_and_a_list_never_a_pass_or_fail(tmp_path):
    """Intention: a session that refuses to start on one bad signal is a
    session that cannot repair the thing that made the signal bad. The score
    says how much to trust what follows; the checks say which part is wrong."""
    root, machine = _machine(tmp_path)
    machine.questions.ask("pkg/thing.py", "should this hold at one")
    state = Session(machine).health()
    assert 0.0 < state["score"] < 1.0
    assert state["unwell"] == ["nothing_held"]
    assert state["checks"]["record_actions"] is True
    machine.pathway.stop.raise_stop("a person said so")
    try:
        worse = Session(machine).health()
        assert worse["score"] < state["score"]
        assert set(worse["unwell"]) == {"nothing_held", "not_stopped"}
    finally:
        machine.pathway.stop.clear()


def test_health_blocks_unknown_effects_but_not_retryable_loop_attempts(tmp_path):
    """Intention: a killed model attempt returned nothing to persist and may
    be repeated; a killed write may have landed and must hold health open until
    somebody looks. The session must not call both states half-done."""
    root, machine = _machine(tmp_path)
    machine.pathway.receipts.intent("retry", "do_work", "work:test:x", {})
    assert machine.pathway.receipts.unconfirmed()
    assert Session(machine).health()["checks"]["nothing_half_done"] is True

    machine.pathway.receipts.intent("effect", "write_file", "projects/x.py", {})
    assert Session(machine).health()["checks"]["nothing_half_done"] is False


def test_the_sittings_can_be_read_back(tmp_path):
    # Intention: a seal is only useful if something can find it.
    root, machine = _machine(tmp_path)
    for index in range(3):
        with Session(machine, role=f"run{index}"):
            machine.pass_once(index=(index == 0))
    found = sittings(machine.pathway)
    assert [row["role"] for row in found] == ["run0", "run1", "run2"]
    assert all(row["closed"] > row["opened"] for row in found)
    assert all(row["health_at_close"] is not None for row in found)


def test_sealing_twice_writes_one_seal(tmp_path):
    # Intention: a boundary written twice is two sittings where there was one.
    root, machine = _machine(tmp_path)
    sitting = Session(machine)
    sitting.open()
    sitting.seal()
    sitting.seal()
    seals = [e for e in machine.pathway.entries() if e["verb"] == "seal_session"]
    assert len(seals) == 1


def test_the_tidying_belongs_to_the_end_of_a_sitting(tmp_path):
    """Intention: locks nothing holds, records for processes that are gone, and
    this process's own registration — all let go together, so a crash leaves at
    most one sitting's worth behind rather than a growing pile."""
    from warp2.record.processes import Processes
    root, machine = _machine(tmp_path)
    with Session(machine, role="run"):
        assert [row["role"] for row in Processes().snapshot()] == ["run"]
    assert Processes().snapshot() == []
    assert "tidied" in Session(machine).__enter__().seal()


def test_the_sittings_are_read_across_runs_not_only_this_one(tmp_path):
    """FOUND BY RUNNING THE DOCTOR STRAIGHT AFTER A RUN.

    Intention: the action lane is per run, so a command that reads its own lane
    sees an empty one and reports that nothing has ever happened — while the
    run's own seal sits in the file next to it. Every lane in the folder is
    read, and only the seals are taken.
    """
    root, first = _machine(tmp_path, run_id="one")
    with Session(first, role="first"):
        first.pass_once(index=True)

    second = Loop(root, tmp_path / "state", run_id="two")
    assert second.pathway.entries() == []          # its own lane really is empty
    found = sittings(second.pathway)
    assert [row["role"] for row in found] == ["first"]


def test_a_sitting_that_ran_nothing_does_not_seal_as_finished_work(tmp_path):
    """THE AUDIT'S SECOND RULE, FAILING IN THE CHEAPEST PLACE, 2026-08-31.

    Intention: ALL_STOP was up, so the loop took zero passes and returned at
    once — and the seal wrote `ended_because: "the work finished"`, because the
    only thing it could see was that no exception came past it. A sitting that
    did nothing read as a sitting that was done, which is exactly the reading
    the second rule exists to make impossible. "Finished" is a claim, and it is
    only made when something actually ran.
    """
    root, machine = _machine(tmp_path)
    with Session(machine, role="run") as sitting:
        pass
    summary = sitting.report["summary"]
    assert summary["passes"] == 0
    assert summary["ended_because"] == "nothing ran"


def test_the_runner_states_why_it_stopped_and_the_seal_carries_it(tmp_path):
    """Intention: the seal cannot see why the WORK stopped — only whether an
    exception came past it. The thing that knows is the runner, so it says so
    before it leaves, and ALL_STOP stops reading as completion."""
    root, machine = _machine(tmp_path)
    with Session(machine, role="run") as sitting:
        machine.pass_once(index=True)
        sitting.because("ALL_STOP is raised")
    assert sitting.report["summary"]["ended_because"] == "ALL_STOP is raised"


def test_a_crash_still_outranks_a_stated_reason(tmp_path):
    """Intention: a reason set before the ending happened is a plan; an
    exception is what actually happened. The truer account wins."""
    root, machine = _machine(tmp_path)
    with pytest.raises(RuntimeError):
        with Session(machine, role="run") as sitting:
            sitting.because("the work finished")
            raise RuntimeError("something went wrong")
    assert "RuntimeError" in sitting.report["summary"]["ended_because"]
    assert "something went wrong" in sitting.report["summary"]["ended_because"]
