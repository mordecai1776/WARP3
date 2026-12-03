# WARP3/warp2/record/tests/test_receipts_and_resume.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/tests/test_receipts_and_resume.py
#  Used by   : pytest.
#  Uses      : warp2/record/receipts.py, warp2/record/resume.py,
#              warp2/record/evidence.py, warp2/record/stamp.py.
#  Description:
#    Holds recovery to the difference between "we got there" and "it happened":
#    completed work is not paid for twice, work that was only STARTED is not
#    mistaken for done, and a version change invalidates the memory.
#  User intention (Andrew, 2026-08-27):
#    A kill should cost the current step, not the run.
# ============================================================================
from __future__ import annotations

import pytest

from warp2.record.evidence import Evidence
from warp2.record.receipts import Receipts, key_for
from warp2.record.resume import Resume
from warp2.record.stamp import Stamps


def _resume(tmp_path, stamp=None, enabled=True):
    evidence = Evidence(tmp_path / "evidence")
    receipts = Receipts(tmp_path / "receipts" / "receipts.jsonl", evidence)
    return Resume(receipts, stamp=stamp or {}, enabled=enabled), receipts


def test_completed_work_is_not_paid_for_twice(tmp_path):
    resume, _ = _resume(tmp_path)
    calls = {"n": 0}

    def _work():
        calls["n"] += 1
        return "the built file"

    first = resume.step("build", "warp2/util.py", _work)
    second = resume.step("build", "warp2/util.py", _work)
    assert first["outcome"] == "ok"
    assert second["outcome"] == "already_done"
    assert calls["n"] == 1
    # Intention: the replay hands back what the first run produced, exactly.
    assert second["value"] == "the built file"


def test_a_step_that_was_started_and_never_confirmed_is_not_treated_as_done(tmp_path):
    # Intention: the checkpoint illusion. A crash between intent and receipt
    # leaves an effect that may or may not have landed in the world, and the
    # only safe reading is "unknown".
    resume, receipts = _resume(tmp_path)

    def _dies():
        raise KeyboardInterrupt("killed mid-write")

    with pytest.raises(KeyboardInterrupt):
        resume.step("write", "state/graph.json", _dies)
    key = resume.key("write", "state/graph.json")
    assert receipts.completed(key) is None


def test_an_interrupted_step_is_listed_as_unconfirmed_for_recovery(tmp_path):
    evidence = Evidence(tmp_path / "evidence")
    receipts = Receipts(tmp_path / "r.jsonl", evidence)
    key = key_for("write", "state/graph.json")
    receipts.intent(key, "write", "state/graph.json", {})
    # No receipt: the process died here.
    assert [e["key"] for e in receipts.unconfirmed()] == [key]
    receipts.receipt(key, "write", "state/graph.json", "ok", effect={"sha256": "abc"})
    assert receipts.unconfirmed() == []


def test_a_receipt_carries_evidence_of_the_effect_not_just_the_word_ok(tmp_path):
    resume, receipts = _resume(tmp_path)
    result = resume.step(
        "write", "out.txt", lambda: "written body",
        effect_of=lambda value: {"bytes": len(value), "sha256": "deadbeef"},
    )
    assert result["effect"] == {"bytes": 12, "sha256": "deadbeef"}
    done = receipts.completed(result["key"])
    assert done["effect"]["sha256"] == "deadbeef"


def test_a_changed_clause_set_invalidates_the_memory(tmp_path):
    # Intention: version drift. A result accepted by last week's clauses must
    # not be replayed as though the new clauses had accepted it.
    old = Stamps(tmp_path, run_id="r1", clauses="gate-v3").of()
    new = Stamps(tmp_path, run_id="r2", clauses="gate-v4").of()
    evidence = Evidence(tmp_path / "evidence")
    receipts = Receipts(tmp_path / "r.jsonl", evidence)
    calls = {"n": 0}

    def _work():
        calls["n"] += 1
        return "output"

    Resume(receipts, stamp=old).step("build", "part.py", _work)
    Resume(receipts, stamp=new).step("build", "part.py", _work)
    assert calls["n"] == 2


def test_the_memory_survives_a_restart(tmp_path):
    path = tmp_path / "receipts.jsonl"
    evidence = Evidence(tmp_path / "evidence")
    calls = {"n": 0}

    def _work():
        calls["n"] += 1
        return "value"

    Resume(Receipts(path, evidence)).step("build", "part.py", _work)
    # A new process, a new index, the same conclusion.
    again = Resume(Receipts(path, evidence)).step("build", "part.py", _work)
    assert again["outcome"] == "already_done"
    assert calls["n"] == 1


def test_resuming_can_be_switched_off_without_switching_off_recording(tmp_path):
    resume, receipts = _resume(tmp_path, enabled=False)
    calls = {"n": 0}

    def _work():
        calls["n"] += 1
        return "value"

    resume.step("build", "part.py", _work)
    resume.step("build", "part.py", _work)
    assert calls["n"] == 2
    # Off means "skip nothing", never "record nothing".
    assert receipts.verify()["ok"] is True
    assert receipts.verify()["checked"] == 4


def test_the_receipt_lane_is_its_own_chain(tmp_path):
    resume, receipts = _resume(tmp_path)
    resume.step("build", "a.py", lambda: "a")
    resume.step("build", "b.py", lambda: "b")
    report = receipts.verify()
    assert report["ok"] is True and report["checked"] == 4


def test_an_unconfirmed_step_is_reported_once_and_then_ended(tmp_path):
    """THE PILE, ENDED.

    Intention: an intent with no receipt is a step whose effect is unknown —
    true, and only useful the first time it is said. Nothing ever closed one,
    because a receipt is written by the same `act()` call that wrote the
    intent, in a process that is gone. So every run opened by reading out
    everything every earlier run had ever left in doubt: 27 of them on Andrew's
    tree, with the one that actually hung buried among them.
    """
    from warp2.record.receipts import Receipts

    ledger = Receipts(tmp_path / "receipts.jsonl")
    ledger.intent("k1", "do_work", "part.py")
    ledger.intent("k2", "index_tree", "root")
    ledger.intent("k3", "write_file", "part.py")
    ledger.receipt("k3", "write_file", "part.py", "ok", effect={"bytes": 10})

    pending = ledger.unconfirmed()
    assert sorted(e["key"] for e in pending) == ["k1", "k2"]

    assert ledger.abandon(pending, "the process that began them has ended") == 2
    assert ledger.unconfirmed() == []

    # Intention: NOT A DELETION. The intents are still there to read.
    kinds = [e.get("kind") for e in ledger.journal.entries()]
    assert kinds.count("intent") == 3 and kinds.count("abandoned") == 2


def test_a_step_begun_after_the_report_is_still_in_doubt(tmp_path):
    """Intention: the ending must not become an amnesty on everything. Only
    what was already unresolved is ended; a step this run begins and does not
    finish is exactly what the next run has to be told about."""
    from warp2.record.receipts import Receipts

    ledger = Receipts(tmp_path / "receipts.jsonl")
    ledger.intent("old", "do_work", "part.py")
    ledger.abandon(ledger.unconfirmed(), "an earlier run ended")

    ledger.intent("new", "write_file", "other.py")
    assert [e["key"] for e in ledger.unconfirmed()] == ["new"]
