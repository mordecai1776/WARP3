# WARP2/warp2/work/tests/test_sources.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/tests/test_sources.py
#  Used by   : pytest.
#  Uses      : warp2/work/sources.py, warp2/work/queue.py, warp2/store/*.
#  Description:
#    Holds sourcing to two things: every gap it raises says how it will be
#    checked, and it stops when the queue refuses it rather than piling up.
#  User intention (Andrew):
#    "The loop must never sit idle" produced 30,446 raised items and 185
#    finished ones. Never idle and never bounded are different rules. These
#    tests are the second one.
# ============================================================================
from __future__ import annotations


def test_stale_intentions_yield_to_current_area_artifact(tmp_path):
    """Intention: preserve old facts while sourcing tests for the real replacement."""
    from warp2.store.projects import artifact_for
    store, _, _ = _world(tmp_path, parts=0)
    root = tmp_path / "tree"
    current = root / "projects/demo/spot/device.py"
    current.parent.mkdir(parents=True)
    current.write_text("def choose(): return 'cpu'\n")
    store.assert_fact("warp2:root", "has", attr="path", value=str(root))
    old = "projects/demo/device.py"
    new = "projects/demo/spot/device.py"
    area = "area:demo/device"
    for subject in (old, area):
        store.assert_fact(subject, "has", attr="user_intention", value="select a device")
    store.assert_fact(area, "has", attr="artifact", value=new)
    store.assert_fact(area, "has", attr="verified_artifact", value=old)
    store.assert_fact(area, "has", attr="verified_by", value="old_test.py")
    store.assert_fact(old, "has", attr="verified_by", value="old_test.py")
    store.assert_fact("project:demo", "has", attr="home", value="projects/demo")
    store.assert_fact(old, "defines", old + "::choose")
    store.assert_fact(new, "defines", new + "::choose")
    assert [item["target"] for item in sources.untested_intentions(store)] == [area]
    assert artifact_for(store, "project:demo") == new
    assert store.current(subject=old, attr="user_intention")

from warp2.store.index import Indexer
from warp2.store.overgraph import Overgraph, is_term
from warp2.store.store import Store
from warp2.work import queue as queue_mod
from warp2.work import sources
from warp2.work.queue import WorkQueue


def _world(tmp_path, parts: int = 4, describe: bool = False):
    store = Store(tmp_path / "state", run="src", view_path=tmp_path / "view.sqlite3")
    layer = Overgraph(store)
    store.distiller = layer
    for i in range(parts):
        store.assert_fact(f"part{i}.py", "has", attr="user_intention",
                          value=f"hold the shrink guard number {i}")
        store.assert_fact(f"part{i}.py", "defines", f"part{i}.py::run_{i}")
    return store, layer, WorkQueue(store)


def test_something_with_an_intention_and_no_check_becomes_work(tmp_path):
    # Intention: WARP held 20,474 `part` tags against 84 `part_test` tags. This
    # is the most valuable gap the store can answer.
    store, layer, q = _world(tmp_path)
    items = sources.untested_intentions(store)
    assert items and items[0]["kind"] == "test"
    assert items[0]["target"].endswith(".py")
    assert "passes" in items[0]["verification"]


def test_something_defined_that_nothing_calls_becomes_work(tmp_path):
    """Intention: 164 of these in WARP, and every structural check of the day
    passed over them. Each answer is either a caller to write or a part to
    delete — and the verification says exactly that."""
    store, layer, q = _world(tmp_path)
    items = sources.unreachable_symbols(store)
    assert items and items[0]["kind"] == "connect"
    assert "or it is removed" in items[0]["verification"]


def test_connection_work_is_only_for_public_top_level_production_symbols(tmp_path):
    """Intention: the stdlib call index cannot resolve method receivers, and
    private/test helpers are not public surface. Raising work for them sent the
    live model after every `__init__`, `_tree`, and ambiguous `.health()` call."""
    store, layer, q = _world(tmp_path, parts=0)
    for symbol in ("pkg/live.py::Public", "pkg/live.py::_private",
                   "pkg/live.py::Thing.health", "pkg/tests/test_live.py::helper",
                   "conftest.py::_cleanup"):
        store.assert_fact(symbol.split("::", 1)[0], "defines", symbol)

    assert [item["target"] for item in sources.unreachable_symbols(store)] == [
        "pkg/live.py::Public"
    ]


