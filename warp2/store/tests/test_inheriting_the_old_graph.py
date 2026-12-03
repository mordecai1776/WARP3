# WARP3/warp2/store/tests/test_inheriting_the_old_graph.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/tests/test_inheriting_the_old_graph.py
#  Used by   : pytest.
#  Uses      : warp2/store/inherit.py, warp2/store/store.py.
#  Description:
#    The whole carry held to what it promises: everything arrives, the useful
#    part arrives first, the edges arrive at all, a model's words are never
#    stated as Andrew's, and an interrupted read resumes where it stopped.
#  User intention (Andrew, 2026-09-07):
#    "The new should have all the information from the old in the first place."
# ============================================================================
from __future__ import annotations

import json

from warp2.store.inherit import EDGES, FIRST, REST, Inheritance, rank_of
from warp2.store.store import Store


def _graph(tmp_path, nodes, edges=()):
    path = tmp_path / "graph.json"
    path.write_text(json.dumps({"nodes": list(nodes), "edges": list(edges)}),
                    encoding="utf-8")
    return path


def _machine(tmp_path):
    store = Store(tmp_path / "state" / "store", run="inherit",
                  view_path=tmp_path / "view.sqlite3")
    return store, Inheritance(store, tmp_path / "state")


NODES = [
    {"id": "backlog_one", "type": "artifact", "status": "NEEDS_BUILD",
     "label": "a thing nobody built", "intention": "build the thing"},
    {"id": "an_incident", "type": "incident", "status": "LOGGED",
     "label": "the graph was wiped", "reason": "a slice save overwrote it"},
    {"id": "a_built_file", "type": "file", "status": "BUILT",
     "label": "something that exists", "path": "apex/core/thing.py"},
    {"id": "backlog_two", "type": "user_question", "status": "answered",
     "label": "what should this do?"},
]
EDGE_ROWS = [
    {"from": "an_incident", "to": "a_built_file", "type": "supports",
     "summary": "the incident is evidence about the file"},
    {"from": "backlog_one", "to": "backlog_two", "type": "invented_relation",
     "summary": "a relation WARP3 has no word for"},
]


def test_everything_arrives_including_the_edges(tmp_path):
    """THE OLD CARRY TOOK 107 OF 78,883 NODES AND NO EDGES AT ALL.

    Intention: it was told to take outcomes and it took them. This is the other
    instruction — everything comes, and 54,166 statements about how things
    relate stop being the part nobody carried.
    """
    store, carry = _machine(tmp_path)
    report = carry.prepare(_graph(tmp_path, NODES, EDGE_ROWS))
    assert report["done"]
    assert report["read"] == len(NODES) + len(EDGE_ROWS)
    while not carry.take_one()["done"]:
        pass
    assert store.current(subject="an_incident", attr="label")
    assert store.current(subject="backlog_one", attr="label")
    assert [f["object"] for f in store.current(subject="an_incident", relation="supports")] \
        == ["a_built_file"]


def test_the_useful_part_is_taken_before_the_backlog(tmp_path):
    """Intention: Andrew asked for all of it with the useful part first. An
    ordering that only holds while the batches are being SORTED is not an
    ordering — the taking has to respect it too."""
    store, carry = _machine(tmp_path)
    carry.prepare(_graph(tmp_path, NODES, EDGE_ROWS))
    waiting = carry.pending()
    assert waiting == sorted(waiting)
    # Designs and outcomes, then the edges, then the bulk — cheapest and most
    # valuable first, so there is a real place to stop.
    assert waiting[0].startswith(f"{FIRST}-")
    assert [name[0] for name in waiting] == sorted(name[0] for name in waiting)
    assert any(name.startswith(f"{EDGES}-") for name in waiting)
    assert waiting[-1].startswith(f"{REST}-")
    first = json.loads((carry.home / waiting[0]).read_text(encoding="utf-8"))
    carried = {node["id"] for node in first["nodes"]}
    assert carried == {"an_incident", "a_built_file"}


def test_an_outcome_outranks_its_type(tmp_path):
    """Intention: `artifact` is the bulk — 38,460 of them — but an artifact that
    records having been BUILT is a fact about what happened, and belongs with
    the designs rather than behind thirty thousand backlog items."""
    assert rank_of({"type": "artifact", "status": "BUILT"}) == FIRST
    assert rank_of({"type": "artifact", "status": "NEEDS_BUILD"}) == REST
    assert rank_of({"type": "incident", "status": "LOGGED"}) == FIRST
    assert rank_of({"type": "user_question", "status": "answered"}) == REST


