# WARP3/warp2/record/tests/test_pathway.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/tests/test_pathway.py
#  Used by   : pytest.
#  Uses      : warp2/record/pathway.py and, through it, every other module of
#              the record.
#  Description:
#    The load-bearing tests: that there is no way through the door that escapes
#    the record, and that the guarantees hold in the order the pathway promises.
#  User intention (Andrew):
#    WARP had mechanisms that reported success while calling nothing, and an
#    action that had been dead for a week before anyone noticed. The last test
#    in this file is the one that makes that impossible to repeat quietly.
# ============================================================================
from __future__ import annotations

import time

from warp2.record import deadline as deadline_mod
from warp2.record import heartbeat as heartbeat_mod
from warp2.record import slice as slice_mod
from warp2.record import stop as stop_mod
from warp2.record.pathway import Pathway, Refusal
from warp2.record.stamp import Stamps


def _returns(value="done"):
    return value


def _hangs():
    while True:
        time.sleep(0.05)


def _frozen():
    """A body that genuinely cannot say it is there.

    Intention: SLEEPING IS NOT FROZEN. Since 2026-09-11 a body is cancelled
    when it stops beating, and a sleeping body beats — it releases the
    interpreter and its daemon thread keeps running. What stops a beat is one
    long call inside C that never gives the interpreter back, which is what a
    stuck driver, a blocking library call and a wedged model load look like
    from in here.
    """
    while True:
        pow(3, 60_000_000)


def _pathway(tmp_path, monkeypatch, guard=None, run="run1", clauses="gate-v1", resume=True):
    monkeypatch.setenv(stop_mod.RUNTIME_ENV, str(tmp_path / "runtime"))
    monkeypatch.setattr(deadline_mod, "UNMEASURED_SECONDS", 0.4)
    monkeypatch.setattr(deadline_mod, "FLOOR_SECONDS", 0.4)
    # Intention: silence is what ends a body now, so the test shortens the
    # silence rather than the work.
    monkeypatch.setattr(heartbeat_mod, "SILENT_SECONDS", 0.4)
    monkeypatch.setattr(heartbeat_mod, "GONE_MULTIPLE", 2)
    monkeypatch.setattr(heartbeat_mod, "BEAT_SECONDS", 0.05)
    stamps = Stamps(tmp_path, run_id=run, clauses=clauses, model="qwen-7b")
    return Pathway(tmp_path, tmp_path / "state", run, guard=guard, stamps=stamps, resume=resume)


def test_an_action_is_recorded_with_the_versions_in_force(tmp_path, monkeypatch):
    p = _pathway(tmp_path, monkeypatch)
    got = p.act("read", _returns, target="warp2/util.py", isolate=False)
    assert got["outcome"] == "ok"
    entry = got["entry"]
    assert entry["stamp"]["clauses"] == "gate-v1"
    assert entry["stamp"]["model"] == "qwen-7b"
    assert entry["seq"] == 0 and entry["hash"]


def test_a_raised_stop_means_the_body_never_runs(tmp_path, monkeypatch):
    p = _pathway(tmp_path, monkeypatch)
    p.stop.raise_stop("ALL_STOP", by="andrew")
    ran = {"n": 0}

    def _body():
        ran["n"] += 1

    got = p.act("read", _body, isolate=False)
    assert got["outcome"] == "halted"
    assert ran["n"] == 0
    # And the halt is in the record, not merely in the caller's return value.
    assert p.entries()[-1]["outcome"] == "halted"


def test_an_altering_action_without_a_score_is_refused(tmp_path, monkeypatch):
    p = _pathway(tmp_path, monkeypatch)
    ran = {"n": 0}

    def _body():
        ran["n"] += 1

    got = p.act("write", _body, target="out.py", mutating=True, isolate=False)
    assert got["outcome"] == "refused"
    assert "1..1000" in got["error"]
    assert ran["n"] == 0


def test_a_score_must_be_a_magnitude_not_a_flag(tmp_path, monkeypatch):
    p = _pathway(tmp_path, monkeypatch)
    for bad in (True, 0, 1001, "high", None):
        got = p.act("write", _returns, target="o.py", mutating=True, score=bad, isolate=False)
        assert got["outcome"] == "refused"
    assert p.act("write", _returns, target="o.py", mutating=True, score=900,
                 isolate=False)["outcome"] == "ok"


def test_a_guard_refusal_is_an_outcome_not_a_crash(tmp_path, monkeypatch):
    def _guard(action):
        if action["target"].startswith("C:\\Windows"):
            raise Refusal("system path")

    p = _pathway(tmp_path, monkeypatch, guard=_guard)
    got = p.act("write", _returns, target="C:\\Windows\\system32\\x.dll",
                mutating=True, score=900, isolate=False)
    assert got["outcome"] == "refused"
    assert got["error"] == "system path"
    assert p.entries()[-1]["outcome"] == "refused"