def test_a_step_left_unconfirmed_becomes_work(tmp_path):
    # Intention: the checkpoint illusion, turned into a thing to go and find
    # out rather than a thing to file away.
    from warp2.record.evidence import Evidence
    from warp2.record.receipts import Receipts, key_for
    receipts = Receipts(tmp_path / "r.jsonl", Evidence(tmp_path / "evidence"))
    receipts.intent(key_for("write", "state/graph.json"), "write", "state/graph.json", {})
    items = sources.unconfirmed_steps(receipts)
    assert items and items[0]["kind"] == "confirm"
    assert "state/graph.json" in items[0]["target"]


def test_an_interrupted_loop_attempt_is_retryable_not_an_unknown_effect(tmp_path):
    """Intention: asking a model and losing its returned value costs the call,
    but it cannot leave a half-written file. It must not keep the doctor red or
    manufacture confirm work forever; an interrupted write still must."""
    from warp2.record.evidence import Evidence
    from warp2.record.receipts import Receipts, key_for
    receipts = Receipts(tmp_path / "r.jsonl", Evidence(tmp_path / "evidence"))
    receipts.intent(key_for("do_work", "work:test:x"),
                    "do_work", "work:test:x", {})
    receipts.intent(key_for("write_file", "projects/x.py"),
                    "write_file", "projects/x.py", {})

    pending = sources.unconfirmed_effects(receipts)
    assert [entry["verb"] for entry in pending] == ["write_file"]
    assert [item["target"] for item in sources.unconfirmed_steps(receipts)] == ["projects/x.py"]


def test_something_the_tag_network_cannot_find_becomes_work(tmp_path):
    store = Store(tmp_path / "state", run="src", view_path=tmp_path / "view.sqlite3")
    layer = Overgraph(store)
    store.assert_fact("hidden.py", "has", attr="status", value="BUILT")   # no distiller
    items = sources.undescribed_things(store, layer)
    assert [i["target"] for i in items] == ["hidden.py"]
    assert items[0]["kind"] == "describe"


def test_every_raised_item_says_how_it_will_be_checked(tmp_path):
    # Intention: the queue refuses work that cannot say this, so a detector
    # that forgets it produces nothing but refusals. Better to hold the
    # detectors to it here.
    store, layer, q = _world(tmp_path)
    report = sources.derive(store, q, overgraph=layer)
    assert report["offered"] > 0
    for item in q.open_items():
        assert item["verification"].strip()


def test_sourcing_stops_when_the_queue_says_no(tmp_path, monkeypatch):
    """DEFECT 1, CLOSED END TO END.

    Intention: sourcing does not ask how much room there is and does not decide
    when to stop. It offers, and the refusal stops it — and the refusal is
    RETURNED, so a loop that keeps finding work it cannot take can say so
    instead of quietly growing a backlog of 20,172.
    """
    monkeypatch.setattr(queue_mod, "UNMEASURED_CAPACITY", 3)
    store, layer, q = _world(tmp_path, parts=20)
    report = sources.derive(store, q, overgraph=layer)
    assert report["found"] > 3
    # THE BOUND IS PER KIND. Two kinds are findable here, each on a ration of
    # three, and a refusal for one of them stops THAT kind rather than the
    # pass — stopping everything on the first refusal would starve every kind
    # behind the first one to fill up.
    kinds = {item["kind"] for item in q.open_items()}
    assert len(kinds) >= 2
    assert report["offered"] == 3 * len(kinds)
    assert report["refused"] >= 1
    assert "queue is full for" in report["stopped"]
    for kind in kinds:
        assert len([i for i in q.open_items() if i["kind"] == kind]) == 3


