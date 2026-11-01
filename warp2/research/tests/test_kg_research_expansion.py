# WARP2/warp2/research/tests/test_kg_research_expansion.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/research/tests/test_kg_research_expansion.py
#  Used by   : pytest.
#  Uses      : warp2/research/look.py, warp2/research/wonder.py,
#              warp2/work/sources.py, warp2/store/store.py.
#  Description:
#    Tests that research actively populates the Knowledge Graph with structured
#    concepts, summaries, and functional definitions, and that the system
#    proactively explores the knowledge frontier.
#  User intention (Andrew):
#    "it should be allowed to and want to do reserch that just fills out the kg
#    in a significant way that gains knowlage and therefore adds some function
#    to the warp"
# ============================================================================
from __future__ import annotations

import pytest

from warp2.record.evidence import Evidence
from warp2.research.look import Look
from warp2.research.need import Needs
from warp2.research.wonder import Wonder
from warp2.store.overgraph import Overgraph
from warp2.store.projects import Projects
from warp2.store.questions import TO_ASK, Questions
from warp2.store.store import Store
from warp2.work import sources
from warp2.work.queue import WorkQueue


def _env(tmp_path, fetch=None):
    store = Store(tmp_path / "state", run="test", view_path=tmp_path / "view.sqlite3")
    overgraph = Overgraph(store)
    store.distiller = overgraph
    evidence = Evidence(tmp_path / "evidence")
    needs = Needs(store)
    queue = WorkQueue(store)
    look = Look(store, evidence=evidence, fetch=fetch)
    wonder = Wonder(store, needs, queue)
    return store, overgraph, needs, queue, look, wonder


def test_research_extracts_concepts_and_populates_kg(tmp_path):
    """Research extracts definitions, functional concepts, and summaries into the KG."""
    article_text = (
        "Spatial Transformer Networks (STN) allow spatial manipulation of data within neural networks. "
        "The action of the transformation is conditioned on individual data instances. "
        "Contrastive representation learning provides self-supervised embeddings by contrasting positive and negative pairs. "
        "This architecture significantly improves invariance to geometric transformations. "
        "Spatial manipulation within neural networks enables learning invariant representations across diverse vision domains and complex datasets."
    )
    assert len(article_text) >= 400

    fetch = lambda q: [{"url": "https://en.wikipedia.org/wiki/Spatial_Transformer", "text": article_text}]
    store, overgraph, needs, queue, look, wonder = _env(tmp_path, fetch=fetch)

    raised = needs.raise_need("project:centering_image", "how is spatial transformer normally done and what makes it work")
    need_id = raised["need"]

    result = look.about(need_id)
    assert result["found"] is True

    # 1. Finding has summary attribute
    findings = store.current(relation="supports", obj="project:centering_image")
    finding_id = [f["subject"] for f in findings if str(f["subject"]).startswith("finding:")][0]
    summaries = store.current(subject=finding_id, attr="summary")
    assert summaries, "finding should have a summary attribute"
    assert "Spatial Transformer Networks" in str(summaries[0]["value"])

    # 2. Structured concepts exist in the KG
    concepts = [f["subject"] for f in store.current(attr="kind") if f["value"] == "concept"]
    assert len(concepts) >= 1, "at least one structured concept should be extracted"

    stn_concepts = [c for c in concepts if "spatial_transformer" in c]
    assert stn_concepts, f"concept:spatial_transformer... should be extracted, got: {concepts}"
    stn_id = stn_concepts[0]

    # Concept has definition and name
    defs = store.current(subject=stn_id, attr="definition")
    assert defs, "concept should have definition"
    assert "Spatial Transformer" in defs[0]["value"]

    # Concept supports the project/subject
    supports = store.current(subject=stn_id, relation="supports", obj="project:centering_image")
    assert supports, "concept should support project:centering_image"

    # Finding derives the concept
    derives = store.current(subject=finding_id, relation="derives", obj=stn_id)
    assert derives, "finding should derive the concept"

    # 3. Overgraph distiller indexed the concept in the tag network
    terms = overgraph.terms_of(stn_id)
    assert terms, "overgraph should have indexed terms for the concept"


def test_wonder_frontier_wonder_proactively_identifies_unresearched_areas(tmp_path):
    """Frontier wonder proactively raises research questions for unresearched project areas."""
    store, overgraph, needs, queue, look, wonder = _env(tmp_path)

    projects = Projects(store, tmp_path / "tree")
    projects.open("BEHEMOTH_EYE", "concept and action population architecture")
    projects.add_area("BEHEMOTH_EYE", "competitive_learning", "population of concept models competing to fire")

    result = wonder.frontier_wonder(projects=projects, limit=3)
    assert result["count"] >= 1
    assert any("competitive" in n.lower() or "behemoth" in n.lower()
               for n in [f["value"] for f in store.current(attr="question")])


def test_unanswered_needs_derives_frontier_work_when_sparse(tmp_path):
    """Frontier wonder raises needs for active projects and unanswered_needs derives research work."""
    store, overgraph, needs, queue, look, wonder = _env(tmp_path)
    projects = Projects(store, tmp_path / "tree")
    projects.open("CENTERING_IMAGE", "centering training through image generation")
    projects.add_area("CENTERING_IMAGE", "spatial_normalization", "normalize input orientation and scale")

    # Wonder proactively raises frontier needs for the unresearched project area
    wonder.frontier_wonder(projects=projects, limit=3)
    derived = sources.unanswered_needs(needs, limit=10, store=store, projects=projects)
    assert len(derived) >= 1
    assert derived[0]["kind"] == "research"
    assert "research" in derived[0]["id"]


def test_doctor_distinguishes_advisory_notes_from_blocking_holds(tmp_path, capsys):
    """doctor treats to_ask notes as advisory and not as fatal holding trouble."""
    from warp2 import run
    root = tmp_path / "tree"
    root.mkdir()
    state = tmp_path / "state"

    machine = run.build(root, state)
    # Add an unstated intention note (TO_ASK)
    machine.questions.ask("projects/demo/part.py", "nobody has said what this is for — what is it for?", kind=TO_ASK)

    run.main(["doctor", "--root", str(root), "--state", str(state)])
    out = capsys.readouterr().out

    assert "advisory: 1 unstated intention note(s) for Andrew" in out
    assert "are held by an open question" not in out