def test_the_same_mutation_is_not_performed_twice(tmp_path, monkeypatch):
    p = _pathway(tmp_path, monkeypatch)
    calls = {"n": 0}

    def _write():
        calls["n"] += 1
        return "written"

    first = p.act("write", _write, target="out.py", mutating=True, score=900, isolate=False)
    second = p.act("write", _write, target="out.py", mutating=True, score=900, isolate=False)
    assert first["outcome"] == "ok"
    assert second["outcome"] == "already_done"
    assert calls["n"] == 1


def test_a_cancelled_mutation_is_never_remembered_as_finished(tmp_path, monkeypatch):
    # Intention: the most dangerous confusion in the whole piece. A cancelled
    # body returns an ordinary result; if that were filed as a completed step,
    # the work would be skipped forever after and nobody would know why.
    p = _pathway(tmp_path, monkeypatch)
    got = p.act("build", _frozen, target="slow.py", mutating=True, score=900, isolate=True)
    assert got["outcome"] == "cancelled"
    again = p.act("build", _returns, target="slow.py", mutating=True, score=900, isolate=False)
    assert again["outcome"] == "ok"


def test_what_an_action_touched_is_recorded_so_a_failure_can_be_traced_back(tmp_path, monkeypatch):
    p = _pathway(tmp_path, monkeypatch)
    p.act("research", _returns, target="notes", produced=["notes.md"], isolate=False)
    p.act("unrelated", _returns, target="other", produced=["other.md"], isolate=False)
    p.act("plan", _returns, target="plan", consumed=["notes.md"], produced=["plan.md"],
          isolate=False)

    def _fails():
        raise ValueError("the build failed")

    p.act("build", _fails, target="part.py", consumed=["plan.md"], produced=["part.py"],
          isolate=False)

    entries = p.entries()
    chain = slice_mod.why(entries)
    verbs = [e["verb"] for e in chain]
    # Intention: the answer is the causal ancestry, not the whole lane. The
    # unrelated action is true and irrelevant, and it is left out.
    assert verbs == ["research", "plan", "build"]
    assert "unrelated" not in verbs


def test_both_lanes_verify_and_they_are_separate_chains(tmp_path, monkeypatch):
    p = _pathway(tmp_path, monkeypatch)
    p.act("read", _returns, isolate=False)
    p.act("write", _returns, target="a.py", mutating=True, score=800, isolate=False)
    report = p.verify()
    assert report["actions"]["ok"] is True
    assert report["receipts"]["ok"] is True
    # Intention: separate lanes, not one log with a type column. They are
    # different files, holding different claims, so they can be kept for
    # different lengths of time — an action ages out, a receipt is what makes a
    # run resumable and stays.
    assert p.journal.path != p.receipts.journal.path
    assert {e["kind"] for e in p.receipts.journal.entries()} == {"intent", "receipt"}
    assert all("kind" not in e for e in p.entries())


def test_every_way_through_the_door_leaves_an_entry(tmp_path, monkeypatch):
    """THE LAW, AS A TEST.

    WARP had mechanisms that reported success while calling nothing, and seven
    registered actions that had never once run. Both are only invisible if some
    outcome can leave no trace. Here, every one of them is written down.
    """
    def _guard(action):
        if action["verb"] == "forbidden":
            raise Refusal("not allowed")

    p = _pathway(tmp_path, monkeypatch, guard=_guard)

    def _fails():
        raise RuntimeError("boom")

    p.act("ok-path", _returns, isolate=False)
    p.act("error-path", _fails, isolate=False)
    p.act("refused-by-score", _returns, target="x", mutating=True, isolate=False)
    p.act("forbidden", _returns, isolate=False)
    p.act("cancelled-path", _frozen, isolate=True)
    p.stop.raise_stop("halt")
    p.act("halted-path", _returns, isolate=False)

    outcomes = {e["verb"]: e["outcome"] for e in p.entries()}
    assert outcomes == {
        "ok-path": "ok",
        "error-path": "error",
        "refused-by-score": "refused",
        "forbidden": "refused",
        "cancelled-path": "cancelled",
        "halted-path": "halted",
    }
    assert p.verify()["actions"]["ok"] is True


def test_a_new_run_names_what_the_last_one_left_in_doubt(tmp_path, monkeypatch):
    # Intention: a step with an intent and no receipt is an effect that may or
    # may not have landed. The next run says so at the top, rather than leaving
    # it to be discovered by someone wondering why a file is half written.
    p = _pathway(tmp_path, monkeypatch, run="run1")
    p.receipts.intent("k1", "write", "state/graph.json", {})
    later = _pathway(tmp_path, monkeypatch, run="run2")
    first = later.entries()[0]
    assert first["verb"] == "unconfirmed_from_earlier_run"
    assert first["count"] == 1
    assert first["steps"][0]["target"] == "state/graph.json"


def test_a_clean_start_says_nothing_about_unconfirmed_work(tmp_path, monkeypatch):
    # Intention: a report that fires when there is nothing to report trains
    # people to ignore it.
    p = _pathway(tmp_path, monkeypatch, run="run1")
    assert p.entries() == []