def test_finishing_work_lets_sourcing_continue(tmp_path, monkeypatch):
    # Intention: the loop is never idle WHILE there is room, and never fills
    # room it does not have. Both halves of the rule, in one test.
    monkeypatch.setattr(queue_mod, "UNMEASURED_CAPACITY", 2)
    store, layer, q = _world(tmp_path, parts=10)
    sources.derive(store, q, overgraph=layer)
    kinds = {item["kind"] for item in q.open_items()}
    assert len(q.open_items()) == 2 * len(kinds)
    for item in list(q.open_items()):
        q.finish(item["item"], worked=True)
    again = sources.derive(store, q, overgraph=layer)
    assert again["offered"] > 0


def test_the_same_gap_is_not_raised_twice(tmp_path):
    store, layer, q = _world(tmp_path)
    first = sources.derive(store, q, overgraph=layer)
    open_after_first = len(q.open_items())
    second = sources.derive(store, q, overgraph=layer)
    assert second["offered"] == 0
    assert len(q.open_items()) == open_after_first


def test_a_kind_that_is_moving_ranks_above_one_that_is_not(tmp_path):
    """MAGELLAN'S FINDING, AT THIS SCALE.

    Intention: what deserves attention is where competence is CHANGING — up or
    down — because a kind that always succeeds teaches nothing and a kind that
    always fails is not being learned either. It is the size of the change that
    ranks, so the absolute value is taken.
    """
    store, layer, q = _world(tmp_path, parts=1)
    for i in range(4):
        q.offer(f"a{i}", "test", f"t{i}.py", "checked")
        q.finish(f"a{i}", worked=False)          # a run of failures...
    for i in range(4):
        q.offer(f"b{i}", "test", f"u{i}.py", "checked")
        q.finish(f"b{i}", worked=True)           # ...then a run of successes
    assert sources.progress(q, "test") > 0.0
    assert sources.progress(q, "connect") == 0.0
    moving = sources.rank_of(q, {"kind": "test"})
    still = sources.rank_of(q, {"kind": "connect"})
    assert moving > sources.BASE_RANK["test"]
    assert still == sources.BASE_RANK["connect"]


def test_movement_needs_enough_history_to_mean_anything(tmp_path):
    # Intention: two outcomes are not a trend. Below the floor it reports no
    # movement rather than a number made of noise.
    store, layer, q = _world(tmp_path, parts=1)
    q.offer("a", "test", "t.py", "checked")
    q.finish("a", worked=True)
    assert sources.progress(q, "test") == 0.0


def test_a_write_begun_and_never_confirmed_becomes_work(tmp_path):
    """Intention: the same gap as an unconfirmed step, one layer down. A file
    that may or may not have moved is a thing to go and look at, not a thing to
    file away — so it is raised as `confirm` work, which is what it is."""
    from warp2.record.writes import Writes
    root = tmp_path / "tree"
    (root / "projects").mkdir(parents=True)
    gateway = Writes(root, tmp_path / "writes")
    gateway._record("intend", "abandoned", "write", "projects/half.py",
                    "build", "", "", "deadbeef")
    items = sources.unfinished_writes(gateway)
    assert items and items[0]["kind"] == "confirm"
    assert items[0]["target"] == "projects/half.py"
    assert "present or absent" in items[0]["verification"]


def test_a_project_with_nothing_in_it_does_not_raise_a_test_nobody_can_write(tmp_path):
    """44 OF 60 ATTEMPTS ON ONE EMPTY PROJECT, 2026-08-31.

    Intention: four of six live projects held a stated intention and not one
    module, so this detector raised a test unit for each. The obligations named
    no artifact, the model invented one, the gate refused it, the unit reopened
    — 12.6 hours, nothing closed. A thing that cannot be tested is not untested,
    it is unbuilt. The queue already refuses work that cannot say how it will be
    known to be finished; this is that rule one step earlier, where it costs a
    skipped row instead of a model call.
    """
    from warp2.store.projects import Projects
    from warp2.work.sources import nothing_to_test, untested_intentions
    root = tmp_path / "tree"
    root.mkdir()
    store = Store(tmp_path / "state", run="src", view_path=tmp_path / "view.sqlite3")
    projects = Projects(store, root)
    projects.open("Empty", intention="something I have not built yet")
    projects.open("Real", intention="something that exists")
    (projects.home("Real") / "thing.py").write_text(
        "def hold(number):\n    return max(1, number)\n", encoding="utf-8")
    Indexer(store, root).index()

    raised = {item["target"] for item in untested_intentions(store)}
    assert "project:real" in raised
    assert "project:empty" not in raised
    # AND THE SKIP IS A READING, NOT A SILENCE.
    assert nothing_to_test(store) == ["project:empty"]


