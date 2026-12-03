# WARP3/warp2/research/tests/test_alternatives_research.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/research/tests/test_alternatives_research.py
#  Used by   : pytest.
#  Uses      : warp2/research/look.py, warp2/research/wonder.py,
#              warp2/work/loop.py, warp2/store/store.py.
#  Description:
#    Tests that WARP explores alternatives of any work performed and populates
#    the Knowledge Graph with alternate architectures, methods, and concepts.
#  User intention (Andrew):
#    "we also need to make sure it looks into alternatives of any work it does
#    and does research on that as well. If for nothing else to fill out the
#    knowlage of the kg"
# ============================================================================
from __future__ import annotations

import pytest

from warp2.record.evidence import Evidence
from warp2.research.look import Look, extract_search_query
from warp2.research.need import Needs
from warp2.research.wonder import Wonder
from warp2.store.overgraph import Overgraph
from warp2.store.projects import Projects
from warp2.store.store import Store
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


def test_alternatives_of_generates_valid_need_and_is_idempotent(tmp_path):
    """Wonder.alternatives_of creates a valid, phrased question and avoids duplicate asking."""
    store, overgraph, needs, queue, look, wonder = _env(tmp_path)

    need_id = wonder.alternatives_of("warp2/db/store.py", intention="persist temporal facts")
    assert need_id.startswith("need:")

    q_facts = store.current(subject=need_id, attr="question")
    assert len(q_facts) == 1
    question = q_facts[0]["value"]
    # Intention: "db store", NOT "store". A thing named by its last path
    # segment alone becomes a bare English word, and the open web answers the
    # word rather than the thing — measured on the live store 2026-09-10, where
    # `spot/balance.py` asked about "balance" and was told about a dietary
    # supplement. The folder is the rest of the name.
    assert "alternative approaches and methods for db store" in question
    assert "how do they compare" in question
    assert len(question.split()) >= 4
    assert len(question.split()) <= 40

    # Idempotent: asking again returns empty string
    again = wonder.alternatives_of("warp2/db/store.py", intention="persist temporal facts")
    assert again == ""


def test_extract_search_query_strips_alternative_boilerplates():
    """Search query cleaner extracts the core domain query from alternative questions."""
    q = "what are the leading alternative approaches and methods for sqlite database and how do they compare"
    extracted = extract_search_query(q)
    assert extracted == "sqlite database"


def test_look_records_alternative_to_and_alternate_path_in_kg(tmp_path):
    """When researching alternatives, Look asserts alternative_to, alternate_path, and concepts into KG."""
    article_text = (
        "RocksDB is an embeddable, persistent key-value storage engine developed by Meta. "
        "It is optimized for fast storage environments and server workloads requiring high throughput. "
        "LMDB provides a memory-mapped database architecture with transactions and crash resistance. "
        "Both systems operate as high performance alternatives to relational databases for structured embedded data. "
        "These embedded key-value storage engines enable low-latency point lookups and sequential scans across partitions."
    )
    assert len(article_text) >= 400

    fetch = lambda q: [{"url": "https://en.wikipedia.org/wiki/RocksDB", "text": article_text}]
    store, overgraph, needs, queue, look, wonder = _env(tmp_path, fetch=fetch)

    target_subject = "storage_engine"
    need_id = wonder.alternatives_of(target_subject, intention="embedded persistence")
    assert need_id

    result = look.about(need_id)
    assert result["found"] is True

    # Check alternate_path on target_subject
    alt_facts = store.current(subject=target_subject, attr="alternate_path")
    assert len(alt_facts) == 1
    alt_value = alt_facts[0]["value"]
    assert "RocksDB" in alt_value or "Lmdb" in alt_value.title()

    # Check alternative_to on concept entities
    concepts = store.current(relation="has", attr="alternative_to")
    assert len(concepts) >= 1
    for c in concepts:
        assert c["value"] == target_subject
        cid = c["subject"]
        # Must have concept metadata
        assert store.current(subject=cid, attr="kind")[0]["value"] == "concept"
        assert len(store.current(subject=cid, attr="name")) == 1
        assert len(store.current(subject=cid, attr="definition")) == 1
        # Must support the target
        sup = store.current(subject=cid, relation="supports", obj=target_subject)
        assert len(sup) == 1

    # Wonder._already_asked_alternatives should now report True for target_subject
    assert wonder._already_asked_alternatives(target_subject) is True


def test_frontier_wonder_explores_area_alternatives(tmp_path):
    """Frontier wonder proactively identifies areas and concepts lacking alternatives."""
    store, overgraph, needs, queue, look, wonder = _env(tmp_path)
    projects = Projects(store, tmp_path / "root")
    projects.open("apex", "autonomous development platform")
    projects.add_area("apex", "telemetry", "system activity capture")

    wondered = wonder.frontier_wonder(projects=projects, limit=4)
    assert wondered["count"] >= 1

    questions = [store.current(subject=n, attr="question")[0]["value"] for n in wondered["asked"]]
    # Should include telemetry principles or alternatives
    assert any("telemetry" in q for q in questions)


def test_the_question_names_its_subject_once():
    """Intention: found 2026-09-24 — "... for held out benchmarks for held out
    benchmarks in recursive_self_improvement_lab". Only new words of the
    purpose are added; a purpose that says nothing new is left out."""
    from warp2.research.wonder import Wonder
    wonder = Wonder.__new__(Wonder)
    wonder._is_banned_subject = lambda subject: False
    wonder._already_asked_alternatives = lambda subject: False
    wonder._ask = lambda subject, question, why: question
    same = wonder.alternatives_of("area:recursive_self_improvement_lab/held_out_benchmarks",
                                  "held out benchmarks in recursive_self_improvement_lab")
    assert same.count("held out benchmarks") == 1 and "recursive_self_improvement_lab" not in same
    new = wonder.alternatives_of("area:image_video_to_blender/material_generation",
                                 "generate PBR materials from photographs")
    assert "to generate PBR materials from photographs" in new


def test_a_subject_found_asked_is_not_read_from_the_kg_again(tmp_path):
    """Intention (2026-11-22, measured: 6,478 frontier passes asked nothing and took 40 hours in four days): once a
    subject's alternatives are found asked, a later pass answers from what this process knows, without the KG."""
    store, overgraph, needs, queue, look, wonder = _env(tmp_path)
    assert wonder.alternatives_of("warp2/db/store.py", intention="persist temporal facts")
    assert wonder._already_asked_alternatives("warp2/db/store.py")
    reads = []
    current = store.current

    def counted(*args, **kwargs):
        reads.append(kwargs)
        return current(*args, **kwargs)

    store.current = counted
    assert wonder._already_asked_alternatives("warp2/db/store.py")
    assert wonder.alternatives_of("warp2/db/store.py") == ""
    assert reads == []
    assert not wonder._already_asked_alternatives("warp2/db/other.py") and reads
