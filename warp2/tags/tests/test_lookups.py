# WARP2/warp2/tags/tests/test_lookups.py
# Pathway   : WARP2/warp2/tags/tests/test_lookups.py
# Used by   : pytest, temporary state only.
# Uses      : tags/lookups.py, models/fleet.py, record/pathway.py, work/loop.py.
# Description: answered delivery evidence without training or weight changes.
# User intention (Andrew): self-tests measure/store only; preserve outcomes.
from __future__ import annotations

import pytest
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock

from warp2.models.fleet import Fleet
from warp2.record.pathway import Pathway, Refusal
from warp2.tags import lookups


def _fleet():
    """Intention: no network, real Fleet dispatch to a fake answered backend."""
    fleet = Fleet(Mock(store=Mock(assert_fact=Mock())))
    fleet.enlist("fake", ask=lambda prompt: "an answer")
    return fleet


def _slice():
    """Intention: direct findings without via still carry source provenance."""
    return {"text": "a bounded KG slice", "items": [
        {"key": "fact-a", "subject": "finding:a", "why": "research supports this task", "via": ""},
        {"key": "fact-b", "subject": "a.py", "why": "shares a term", "via": "term:a"}]}


def _delivery(fleet=None, prompt=None, result=None):
    """Intention: one answered model call, regardless of claimed task outcome."""
    fleet, sliced = fleet or _fleet(), _slice()

    def doer(item, context):
        """Intention: emulate model work without any live model or training."""
        fleet.ask("fake", prompt if prompt is not None else context["text"])
        return result

    return lookups.call_with_lookups(doer, {"item": "work:a", "kind": "build"}, sliced)


def _pathway(tmp_path, monkeypatch, guard=None):
    """Intention: never share production stop, receipts, journal or evidence."""
    from warp2.record.stop import RUNTIME_ENV
    monkeypatch.setenv(RUNTIME_ENV, str(tmp_path / "runtime"))
    return Pathway(tmp_path, tmp_path / "state", "lookup-test", guard=guard)


def _done(pathway, envelope):
    """Intention: create an actual canonical source event for the tag record."""
    return pathway.act("do_work", lambda: envelope, target="work:a", isolate=False,
                       mutating=True, score=200, occurrence=envelope[lookups.ENVELOPE]["id"])


def test_canonical_tags_dedupe_delivery_and_count_a_later_delivery(tmp_path, monkeypatch):
    """Intention: replay isn't another lookup; a separate answered ask is."""
    pathway = _pathway(tmp_path, monkeypatch)
    done = _done(pathway, _delivery(result={"passed": False}))
    item = {"item": "work:a", "kind": "build", "target": "a.py"}
    clean, recorded = lookups.record(pathway, done, item, "pass:1", 200)
    assert clean["value"] == {"passed": False}
    assert done["entry"]["value"]["passed"] is False
    assert done["value"][lookups.ENVELOPE]  # canonical source wasn't mutated
    assert recorded["outcome"] == "ok"
    assert lookups.record(pathway, done, item, "pass:1", 200)[1]["outcome"] == "already_done"
    events = list(lookups.observations(pathway.entries()))
    assert len(events) == 1
    assert events[0]["source"] == {key: done["entry"][key] for key in ("seq", "hash", "receipt")}
    assert events[0]["selected"][0]["why"] == "research supports this task"
    assert events[0]["selected"][0]["via"] == ""
    later = _done(pathway, _delivery(result={"passed": True}))
    lookups.record(pathway, later, item, "pass:2", 200)
    assert lookups.frequency(pathway.entries()) == {
        "verified_fact_deliveries": {"fact-a": 2, "fact-b": 2}, "unverified_calls": 0}
    assert pathway.verify()["actions"]["ok"]


def test_truncated_prompt_never_credits_selected_facts(tmp_path, monkeypatch):
    """Intention: a selected fact isn't proof it survived prompt truncation."""
    pathway = _pathway(tmp_path, monkeypatch)
    done = _done(pathway, _delivery(prompt="a bounded"))
    lookups.record(pathway, done, {"item": "work:a"}, "p", 200)
    event = next(lookups.observations(pathway.entries()))
    assert len(event["selected"]) == 2 and event["verified_fact_keys"] == []
    assert lookups.frequency(pathway.entries()) == {
        "verified_fact_deliveries": {}, "unverified_calls": 1}
    assert "prompt" not in event and "answer" not in event