def test_the_source_and_the_obligation_read_the_same_rule(tmp_path):
    """Intention: a detector that raises work the gate will refuse is the whole
    of the defect. Both sides ask `artifact_for`, so there is one rule and
    nothing to drift — if the source raises it, the obligation can name it."""
    from warp2.store.projects import Projects, artifact_for
    from warp2.work.sources import untested_intentions
    root = tmp_path / "tree"
    root.mkdir()
    store = Store(tmp_path / "state", run="src", view_path=tmp_path / "view.sqlite3")
    projects = Projects(store, root)
    projects.open("Real", intention="something that exists")
    (projects.home("Real") / "thing.py").write_text(
        "def hold(number):\n    return max(1, number)\n", encoding="utf-8")
    Indexer(store, root).index()
    for item in untested_intentions(store):
        if str(item["target"]).startswith("project:"):
            assert artifact_for(store, item["target"]), item["target"]


def test_a_gap_that_was_set_down_is_not_raised_again_for_nothing(tmp_path):
    """THE MEASURED WASTE THIS CLOSES.

    Intention: sourcing skipped what was OPEN and had nothing to say about what
    it had SUNK, so an item that was set down came straight back on the next
    pass. On the 2026-08-29..09-04 run that cycle ran twenty times for one item
    — 45 model calls, about 7.5 of the run's 17.5 hours — and every settlement
    of it said the same sentence. The skip is reported, not silent: a detector
    that drops a row in silence leaves a person with no way to find out why.
    """
    store, layer, q = _world(tmp_path, parts=1)
    sources.derive(store, q, overgraph=layer)
    sunk = [item["item"] for item in q.open_items() if item["kind"] == "test"]
    assert sunk
    for item in sunk:
        q.finish(item, worked=False, note="nothing verifies it yet")

    again = sources.derive(store, q, overgraph=layer)
    assert again["held_down"] >= len(sunk)
    assert any("set down" in why for why in again["held_down_why"])
    assert not [item for item in q.open_items() if item["item"] in sunk]


def test_the_hold_lifts_when_the_target_changes(tmp_path):
    """Intention: the hold is a comparison against evidence, never a timer, so
    the work comes back the moment there is a reason for it to."""
    store, layer, q = _world(tmp_path, parts=1)
    sources.derive(store, q, overgraph=layer)
    sunk = [item["item"] for item in q.open_items() if item["kind"] == "test"]
    for item in sunk:
        q.finish(item, worked=False, note="nothing verifies it yet")
    store.assert_fact("part0.py", "has", attr="user_intention",
                      value="hold the shrink guard, and say so")
    again = sources.derive(store, q, overgraph=layer)
    assert again["held_down"] == 0
    assert [item for item in q.open_items() if item["item"] in sunk]


def test_the_tag_network_is_not_raised_as_work_about_itself(tmp_path):
    """Intention: FOUND 2026-09-11. The prefix list here named `point:` and
    `phrase:` but not `tag:`, so the third kind of address —
    `tag:work_kind=connect`, `tag:state=open` — was a subject like any other
    and the loop raised `describe` work to make the tag network findable BY the
    tag network. It stayed hidden only because a term happens to reach a tag,
    so the old coverage question answered "already described" by accident.

    `is_term` is the boundary the overgraph states for itself, and it covers
    all three kinds — which is the point of having one test rather than a
    list."""
    store, layer, q = _world(tmp_path)
    store.assert_fact("pkg/a.py", "has", attr="note", value="the shrink guard holds bytes")
    sources.derive(store, q, overgraph=layer)

    raised = {row["target"] for row in q.open_items()}
    assert raised, "nothing was raised at all, so this proves nothing"
    assert not [t for t in raised if is_term(t)], \
        f"work was raised about the tag network itself: {sorted(t for t in raised if is_term(t))}"

    for found in sources.undescribed_things(store, layer):
        assert not is_term(found["target"]), found["target"]


