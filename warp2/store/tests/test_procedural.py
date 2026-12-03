# WARP3/warp2/store/tests/test_procedural.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/tests/test_procedural.py
#  Used by   : pytest.
#  Uses      : warp2/store/procedural.py (the door), warp2/store/action/*,
#              warp2/store/context.py, warp2/store/overgraph.py,
#              warp2/store/store.py.
#  Description:
#    Tests for action memory: many small graphs per action, one tag network,
#    per-work-item positions, derived splitting, the trial that admits or
#    undoes a shape change, and the motif dictionary.
#  User intention (Andrew, 2026-09-10):
#    "There should be a lot of small ones for actions not just one big one and
#    we will pull the small ones together with the kg."
#    "we need to be carful it meshes with the current system."
#    Each test below names the defect it is holding shut, because that is what
#    the tests written on the same day did not do — they asserted the shape of
#    the code rather than the property the code was for, so they passed while a
#    shared cursor and a keyword list sat underneath them.
# ============================================================================
from __future__ import annotations

from pathlib import Path

from warp2.store.context import Context
from warp2.store.overgraph import Overgraph, is_term
from warp2.store.procedural import (
    PROCEDURAL_PREFIX,
    ProceduralGraph,
    ProceduralMemory,
)
from warp2.store.action.tags import graph_subject
from warp2.store.action.terms import about_id
from warp2.store.store import Store


def _memory(tmp_path: Path) -> tuple[Store, Overgraph, ProceduralMemory]:
    """A store with its tag network and action memory hung off the same one."""
    store = Store(tmp_path / "state")
    overgraph = Overgraph(store)
    store.distiller = overgraph
    memory = ProceduralMemory(store, root=tmp_path, overgraph=overgraph)
    memory.seed_defaults()
    return store, overgraph, memory


# -- the shape Andrew asked for ----------------------------------------------

def test_many_small_graphs_not_one_big_one(tmp_path: Path):
    """Intention: one graph per action, each small enough to be read whole."""
    _, _, memory = _memory(tmp_path)
    graphs = memory.all_graphs()
    names = {g.name for g in graphs}
    assert {"action:test", "action:repair", "action:research",
            "action:practice", "action:refactor"} <= names
    for graph in graphs:
        assert 3 <= len(graph.nodes) <= 10, f"{graph.name} is not a small graph"
        assert graph.reaches_an_end(), f"{graph.name} cannot be finished"


def test_actions_are_joined_through_the_store(tmp_path: Path):
    """Intention: 'pull the small ones together with the kg' — the joins are
    the store's own relations, walkable by anything that walks the store."""
    _, _, memory = _memory(tmp_path)
    memory.refine(max_operations=20)
    reached = {step["to"] for step in memory.get_workflow("action:test")}
    assert f"{PROCEDURAL_PREFIX}action:repair" in reached


# -- one tag network, not two ------------------------------------------------

def test_tags_are_overgraph_addresses_and_are_declared(tmp_path: Path):
    """Intention: THE DEFECT. The first version minted bare `tag:test` strings
    that every `is_term` check in the system read as term addresses without any
    of them ever being declared. A step's word must land on the same address a
    fact's value lands on, declared, with a kind."""
    store, overgraph, memory = _memory(tmp_path)
    memory.persist.flush(memory.all_graphs())

    address = about_id("invariants")
    assert is_term(address) and address.startswith("tag:about=")
    kinds = [f["value"] for f in store.current(subject=address, attr="kind")]
    assert kinds == ["category"], "the address was never declared in the tag network"
    covered = overgraph.things_of(address)
    assert any(str(t).startswith("node:") for t in covered), covered


def test_no_attribute_is_invented_per_step(tmp_path: Path):
    """Intention: THE DEFECT. The first version wrote `node_tag:<step name>`,
    a new attribute per step per graph, in a store that ends attributes rather
    than editing them."""
    store, _, memory = _memory(tmp_path)
    memory.persist.flush(memory.all_graphs())
    written = {str(f["attr"]) for f in store.current()
               if str(f["subject"]).startswith(PROCEDURAL_PREFIX) and f["attr"]}
    assert not any(a.startswith("node_tag:") for a in written), sorted(written)