@pytest.mark.parametrize("item", [{"kind": "self-test"}, {"kind": "selftest"},
                                  {"kind": "diagnostic"}, {"kind": "evaluation"},
                                  {"kind": "build", "self_test": True}])
def test_evaluation_and_self_test_work_is_excluded(item):
    """Intention: measuring a model cannot supply live lookup direction."""
    fleet = _fleet()
    got = lookups.call_with_lookups(lambda *_: fleet.ask("fake", _slice()["text"]), item, _slice())
    assert got == "an answer"


def test_outside_scope_and_context_read_without_ask_have_no_events():
    """Intention: UI reads and silent workers never count as model delivery."""
    _fleet().ask("fake", _slice()["text"])
    got = lookups.call_with_lookups(lambda *_: _slice(), {"kind": "build"}, _slice())
    assert got == _slice()


def test_failed_backend_does_not_record_and_scope_resets():
    """Intention: exceptions retain their behavior and never leak a scope."""
    fleet = _fleet()

    def broken(prompt):
        """Intention: a failed model transport isn't an answered delivery."""
        raise RuntimeError("unreachable")

    fleet.enlist("broken", ask=broken)
    with pytest.raises(RuntimeError, match="unreachable"):
        lookups.call_with_lookups(lambda *_: fleet.ask("broken", "x"), {"kind": "build"}, _slice())
    assert lookups._ACTIVE.get() is None
    assert len(_delivery()[lookups.ENVELOPE]["calls"]) == 1


def test_two_calls_count_twice_without_changing_slice_or_model_standing():
    """Intention: frequency is observation; context grades and weights stay put."""
    fleet, sliced = _fleet(), _slice()
    sliced.update(used=2, available=8, budget=2)
    sliced["items"][0].update(weight=0.8, proof=3)
    original, health = deepcopy(sliced), deepcopy(fleet._health)

    def worker(item, context):
        """Intention: distinct answered asks inside one piece of model work."""
        fleet.ask("fake", context["text"])
        fleet.ask("fake", context["text"])
        return {"did": "bad answer"}

    envelope = lookups.call_with_lookups(worker, {"kind": "build"}, sliced)
    assert [call["call"] for call in envelope[lookups.ENVELOPE]["calls"]] == [0, 1]
    assert sliced == original and fleet._health == health
    fleet.tagnet.record.assert_not_called()


def test_background_thread_does_not_inherit_delivery_scope():
    """Intention: an unrelated threaded prompt cannot claim task context use."""
    fleet = _fleet()

    def worker(item, context):
        """Intention: model calls in unpropagated threads are outside scope."""
        with ThreadPoolExecutor(max_workers=1) as pool:
            pool.submit(fleet.ask, "fake", context["text"]).result()
        return {}

    envelope = lookups.call_with_lookups(worker, {"kind": "build"}, _slice())
    assert envelope == {}


def test_observation_failure_never_discards_a_model_answer(monkeypatch):
    """Intention: recording errors are noted, without changing backend results."""
    from warp2.models import fleet as fleet_module
    notes = []

    def broken(*args):
        """Intention: simulate failed metadata capture, without live writes."""
        raise ValueError("observation error")

    monkeypatch.setattr(lookups, "model_returned", broken)
    monkeypatch.setattr(fleet_module, "noted", lambda place, error: notes.append((place, str(error))))
    assert _fleet().ask("fake", "x") == "an answer"
    assert notes == [("warp2/models/fleet.py:Fleet.ask.lookup", "observation error")]


def _transportable_worker(item, sliced):
    """Intention: construct the fake backend inside the isolated process."""
    return {"said": _fleet().ask("fake", sliced["text"])}


def test_delivery_envelope_crosses_the_supervised_process_boundary(tmp_path, monkeypatch):
    """Intention: transportable workers keep isolation and return provenance."""
    pathway = _pathway(tmp_path, monkeypatch)
    item = {"item": "work:isolated", "kind": "build"}
    done = pathway.act("do_work", lookups.call_with_lookups, target=item["item"],
                       args=(_transportable_worker, item, _slice()), isolate=True,
                       mutating=True, score=200, occurrence="isolated")
    assert done["outcome"] == "ok" and done["entry"]["isolated"]
    clean, recorded = lookups.record(pathway, done, item, "isolated", 200)
    assert clean["value"] == {"said": "an answer"} and recorded["outcome"] == "ok"
    assert len(list(lookups.observations(pathway.entries()))) == 1


