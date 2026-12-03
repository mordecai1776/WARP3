# WARP3/warp2/work/tests/test_truth.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/tests/test_truth.py
#  Used by   : pytest.
#  Uses      : warp2/work/truth.py, warp2/work/queue.py, warp2/store/*.
#  Description:
#    Holds the closing condition to one rule: a unit closes because the gap
#    that raised it closed, never because the worker said so.
#  User intention (Andrew):
#    "testing as we go." WARP's 185 finished items proved that 185 completion
#    reports were written. These tests are the difference.
# ============================================================================
from __future__ import annotations


def test_area_replacement_requires_its_own_proof(tmp_path):
    """Intention: old passing tests cannot verify a replacement artifact."""
    store, _, _ = _world(tmp_path)
    store.assert_fact("area:demo/core", "has", attr="artifact", value="new.py")
    store.assert_fact("area:demo/core", "has", attr="verified_artifact", value="old.py")
    store.assert_fact("old.py", "has", attr="verified_by", value="old_test.py")
    assert not truth._test_done(store, "area:demo/core")[0]
    store.assert_fact("new.py", "has", attr="verified_by", value="new_test.py")
    assert truth._test_done(store, "area:demo/core")[0]

import pytest

from warp2.store.overgraph import Overgraph
from warp2.store.store import Store
from warp2.work import truth
from warp2.work.queue import WorkQueue


def _world(tmp_path):
    store = Store(tmp_path / "state", run="truth", view_path=tmp_path / "view.sqlite3")
    layer = Overgraph(store)
    store.distiller = layer
    return store, layer, WorkQueue(store)


def _raise_test_item(q):
    q.offer("test:part0.py", "test", "part0.py",
            verification="a test exists for part0.py and passes")
    return "work:test:part0.py"


def test_a_worker_saying_done_does_not_close_anything(tmp_path):
    """THE DEFECT, IN ONE TEST.

    Intention: the claim is passed in as True and the unit stays open, because
    nothing in the store changed. This is the whole reason the file exists.
    """
    store, layer, q = _world(tmp_path)
    item = _raise_test_item(q)
    result = truth.settle(q, item, claimed=True, overgraph=layer)
    assert result["passed"] is False
    assert result["state"] == "open"
    assert len(q.open_items()) == 1


def test_the_disagreement_is_kept(tmp_path):
    # Intention: a worker that reports done against a check that says otherwise
    # is a fact about the worker, and the models piece will want to read it.
    store, layer, q = _world(tmp_path)
    item = _raise_test_item(q)
    truth.settle(q, item, claimed=True, overgraph=layer)
    rejected = store.current(subject=item, attr="claim_rejected")
    assert rejected and "nothing verifies" in rejected[0]["value"]


def test_closing_the_gap_closes_the_unit(tmp_path):
    # Intention: the checker is the detector read backwards — the same question,
    # answered well. Nothing new has to be invented for a unit to be checkable.
    store, layer, q = _world(tmp_path)
    item = _raise_test_item(q)
    store.assert_fact("part0.py", "has", attr="verified_by",
                      value="tests/test_part0.py::test_it_holds")
    result = truth.settle(q, item, claimed=False, overgraph=layer)
    assert result["passed"] is True
    assert result["state"] == "done"
    assert q.open_items() == []
    assert store.current(subject=item, attr="closed_by")[0]["value"] == "check"


def test_a_unit_that_goes_nowhere_is_set_down_not_carried(tmp_path):
    """THE SECOND DOOR OUT.

    Intention: layered exits. The check is the first way out; spent attempts
    are the second, and it exists so a unit that cannot be closed stops holding
    room that a unit which can be closed needs.
    """
    store, layer, q = _world(tmp_path)
    item = _raise_test_item(q)
    states = [truth.settle(q, item, claimed=True, overgraph=layer)["state"]
              for _ in range(int(truth.MAX_ATTEMPTS))]
    assert states[-1] == "sunk"
    assert states[:-1] == ["open"] * (int(truth.MAX_ATTEMPTS) - 1)
    assert q.open_items() == []
    assert "no progress after" in store.current(subject=item, attr="outcome_note")[0]["value"]


def test_the_attempt_count_lives_in_the_record(tmp_path):
    # Intention: a restart must not hand a unit a fresh set of tries. The count
    # is a fact about the item like every other fact about it.
    store, layer, q = _world(tmp_path)
    item = _raise_test_item(q)
    truth.settle(q, item, claimed=True, overgraph=layer)
    other = WorkQueue(store)
    assert truth._attempts(other.store, item) == 1


def test_work_that_cannot_be_checked_is_never_called_done(tmp_path):
    """Intention: "we could not tell" must never read as "done". A kind with no
    checker raises rather than passing quietly, which is the difference between
    an honest ledger and a hopeful one."""
    store, layer, q = _world(tmp_path)
    q.offer("ponder:the-shape-of-it", "ponder", "the-shape-of-it",
            verification="somebody feels better about it")
    with pytest.raises(truth.NoCheck):
        truth.settle(q, "ponder:the-shape-of-it", claimed=True, overgraph=layer)
    assert len(q.open_items()) == 1