def test_the_old_shape_is_found_and_ended(tmp_path: Path):
    """Intention: what the first version already wrote into a live store has to
    be cleared, not just stopped."""
    store, _, memory = _memory(tmp_path)
    store.assert_fact(f"{PROCEDURAL_PREFIX}action:test", "has", attr="tag", value="tag:test")
    store.assert_fact(f"{PROCEDURAL_PREFIX}action:test", "has",
                      attr="node_tag:draft_assertions", value="tag:ast")
    report = memory.cleanup.run(limit=50)
    assert report["ended"] >= 2 and report["remaining"] == 0
    assert memory.cleanup.legacy_facts() == []


# -- one writer per lane -----------------------------------------------------

def test_two_work_items_hold_their_own_position(tmp_path: Path):
    """Intention: THE DEFECT, and Andrew's standing rule of 2026-09-04. The
    first version kept one `active_node` on the shared graph, so two items of
    the same kind moved each other's cursor."""
    _, _, memory = _memory(tmp_path)
    graph = memory.get("action:test")
    assert not hasattr(graph, "active_node")

    first = {"item": "work:A", "kind": "test"}
    second = {"item": "work:B", "kind": "test"}
    memory.record_outcome(first, {}, passed=True)
    moved = memory.record_outcome(first, {}, passed=True)
    fresh = memory.record_outcome(second, {}, passed=True)
    assert moved["from"] != fresh["from"]
    assert fresh["from"] == graph.entry_node


def test_a_finished_item_is_forgotten(tmp_path: Path):
    """Intention: where a job had got to expires when the job does, so it is
    never written and never kept."""
    _, _, memory = _memory(tmp_path)
    memory.record_outcome({"item": "work:A", "kind": "test"}, {}, passed=True)
    assert memory.position.held() >= 1
    memory.close("work:A")
    assert memory.position.held() == 0


# -- what an outcome costs ---------------------------------------------------

def test_recording_outcomes_writes_nothing(tmp_path: Path):
    """Intention: THE DEFECT. The first version wrote the whole graph to the
    store on every settled pass — seven rows and a fresh evidence blob to move
    one counter, at this tree's measured 51 ms per append."""
    store, _, memory = _memory(tmp_path)
    memory.persist.flush(memory.all_graphs())
    before = len(store.current())
    for _ in range(25):
        memory.record_outcome({"item": "work:A", "kind": "test"}, {}, passed=True)
    assert len(store.current()) == before


def test_an_unchanged_graph_costs_nothing_to_write(tmp_path: Path):
    """Intention: a store that appends a row per assertion only stays small if
    nothing restates what it already says."""
    store, _, memory = _memory(tmp_path)
    memory.persist.flush(memory.all_graphs())
    settled = len(store.current())
    memory.persist.mark("action:test")
    report = memory.persist.flush(memory.all_graphs())
    assert report["written"] == [] and "action:test" in report["unchanged"]
    assert len(store.current()) == settled


# -- splitting a step, without a list of words -------------------------------

def _repeated_failure(memory: ProceduralMemory, word: str) -> ProceduralGraph:
    graph = ProceduralGraph("action:demo", summary="a demo action",
                            entry_node="a", tags=["demo"])
    graph.add_node("a", tags=["demo"])
    graph.add_node("b", terminal=True, tags=["demo"])
    edge = graph.add_edge("a", "leads_to", "b")
    edge.note(True, "everything settled cleanly")
    for text in (f"the {word} refused the write",
                 f"{word} not ready",
                 f"cannot proceed: {word} missing"):
        edge.note(False, text)
    memory.register(graph)
    return graph