@pytest.mark.parametrize("stopped", [False, True])
def test_guard_or_stop_prevents_tag_persistence(tmp_path, monkeypatch, stopped):
    """Intention: observations never bypass the existing guarded write door."""
    pathway = _pathway(tmp_path, monkeypatch)
    done = _done(pathway, _delivery())
    if stopped:
        pathway.stop.raise_stop("ALL_STOP", by="test")
    else:
        # Intention: refuse precisely the new action, not its canonical source.
        def refuse(action):
            """Intention: represent a policy refusal at the one door."""
            raise Refusal("recording refused")
        pathway.guard = refuse
    clean, recorded = lookups.record(pathway, done, {"item": "work:a"}, "p", 200)
    assert recorded["outcome"] == ("halted" if stopped else "refused")
    assert list(lookups.observations(pathway.entries())) == []
    assert clean["value"] is None


def test_resume_replay_and_empty_context_cannot_invent_delivery(tmp_path, monkeypatch):
    """Intention: cached work results and no selected facts add no events."""
    pathway = _pathway(tmp_path, monkeypatch)
    envelope = _delivery()
    done = _done(pathway, envelope)
    replay = _done(pathway, envelope)
    assert replay["outcome"] == "already_done"
    clean, recorded = lookups.record(pathway, replay, {"item": "work:a"}, "p", 200)
    assert recorded is None and clean["value"] == envelope["result"]
    fleet = _fleet()
    empty = lookups.call_with_lookups(lambda *_: fleet.ask("fake", "x"),
                                      {"kind": "build"}, {"items": [], "text": ""})
    assert empty == "an answer"


@pytest.mark.parametrize('large_record', [False, True])
def test_loop_records_real_dispatch_and_preserves_failed_settlement(tmp_path, monkeypatch, large_record):
    """Intention: actual Loop integration preserves its existing outcome path."""
    from warp2.work.tests.test_loop import _loop
    fleet = _fleet()

    def worker(item, sliced):
        """Intention: answer without closing the work item's gap."""
        fleet.ask("fake", sliced["text"])
        return {"did": "no change"}

    machine = _loop(tmp_path, worker=worker)
    if large_record:
        original_encode = lookups.encode

        def large_encode(delivery, *args):
            """Intention: preserve a real delivery but force canonical evidence offload."""
            delivery = deepcopy(delivery)
            for call in delivery['calls']:
                call['selected'][0]['why'] = 'source provenance ' * 1000
            return original_encode(delivery, *args)

        monkeypatch.setattr(lookups, 'encode', large_encode)
    monkeypatch.setattr(machine.hands, "can_do", lambda *_: False)
    monkeypatch.setattr(machine, "make_cycle", lambda: None)
    monkeypatch.setattr(machine, "_existing_test", lambda *_: None)
    report = machine.pass_once(index=True)
    assert report["settled"]["passed"] is False
    assert report["lookups"]["outcome"] == "ok"
    entries = machine.pathway.entries()
    assert len(list(lookups.observations(entries, evidence=machine.pathway.evidence))) == 1
    assert "settle_work" in {entry["verb"] for entry in entries}
    assert not machine.store.current(subject="lookup:")


def test_large_lookup_record_and_replay_count_full_evidence_once(tmp_path, monkeypatch):
    """Intention: a compact journal reference is not the delivered tag batch."""
    pathway = _pathway(tmp_path, monkeypatch)
    envelope = _delivery()
    envelope[lookups.ENVELOPE]['calls'][0]['selected'][0]['why'] = 'source provenance ' * 1000
    done = _done(pathway, envelope)
    args = (pathway, done, {'item': 'work:a'}, 'pass:large', 200)
    _, recorded = lookups.record(*args)
    assert recorded['entry']['value']['shape'] == 'json'
    assert recorded['entry']['value']['bytes'] > 4096
    _, replay = lookups.record(*args)
    assert replay['outcome'] == 'already_done'
    assert lookups.frequency([recorded['entry'], replay['entry']], evidence=pathway.evidence) == {
        'verified_fact_deliveries': {'fact-a': 1, 'fact-b': 1}, 'unverified_calls': 0}
    with pytest.raises(ValueError, match='requires its evidence reader'):
        lookups.frequency([recorded['entry']])
    reference = recorded['entry']['value']
    monkeypatch.setattr(pathway.evidence, 'text', Mock(side_effect=KeyError(reference['evidence'])))
    with pytest.raises(KeyError):
        lookups.frequency([recorded['entry']], evidence=pathway.evidence)
