# WARP3/warp2/research/tests/test_governor.py
# Pathway   : WARP3/warp2/research/tests/test_governor.py
# Used by   : pytest.
# Uses      : research governor, look, needs, wonder, store and work queue.
# Description: Regression checks for bounded, useful research.
# User intention: Stop repetitive research that does not advance projects.
from pathlib import Path


def test_source_count_does_not_prove_other_questions(tmp_path):
    """Intention: fetched pages are evidence to inspect, not blanket subject proof."""
    store = _store(tmp_path)
    needs = Needs(store)
    pending = needs.raise_need("project:demo", "does the model generalize?")
    gov = ResearchGovernor(store)
    gov.record_lookup("project:demo", found=True, sources_count=4)
    assert not gov.is_proven("project:demo")
    assert pending["need"] in [row["need"] for row in needs.open_needs()]
    gov.grant_proven("project:demo", reason="explicit reviewed evidence")
    assert gov.is_proven("project:demo")
import pytest

from warp2.store.store import Store
from warp2.research.governor import ResearchGovernor
from warp2.research.look import Look, extract_search_query
from warp2.research.need import Needs, OPEN, PROVEN, ANSWERED
from warp2.research.wonder import Wonder
from warp2.work.queue import WorkQueue


def _store(tmp_path):
    return Store(tmp_path / "store")


def test_degenerate_targets_are_named(_tmp_path=None):
    """Intention (2026-10-09, fix 5.3): tickets and raw hashes are not topics; real words are."""
    assert ResearchGovernor.degenerate("need:0183897e103b6dc6")
    assert ResearchGovernor.degenerate("work:research:0183897e103b6dc6")
    assert ResearchGovernor.degenerate("0183897e103b6dc6a012")
    assert ResearchGovernor.degenerate("project:centering_image") == ""
    assert ResearchGovernor.degenerate("bounding box detection") == ""


def test_grant_proven_closes_open_needs(tmp_path):
    store = _store(tmp_path)
    needs = Needs(store)
    gov = ResearchGovernor(store)

    need = needs.raise_need("concept:bounding_box",
                            "what is the usual way to do the test of bounding box")
    assert need["need"] in [n["need"] for n in needs.open_needs()]

    res = gov.grant_proven("concept:bounding_box", reason="verified by unit tests")
    assert res["status"] == "generally_proven"
    assert res["closed_needs"] == 1
    assert gov.is_proven("concept:bounding_box") is True

    # Need should no longer be open
    assert need["need"] not in [n["need"] for n in needs.open_needs()]
    # may_research should now reject redundant direct lookup
    allowed, why = gov.may_research("concept:bounding_box")
    assert allowed is False
    assert "already granted as generally proven" in why


def test_frequency_and_recency_cooldown(tmp_path):
    store = _store(tmp_path)
    gov = ResearchGovernor(store, cooldown_seconds=600, max_attempts=2)

    subject = "project:centering_image"
    allowed, _ = gov.may_research(subject)
    assert allowed is True

    # First lookup (empty)
    gov.record_lookup(subject, found=False)
    allowed, _ = gov.may_research(subject)
    assert allowed is True

    # Second lookup reaches max_attempts
    gov.record_lookup(subject, found=False)
    allowed, why = gov.may_research(subject)
    assert allowed is False
    assert "cooling down" in why


def test_a_cooldown_whose_clock_cannot_be_read_still_holds(tmp_path):
    """Intention: the timestamp read fell through to "permitted" when it could
    not be parsed, so a subject that had spent its whole count with an
    unreadable `last_researched_at` was looked up again for ever — the loop
    this governor exists to end. A cooldown fails CLOSED.
    """
    store = _store(tmp_path)
    gov = ResearchGovernor(store, cooldown_seconds=600, max_attempts=1)

    subject = "project:centering_image"
    gov.record_lookup(subject, found=False)
    store.assert_fact(subject, "has", attr="last_researched_at", value="not a time at all")

    allowed, why = gov.may_research(subject)
    assert allowed is False
    assert "cannot be read" in why