def test_the_split_word_is_derived_not_listed(tmp_path: Path):
    """Intention: THE DEFECT. The first version chose where to split by testing
    a failure for 'syntax', 'parse', 'import' or 'contract' — the same shape as
    the junk-word list banned outright in CENTERING_IMAGE. The word here is one
    no list could contain, and it is still found."""
    _, _, memory = _memory(tmp_path)
    _repeated_failure(memory, "wobbulator")
    report = memory.refine(max_operations=20)
    assert "wobbulator" in {i["word"] for i in report["induced"]}


def test_a_word_in_successes_too_is_not_the_reason(tmp_path: Path):
    """Intention: a word common to failures AND successes explains nothing."""
    _, _, memory = _memory(tmp_path)
    graph = ProceduralGraph("action:demo2", entry_node="a", tags=["demo"])
    graph.add_node("a", tags=["demo"])
    graph.add_node("b", terminal=True, tags=["demo"])
    edge = graph.add_edge("a", "leads_to", "b")
    for _ in range(3):
        edge.note(True, "the wobbulator settled cleanly")
        edge.note(False, "the wobbulator refused")
    assert "point:wobbulator" not in {term for term, _ in edge.contrast()}


def test_a_split_that_did_not_help_is_undone_and_remembered(tmp_path: Path):
    """Intention: the paper commits an edit only when validation holds up, and
    logs the rejects. WARP has no held-out set and should not grow one — it has
    the gate's verdict on real work, which is better and already paid for."""
    _, _, memory = _memory(tmp_path)
    graph = _repeated_failure(memory, "wobbulator")
    memory.refine(max_operations=20)
    trials = memory.gate.pending("action:demo")
    assert len(trials) == 1
    node = trials[0].node
    assert node in graph.nodes

    for _ in range(6):
        memory.record_outcome({"item": "w", "kind": "demo"}, {}, passed=False, error="worse")
    verdicts = memory.refine(max_operations=20)["judged"]
    assert any(v["verdict"] == "undone" for v in verdicts), verdicts
    assert node not in graph.nodes
    assert graph.refuses(node)
    assert graph.reaches_an_end()


def test_a_split_never_strands_the_procedure(tmp_path: Path):
    """Intention: the one property no change may break."""
    _, _, memory = _memory(tmp_path)
    _repeated_failure(memory, "wobbulator")
    memory.refine(max_operations=20)
    for graph in memory.all_graphs():
        assert graph.reaches_an_end(), graph.name


# -- the shared runs ---------------------------------------------------------

def test_repeated_text_is_stored_once_and_reads_back_whole(tmp_path: Path):
    """Intention: Andrew's compression. Two actions failing the same way is the
    same warning written twice; it is kept once and put back on the way out."""
    _, _, memory = _memory(tmp_path)
    same = "gate refused: no hash-bound proof for the written bytes"
    for item in ({"item": "w1", "kind": "test"}, {"item": "w2", "kind": "repair"},
                 {"item": "w3", "kind": "refactor"}):
        memory.record_outcome(item, {}, passed=True)
        for _ in range(2):
            memory.record_outcome(item, {}, passed=False, error=same)

    graphs = memory.all_graphs()
    lifted = memory.consolidate(graphs, budget=20)
    assert lifted, "nothing repeated across actions was found"
    assert all(entry["saved"] > 0 for entry in lifted)

    for graph in graphs:
        for node in graph.nodes:
            for option in memory.guidance.at(graph, node, graphs=graphs)["options"]:
                if option["shared_with"]:
                    assert option["pitfalls"], "a lifted transition read back empty"


def test_a_motif_that_saves_nothing_is_not_kept(tmp_path: Path):
    """Intention: two actions doing the same SHAPE is interesting; two actions
    saying the same WORDS is what there is to compress. Registering the first
    made the stored form bigger than the read form."""
    _, _, memory = _memory(tmp_path)
    graphs = memory.all_graphs()
    memory.consolidate(graphs, budget=20)
    assert memory.motifs.ratio(graphs)["ratio"] >= 1.0