def test_an_area_whose_artifact_is_only_a_stub_is_still_unbuilt(tmp_path):
    """THE OTHER HALF OF THE SAME DEFECT.

    Intention: fixing the checker alone would have changed nothing Andrew could
    see. This detector skipped an area the moment a file existed at its
    artifact's path, so the five missing parts of the eye — closed as built
    because test stubs sat at their paths — would never have been raised again.
    It reads `realised` now, which is the same function the checker closes on,
    so the raising side and the closing side ask one question.
    """
    from warp2.store.projects import Projects
    from warp2.work.sources import unbuilt_areas
    root = tmp_path / "tree"
    root.mkdir()
    store = Store(tmp_path / "state", run="src", view_path=tmp_path / "view.sqlite3")
    store.assert_fact("warp2:root", "has", attr="path", value=str(root))
    projects = Projects(store, root)
    projects.open("Eye", intention="the thing being built")
    made = projects.add_area("Eye", "firing rule", intention="decide when a concept fires")

    # Nothing there at all: raised, as it always was.
    assert made["artifact"] in {item["target"] for item in unbuilt_areas(projects)}

    # A stub appears at the path — which is exactly what happened on the real
    # run — and the area is STILL unbuilt.
    stub = root / made["artifact"]
    stub.parent.mkdir(parents=True, exist_ok=True)
    stub.write_text("def firing_rule():\n    pass\n", encoding="utf-8")
    assert made["artifact"] in {item["target"] for item in unbuilt_areas(projects)}

    # The record says a build unit wrote it — which means the gate judged those
    # bytes against the area's intention on the way in — and only then is the
    # area done with.
    store.assert_fact(made["artifact"], "has", attr="built_by",
                      value=f"work:build:{made['artifact']}")
    assert made["artifact"] in {item["target"] for item in unbuilt_areas(projects)}


def test_a_detector_whose_kinds_are_full_is_not_asked():
    """Intention: measured 2026-09-23 — 150 derivations found 17,235 items and
    offered 102, re-finding open work for full queues. A full kind's detector
    is skipped; the queue would have refused every item it found."""
    from warp2.work.sources import derive

    class Full:
        def open_items(self):
            return [{"kind": kind, "item": f"work:{kind}:x"} for kind in
                    ("build", "test", "connect", "confirm", "research", "describe", "practice",
                     "update", "update_test", "split")]

        def capacity(self, kind=""):
            return {"items": 1}

    class Empty:
        def pairs(self, relation):
            return []

        def current(self, **kwargs):
            return []

    report = derive(Empty(), Full(), receipts=None)
    assert report["found"] == 0 and "unbuilt_areas" in report["skipped"]
    assert "parts_to_split" in report["skipped"] and "unbuilt_areas" not in report["seconds"]


def test_research_rises_with_its_backlog():
    """Intention: Andrew, 2026-09-24 — 108 questions asked, 6 answered. The open
    research items are lifted by 1 + open ÷ asked, and ease back as it clears."""
    from warp2.work.research_lift import lift, rerank
    from warp2.work.sources import BASE_RANK

    class _Needs:
        def __init__(self, open_, asked):
            self.said = {"open": open_, "asked": asked}

        def standing(self):
            return self.said

    class _Queue:
        def open_items(self):
            return [{"kind": "research", "item": "work:research:a", "rank": 0.45},
                    {"kind": "build", "item": "work:build:b", "rank": 0.8}]

    class _Store:
        wrote = []

        def assert_fact(self, subject, relation, attr="", value=""):
            _Store.wrote.append((subject, attr, value))

    assert lift(_Needs(102, 108)) > 1.9 and lift(_Needs(0, 108)) == 1.0 and lift(None) == 1.0
    assert rerank(_Store(), _Queue(), lift(_Needs(102, 108))) == 1
    subject, attr, value = _Store.wrote[0]
    assert subject == "work:research:a" and attr == "rank"
    assert float(value) > BASE_RANK["build"]