def test_extended_concepts_discovery(tmp_path):
    store = _store(tmp_path)
    gov = ResearchGovernor(store)

    # For centering
    concepts = gov.extended_concepts("project:centering_image", limit=3)
    assert len(concepts) >= 1
    assert any("bounding box" in c or "spatial" in c or "contrastive" in c for c in concepts)

    # For behemoth_eye
    eye_concepts = gov.extended_concepts("project:behemoth_eye", limit=3)
    assert len(eye_concepts) >= 1
    assert any("learning" in c or "sparse" in c or "clustering" in c for c in eye_concepts)


def test_confirm_finding_into_knowledge_graph(tmp_path):
    store = _store(tmp_path)
    gov = ResearchGovernor(store)

    concept_id = gov.confirm_finding(
        need="need:test1234",
        concept="spatial transformer networks",
        source={"url": "https://en.wikipedia.org/wiki/Spatial_Transformer_Network"}
    )
    assert concept_id.startswith("concept:")

    facts = store.current(subject=concept_id)
    assert any(f.get("attr") == "name" and "spatial transformer networks" in f.get("value") for f in facts)
    assert any(f.get("attr") == "source_url" for f in facts)


def test_extract_search_query_cleans_prompts():
    q1 = "what is the usual way to do the test of trainer.py"
    assert extract_search_query(q1) == "trainer"

    q2 = "what is the best known practice for research of project:centering_image and what should it be for"
    assert extract_search_query(q2) == "centering image"

    q3 = "how is activation_cycle normally done and what makes it work"
    assert extract_search_query(q3) == "activation cycle"


def test_look_about_with_governor_handles_proven_and_cooldown(tmp_path):
    store = _store(tmp_path)
    needs = Needs(store)
    gov = ResearchGovernor(store, cooldown_seconds=600, max_attempts=1)

    fetched = []
    def dummy_fetch(q):
        fetched.append(q)
        return [{"url": "https://en.wikipedia.org/wiki/Pytest", "text": "Pytest is a testing framework for python " * 20}]

    look = Look(store, fetch=dummy_fetch, governor=gov)

    # 1. Successful lookup
    n1 = needs.raise_need("project:master", "what is the usual way to do the test of master")
    res1 = look.about(n1["need"])
    assert res1["found"] is True
    assert len(fetched) == 1

    # 2. Grant proven -> subsequent need immediately marked proven without fetch
    gov.grant_proven("project:master")
    n2 = needs.raise_need("project:master", "what is the best known practice for build of master")
    res2 = look.about(n2["need"])
    assert res2["state"] == "proven"
    assert len(fetched) == 1  # Did not fetch again!


def test_granting_a_subject_proven_closes_needs_through_their_own_door(tmp_path):
    """Intention: the governor wrote `state` and `settled_because` onto
    `need:` subjects itself, as bare literals, while `need.py` owns that lane
    and writes the same two attributes from its own constants. Two writers on
    one lane — the standing rule of 2026-09-04, and the shape that produced
    118 doubled attributes. The governor now asks the lane's door.
    """
    import inspect
    from warp2.research.governor import ResearchGovernor
    from warp2.research.need import PROVEN, Needs

    store = _store(tmp_path)
    needs = Needs(store)
    raised = needs.raise_need("project:centering_image", "what does centering an image actually mean here?")
    need = raised["need"]

    gov = ResearchGovernor(store)
    out = gov.grant_proven("project:centering_image", reason="read enough")

    assert out["closed_needs"] == 1
    state = [f.get("value") for f in store.current(subject=need, attr="state")]
    assert state == [PROVEN], state
    because = [f.get("value") for f in store.current(subject=need, attr="settled_because")]
    assert len(because) == 1 and "generally proven" in because[0]

    body = inspect.getsource(ResearchGovernor.grant_proven)
    written = [line for line in body.splitlines() if "assert_fact" in line]
    joined = " ".join(written)
    assert 'attr="state"' not in joined, "the governor still writes the needs lane itself"
    assert 'attr="settled_because"' not in joined