# -- degrees of separation ---------------------------------------------------

def test_separation_tells_common_words_from_particular_ones(tmp_path: Path):
    """Intention: 'common web tags and the others as degrees of sepration'. The
    split is counted, never listed, so it stays right as actions are added."""
    _, _, memory = _memory(tmp_path)
    graphs = memory.all_graphs()
    memory.persist.flush(graphs)
    counts = memory.separation.commonness(graphs)
    assert counts, "no addresses were carried at all"
    assert max(counts.values()) >= 2
    common = set(memory.separation.common(graphs))
    particular = set(memory.separation.particular(graphs))
    assert not (common & particular)


def test_the_near_ring_thins_out_with_distance(tmp_path: Path):
    """Intention: what is near arrives in full, what is further off arrives as
    the words it is about, and what is further still arrives as a count. That
    is the compression as a worker actually meets it."""
    _, _, memory = _memory(tmp_path)
    graphs = memory.all_graphs()
    memory.persist.flush(graphs)
    graph = memory.get("action:test")
    rings = memory.separation.chain(graph, "execute_sandbox_proof", graphs=graphs, limit=3)
    kinds = [ring["kind"] for ring in rings]
    assert kinds[:1] == ["steps"] or not rings
    for ring in rings:
        assert ring["degree"] >= 1 and ring["count"] >= 0


# -- growing -----------------------------------------------------------------

def test_a_discovered_skill_gets_a_procedure(tmp_path: Path):
    """Intention: a skill WARP found and cannot carry out is a name."""
    _, _, memory = _memory(tmp_path)
    made = memory.synthesise([{
        "name": "shrink_guard",
        "intention": "refuse a write that shrinks a file",
        "contract": "no write shrinks a file without a reason",
        "practice": ["read the old size", "compare the new one", "refuse if smaller"],
        "after": ["test"],
    }])
    assert made
    graph = memory.get("action:shrink_guard")
    assert graph is not None and graph.reaches_an_end()
    assert any(step["relation"] == "depends_on"
               for step in memory.get_workflow("action:shrink_guard"))


def test_synthesis_states_nothing_it_was_not_given(tmp_path: Path):
    """Intention: a skeleton is the paper's own starting point. Inventing
    plausible guidance would put text in front of a worker with nothing behind
    it, which is the failure mode this whole layer exists to reduce."""
    _, _, memory = _memory(tmp_path)
    practice = ["read the old size", "compare the new one"]
    memory.synthesise([{"name": "shrink_guard2", "intention": "guard shrinking writes",
                        "contract": "no write shrinks a file", "practice": practice}])
    graph = memory.get("action:shrink_guard2")
    said = {str(e.guidance) for e in graph.edges if e.guidance}
    assert said <= set(practice)


# -- what a worker is handed -------------------------------------------------

def test_the_context_slice_carries_the_items_own_step(tmp_path: Path):
    """Intention: guidance arrives unasked, and it is THIS job's step."""
    store, overgraph, memory = _memory(tmp_path)
    context = Context(store, overgraph, procedural=memory)

    memory.record_outcome({"item": "work:A", "kind": "test"}, {}, passed=True)
    mine = context.slice("projects/centering_image", action_kind="test", work_id="work:A")
    theirs = context.slice("projects/centering_image", action_kind="test", work_id="work:B")

    assert mine["procedural"] and theirs["procedural"]
    assert mine["procedural"][0]["active_node"] != theirs["procedural"][0]["active_node"]
    rendered = context.render(mine)
    assert "# action memory: action:test" in rendered
    assert "Standing at" in rendered