def test_removing_the_thing_closes_a_connect_unit_too(tmp_path):
    # Intention: the item's own verification says "something depends on it, or
    # it is removed". Both answers close the gap, and the check honours both.
    store, layer, q = _world(tmp_path)
    store.assert_fact("part0.py", "defines", "part0.py::run_0")
    q.offer("connect:part0.py::run_0", "connect", "part0.py::run_0",
            verification="something depends_on part0.py::run_0, or it is removed")
    open_result = truth.check(q, "connect:part0.py::run_0", overgraph=layer)
    assert open_result["passed"] is False
    gone = store.current(subject="part0.py", relation="defines")[0]["key"]
    store.invalidate(gone, reason="deleted — nothing called it")
    closed = truth.settle(q, "connect:part0.py::run_0", claimed=False, overgraph=layer)
    assert closed["passed"] is True
    assert "no longer exists" in closed["why"]


def test_reconcile_closes_conditions_that_pass_without_spending_a_doer(tmp_path):
    """Intention: queued work may become true while it waits. The loop checks
    that first so a model is never asked to change something merely to discover
    that the recorded verification already holds."""
    store, layer, q = _world(tmp_path)
    item = _raise_test_item(q)
    store.assert_fact("part0.py", "has", attr="verified_by", value="tests/test_part0.py")
    report = truth.reconcile(q, overgraph=layer)
    assert report["count"] == 1
    assert report["closed"][0]["item"] == item
    assert q.open_items() == []
    assert store.current(subject=item, attr="closed_by")[0]["value"] == "check before work"


def test_an_item_that_keeps_failing_is_checked_on_a_slope_and_still_closes(tmp_path):
    """Intention (2026-11-22, measured: 7,670 settle passes closed 3 items in 41,674 s): with waits kept, a failing
    item waits one pass more after each failed check, and is still closed once its reason clears."""
    store, layer, q = _world(tmp_path)
    item = _raise_test_item(q)
    waits = {}
    checked = []
    for _ in range(10):
        before = dict(waits.get(item, {}))
        assert truth.reconcile(q, overgraph=layer, waits=waits)["count"] == 0
        checked.append(waits[item]["failed"] != before.get("failed"))
    # checked on passes 1, 3, 6, 10 (waits of 1, 2, 3 between): four checks in ten passes, not ten
    assert checked == [True, False, True, False, False, True, False, False, False, True]
    store.assert_fact("part0.py", "has", attr="verified_by", value="tests/test_part0.py")
    for _ in range(5):
        if truth.reconcile(q, overgraph=layer, waits=waits)["count"]:
            break
    assert q.open_items() == [] and waits == {}


def test_a_method_connect_item_from_an_older_detector_reconciles_closed(tmp_path):
    """Intention: fixing a detector does not erase its durable old queue items.
    The shared checker boundary retires the false positives already recorded."""
    store, layer, q = _world(tmp_path)
    target = "pkg/thing.py::Thing.health"
    store.assert_fact("pkg/thing.py", "defines", target)
    q.offer(f"connect:{target}", "connect", target,
            verification=f"something depends_on {target}, or it is removed")
    report = truth.reconcile(q, overgraph=layer)
    assert report["count"] == 1
    assert "outside the public top-level" in report["closed"][0]["why"]


def test_a_finished_unit_makes_room_for_the_next_one(tmp_path, monkeypatch):
    """Intention: the pressure the whole design rests on. Closing is the only
    thing that lets more work in, so the closing condition and the bound are
    the same mechanism seen from two sides."""
    from warp2.work import queue as queue_mod
    monkeypatch.setattr(queue_mod, "UNMEASURED_CAPACITY", 1)
    store, layer, q = _world(tmp_path)
    item = _raise_test_item(q)
    with pytest.raises(queue_mod.Refused):
        q.offer("test:part1.py", "test", "part1.py", verification="a test exists")
    store.assert_fact("part0.py", "has", attr="verified_by", value="tests/test_part0.py")
    truth.settle(q, item, claimed=False, overgraph=layer)
    assert q.offer("test:part1.py", "test", "part1.py",
                   verification="a test exists")["accepted"] is True


# ============================================================================
# A BUILD CLOSES ON THE WHOLE SENTENCE IT WAS RAISED WITH.
#
# Measured on Andrew's run journal for 2026-08-29..09-11: 60 build units were
# offered and NOT ONE was ever dispatched. Every one was closed here, before it
# could be worked, with the reason "<path> exists" — including all five missing
# parts of the eye, closed as built because test stubs sat at those paths. The
# unit's stated verification was "<artifact> exists AND REALISES: <intention>"
# and the check read the first clause only.
# ============================================================================
def _tree_with(tmp_path, name: str, body: str):
    """Intention: a root the store knows about, because the check asks the disk."""
    root = tmp_path / "tree"
    (root / "parts").mkdir(parents=True, exist_ok=True)
    (root / "parts" / name).write_text(body, encoding="utf-8")
    return root