def test_a_models_intention_is_never_stated_as_the_users(tmp_path):
    """THE MEASUREMENT THAT DECIDED THE SHAPE OF THIS FILE.

    Intention: 30.6% of the old graph is signed Local-Qwen14B and 67.8% is
    signed by nobody; of its 3,737 `intention` nodes, 3,711 are the model's.
    Carrying those as `user_intention` would put a model's wishes in Andrew's
    voice — which is the one thing this carry must not do, and the reason the
    2026-08-27 carry read his words out of the source headers instead.
    """
    store, carry = _machine(tmp_path)
    node = {"id": "qwen_wish", "type": "intention", "status": "NEEDS_BUILD",
            "label": "the model would like a dashboard widget",
            "intention": "Build a new dashboard widget for CPU utilization",
            "change_signature": {"source_agent": "Local-Qwen14B"}}
    carry.prepare(_graph(tmp_path, [node]))
    while not carry.take_one()["done"]:
        pass
    assert store.current(subject="qwen_wish", attr="intention")
    assert not store.current(subject="qwen_wish", attr="user_intention")
    # And its signature travels with it, so who wanted it stays answerable.
    signature = store.current(subject="qwen_wish", attr="change_signature")
    assert signature and "Local-Qwen14B" in str(store.payload(signature[0])
                                                or signature[0]["value"])


def test_an_interrupted_read_resumes_where_it_stopped(tmp_path):
    """Intention: 650 MB cannot be read inside one bounded action, and a carry
    that restarts from the beginning after every interruption is a carry that
    never finishes. Where it got to is a fact, so resuming needs no side file."""
    store, carry = _machine(tmp_path)
    # Big enough that it cannot arrive in the single 4 KB read that opens the
    # document — a file smaller than that finishes in one call, correctly, and
    # would prove nothing about resuming.
    many = [dict(node, id=f"{node['id']}_{n}") for n in range(60) for node in NODES]
    path = _graph(tmp_path, many, EDGE_ROWS)
    first = carry.prepare(path, seconds=0.0, chunk_bytes=64)
    assert not first["done"]
    assert first["offset"] > 0
    total = first["read"]
    while True:
        more = carry.prepare(path, seconds=0.0, chunk_bytes=64)
        total += more["read"]
        if more["done"]:
            break
    assert total == len(many) + len(EDGE_ROWS)
    assert carry.prepare(path)["done"]


def test_a_batch_that_has_been_taken_is_not_taken_again(tmp_path):
    """Intention: this runs one batch per action and there are seventy-nine of
    them. A batch that came back round would restate everything it holds, which
    is the write-in-a-loop failure at seventy-nine times the size."""
    store, carry = _machine(tmp_path)
    carry.prepare(_graph(tmp_path, NODES, EDGE_ROWS))
    while not carry.take_one()["done"]:
        pass
    assert carry.pending() == []
    assert carry.take_one() == {"batch": "", "stated": 0, "remaining": 0, "done": True}
    standing = carry.standing()
    assert standing["waiting"] == 0
    assert standing["merged"] == standing["batches"] > 0


def test_a_bite_that_was_killed_before_it_said_where_it_got_to_does_not_duplicate(tmp_path):
    """FOUND ON THE FIRST REAL RUN AGAINST THE 650 MB GRAPH.

    Intention: the batches are written and THEN the offset is stated, so a bite
    killed in between had done real work the store had no record of — the next
    call re-read the same region and 24,128 items arrived a second time. The
    names are derived from where the read began, so running the same bite twice
    rewrites the same files instead of adding another copy of them.
    """
    store, carry = _machine(tmp_path)
    many = [dict(node, id=f"{node['id']}_{n}") for n in range(60) for node in NODES]
    path = _graph(tmp_path, many, EDGE_ROWS)

    first = carry.prepare(path, seconds=0.0, chunk_bytes=2048)
    assert not first["done"]
    names = sorted(carry.pending())
    assert names

    # The store never heard where it got to — exactly the killed case.
    for fact in store.current(attr="offset"):
        store.invalidate(fact["key"], reason="pretending the bite was killed")

    again = carry.prepare(path, seconds=0.0, chunk_bytes=2048)
    assert again["read"] == first["read"]
    assert sorted(carry.pending()) == names


def test_the_edges_survive_wherever_the_chunk_boundary_falls(tmp_path):
    """DEFECT 27, AND IT LOST EVERY EDGE WITHOUT SAYING SO.

    Intention: the first version decided at the nodes array's `]` whether edges
    followed, by looking for a `[` in whatever happened to be in the buffer.
    Whether it was there depended on where the chunk boundary fell — 4 MB chunks
    on the real 650 MB graph carried all 55,294 edges and reported success;
    8-byte chunks on a 12 KB file carried NONE and also reported success. A
    reader whose correctness is a coincidence is a reader that will be wrong on
    a file nobody tested it against.
    """
    store, carry = _machine(tmp_path)
    nodes = [dict(NODES[0], id=f"n{i}", label="x" * 60) for i in range(80)]
    edges = [{"from": f"n{i}", "to": f"n{i + 1}", "type": "contains"} for i in range(40)]
    path = _graph(tmp_path, nodes, edges)
    for chunk in (1, 4, 8, 37, 512, 1 << 20):
        one = Inheritance(Store(tmp_path / f"s{chunk}" / "store", run="i",
                                view_path=tmp_path / f"v{chunk}.sqlite3"),
                          tmp_path / f"s{chunk}")
        report = one.prepare(path, seconds=60.0, chunk_bytes=chunk)
        assert report["done"], chunk
        assert report["read"] == len(nodes) + len(edges), chunk