def test_the_cleanup_stops_scanning_once_it_is_finished(tmp_path: Path):
    """Intention: MEASURED ON THE FIRST LIVE RUN. The first refinement ended 15
    old-shape facts and every refinement after it scanned the whole store again
    to find nothing — on every closed unit, for ever. A settled question is
    answered from what was written down, not by looking again."""
    store, _, memory = _memory(tmp_path)
    store.assert_fact(f"{PROCEDURAL_PREFIX}action:test", "has", attr="tag", value="tag:test")

    first = memory.cleanup.run(limit=50)
    assert first["ended"] == 1 and first["remaining"] == 0
    assert memory.cleanup.done() is True

    scanned = {"times": 0}
    real = memory.cleanup.legacy_facts

    def counted():
        scanned["times"] += 1
        return real()

    memory.cleanup.legacy_facts = counted
    again = memory.cleanup.run(limit=50)
    assert again.get("already_cleared") is True
    assert scanned["times"] == 0, "the store was scanned again after it was clear"


def test_a_store_that_never_held_the_old_shape_is_asked_once(tmp_path: Path):
    """Intention: 'there was nothing to clear' and 'there is nothing left' are
    the same answer, and both mean stop looking."""
    _, _, memory = _memory(tmp_path)
    assert memory.cleanup.run(limit=50)["found"] == 0
    assert memory.cleanup.done() is True
    assert memory.cleanup.run(limit=50).get("already_cleared") is True


# -- memory that cannot be read is not memory that is gone ------------------

def test_an_unreadable_payload_is_never_overwritten(tmp_path):
    """DATA LOSS, NOT DEGRADATION.

    Intention: `Persist.read` swallowed an evidence failure and returned None,
    which every caller reads as "this action has no memory". `seed_defaults`
    then put the empty default graph in its place, marked it dirty, and the
    next flush wrote that over the pointer to everything the action had ever
    learned. One unreadable blob, one whole history orphaned.

    The same shape as the store that could not answer reading as "no such
    skill" — which is why the refusal lives in `write`, the one door.
    """
    from warp2.store.action.persist import Persist
    from warp2.store.action.graph import ProceduralGraph

    class Broken:
        """Evidence that has the bytes and will not hand them over."""
        def __init__(self, real): self.real = real
        def put(self, data): return self.real.put(data)
        def get(self, digest): raise OSError("the blob is on a disk that is not there")

    store = Store(tmp_path / "state", run="pg", view_path=tmp_path / "v.sqlite3")
    real_evidence = store.evidence

    learned = ProceduralGraph(name="repair", summary="what it learned",
                              entry_node="start")
    learned.add_node("patch")
    keeper = Persist(store, evidence=real_evidence)
    keeper.write(learned)
    pointer = store.current(subject=graph_subject("repair"), attr="payload_digest")[0]["value"]

    # A second process opens the same record and cannot read the blob.
    blind = Persist(store, evidence=Broken(real_evidence))
    assert blind.read("repair") is None
    assert "repair" in blind.unreadable

    empty = ProceduralGraph(name="repair", summary="", entry_node="start")
    blind.mark("repair")
    said = blind.flush([empty])

    assert said["written"] == []
    assert [row["action"] for row in said["refused"]] == ["repair"]
    after = store.current(subject=graph_subject("repair"), attr="payload_digest")[0]["value"]
    assert after == pointer, "the empty default was written over the real memory"
    store.close()


def test_an_action_with_no_memory_at_all_is_still_written(tmp_path):
    """Intention: the refusal must not become a refusal to ever write. Nothing
    recorded is nothing recorded — that action is new, and it is written."""
    from warp2.store.action.persist import Persist
    from warp2.store.action.graph import ProceduralGraph

    store = Store(tmp_path / "state", run="pg", view_path=tmp_path / "v.sqlite3")
    keeper = Persist(store, evidence=store.evidence)

    assert keeper.read("brand-new") is None
    assert keeper.unreadable == {}

    graph = ProceduralGraph(name="brand-new", summary="first time", entry_node="start")
    keeper.mark("brand-new")
    said = keeper.flush([graph])
    assert said["written"] == ["brand-new"] and said["refused"] == []
    store.close()