def test_a_stub_at_the_path_does_not_close_a_build(tmp_path):
    """THE DEFECT, IN ONE TEST.

    Intention: bytes appeared at the artifact's path — put there by anything at
    all, a test stub in the measured case — and that used to be the whole of
    the check. Nothing has been shown to realise the area, so the unit stays
    open and can still be worked.
    """
    store, _, _ = _world(tmp_path)
    root = _tree_with(tmp_path, "firing_rule.py", "def firing_rule():\n    pass\n")
    store.assert_fact("warp2:root", "has", attr="path", value=str(root))
    done, why = truth._build_done(store, "parts/firing_rule.py")
    assert done is False
    assert "bytes at a path are not a build" in why


def test_a_write_receipt_does_not_close_a_build(tmp_path):
    """Intention: the gate judged those bytes against the area's intention on
    the way in — `realizes_the_intention` — and the loop states who built it
    once the write is accepted. A worker still cannot close its own build by
    saying it finished: the fact is written by the write path, not the worker.
    """
    store, _, _ = _world(tmp_path)
    root = _tree_with(tmp_path, "firing_rule.py", "def firing_rule():\n    return 1\n")
    store.assert_fact("warp2:root", "has", attr="path", value=str(root))
    store.assert_fact("parts/firing_rule.py", "has", attr="built_by",
                      value="work:build:parts/firing_rule.py")
    done, why = truth._build_done(store, "parts/firing_rule.py")
    assert done is False
    assert "bytes at a path are not a build" in why


def test_a_proven_artifact_is_realised_whoever_wrote_it(tmp_path):
    """Intention: an artifact somebody wrote by hand is realised the moment
    something proves it does its job — otherwise the loop would go and rebuild
    a thing that is already there and already working."""
    store, _, _ = _world(tmp_path)
    root = _tree_with(tmp_path, "firing_rule.py", "def firing_rule():\n    return 1\n")
    store.assert_fact("warp2:root", "has", attr="path", value=str(root))
    store.assert_fact("parts/firing_rule.py", "has", attr="verified_by",
                      value="parts/test_firing_rule.py")
    from hashlib import sha256
    test = root / "parts/test_firing_rule.py"
    test.write_text("from firing_rule import firing_rule\ndef test_rule(): assert firing_rule() == 1\n")
    store.assert_fact("parts/firing_rule.py", "has", attr="verified_bytes",
                      value=sha256((root / "parts/firing_rule.py").read_bytes()).hexdigest() + ":" + sha256(test.read_bytes()).hexdigest())
    done, why = truth._build_done(store, "parts/firing_rule.py")
    assert done is True
    assert "verified on current bytes" in why
    test.write_text("changed test")
    assert truth._build_done(store, "parts/firing_rule.py")[0] is False


def test_an_absent_or_empty_artifact_is_not_a_build(tmp_path):
    """Intention: the first clause still has to hold. An empty file is not a
    thing that exists for this purpose — it is a path somebody touched."""
    store, _, _ = _world(tmp_path)
    root = _tree_with(tmp_path, "empty.py", "")
    store.assert_fact("warp2:root", "has", attr="path", value=str(root))
    assert truth._build_done(store, "parts/empty.py")[0] is False
    assert truth._build_done(store, "parts/missing.py")[0] is False


def test_the_raiser_and_the_closer_read_one_definition(tmp_path):
    """Intention: each side keeping its own copy of "is this built" is how the
    two came to disagree for thirteen days. There is one function now, and this
    holds that the checker is calling it rather than answering for itself."""
    from warp2.store import projects as projects_module

    store, _, _ = _world(tmp_path)
    root = _tree_with(tmp_path, "thing.py", "def thing():\n    pass\n")
    store.assert_fact("warp2:root", "has", attr="path", value=str(root))
    assert (truth._build_done(store, "parts/thing.py")
            == projects_module.realises(store, "parts/thing.py"))


def test_practice_switches_models_instead_of_being_set_down(tmp_path):
    """Intention (Andrew, 2026-09-25): "it should just follow the train try again switch models."

    A practice unit whose tries are spent is not sunk: the model that failed
    it is named as spent and the count starts over for the next model.
    """
    from warp2.train.repair import Repair
    store, _, q = _world(tmp_path)
    q.offer("practice:m1:syntax", "practice", "skill:syntax",
            verification="m1 passes practice verification for syntax")
    item = "work:practice:m1:syntax"
    store.assert_fact(item, "has", attr="practice_passed", value="false")
    store.assert_fact(item, "has", attr="refused_model", value="gemma2:2b")
    said = {}
    for _ in range(int(truth.MAX_ATTEMPTS)):
        said = truth.settle(q, item, claimed=False)
    assert said["state"] == "open" and said.get("switched") is True
    assert Repair(store).instead_of(item) == "gemma2:2b"
    assert truth._attempts(store, item) == 0
    assert item in {i["item"] for i in q.open_items()}
    store.close()