def test_a_graph_with_no_edges_at_all_still_finishes(tmp_path):
    """Intention: the join is no longer decided at the `]`, so a file that never
    says "edges" must end by running out of file rather than by waiting for an
    array that is not coming."""
    store, carry = _machine(tmp_path)
    path = tmp_path / "graph.json"
    nodes = [dict(NODES[0], id=f"n{i}", label="x" * 60) for i in range(80)]
    path.write_text(json.dumps({"nodes": nodes}), encoding="utf-8")
    report = carry.prepare(path, seconds=60.0, chunk_bytes=8)
    assert report["done"]
    assert report["read"] == len(nodes)


def test_two_graphs_prepared_in_one_tree_keep_their_own_batches(tmp_path):
    """Intention: one home holds every graph's batches. Without the graph in the
    name, a second graph writes `1-...-0001.json` over the first one's and the
    merge takes whichever was written last — one carry silently eating another."""
    store, carry = _machine(tmp_path)
    first = _graph(tmp_path, [dict(NODES[1], id="from_first")])
    second_dir = tmp_path / "other"
    second_dir.mkdir()
    second = _graph(second_dir, [dict(NODES[1], id="from_second")])
    carry.prepare(first)
    carry.prepare(second)
    names = carry.pending()
    assert len(names) == 2
    carried = set()
    for name in names:
        carried |= {node["id"] for node in
                    json.loads((carry.home / name).read_text(encoding="utf-8"))["nodes"]}
    assert carried == {"from_first", "from_second"}


def test_a_refused_batch_does_not_come_round_again(tmp_path):
    """DEFECT 30, AND IT WOULD HAVE STOPPED THE CARRY DEAD.

    Intention: the first version listed anything not `merged`, so a batch the
    validator refused stayed at the head of the queue — `take --yes` offered it,
    was refused, offered it again, and never reached the hundred and forty-two
    behind it. A refusal is an outcome, counted and named, not retried by a loop
    that cannot fix it.
    """
    store, carry = _machine(tmp_path)
    carry.prepare(_graph(tmp_path, NODES, EDGE_ROWS))
    waiting = carry.pending()
    # A contribution with no signature is exactly what the validator refuses.
    broken = carry.home / waiting[0]
    broken.write_text(json.dumps({"metadata": {}, "nodes": []}), encoding="utf-8")
    outcome = carry.take_one()
    assert outcome["batch"] == waiting[0]
    assert outcome.get("error")
    assert waiting[0] not in carry.pending()
    assert carry.standing()["refused"] == [waiting[0]]
    # and the rest still come
    while not carry.take_one()["done"]:
        pass
    assert carry.pending() == []


def test_a_graph_that_changed_under_the_carry_is_read_again(tmp_path):
    """DEFECT 36 — AN OFFSET MEANS NOTHING INTO A DIFFERENT FILE.

    Intention: a carry runs over several bites and the graph is a live file in
    another tree. If it is rewritten in between, resuming at byte four hundred
    million lands in the middle of something else and the decoder reads whatever
    it finds. Judged by size and not by modification time, because this file
    lives on OneDrive and sync touches mtimes without changing content.
    """
    store, carry = _machine(tmp_path)
    nodes = [dict(NODES[0], id=f"n{i}", label="x" * 60) for i in range(80)]
    path = _graph(tmp_path, nodes, EDGE_ROWS)
    first = carry.prepare(path, seconds=0.0, chunk_bytes=512)
    assert not first["done"] and first["offset"] > 0

    # the graph is rewritten under us, to a different size
    path.write_text(json.dumps({"nodes": nodes[:5], "edges": list(EDGE_ROWS)}),
                    encoding="utf-8")
    again = carry.prepare(path, seconds=60.0, chunk_bytes=512)
    assert again["done"]
    assert again["read"] == 5 + len(EDGE_ROWS)
    assert store.current(attr="restarted_because")


def test_a_finished_carry_is_not_repeated_when_nothing_changed(tmp_path):
    """Intention: the size check must not turn a completed carry into one that
    reads the whole file again every time somebody asks."""
    store, carry = _machine(tmp_path)
    path = _graph(tmp_path, NODES, EDGE_ROWS)
    assert carry.prepare(path)["done"]
    again = carry.prepare(path)
    assert again["done"] and again["read"] == 0
