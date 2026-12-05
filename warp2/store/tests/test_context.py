# WARP3/warp2/store/tests/test_context.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/tests/test_context.py
#  Used by   : pytest.
#  Uses      : warp2/store/context.py, warp2/store/overgraph.py,
#              warp2/store/store.py.
#  Description:
#    Holds the context slice to being the working set and nothing else: the
#    thing itself, what it is tied to, what it is about — bounded, reasoned,
#    written nowhere.
#  User intention (Andrew):
#    "Models get only the relevant SLICE", and the board "resets per separable
#    task, no working-view bleed". WARP stored its board and it reached 71 MB,
#    went stale, and still had to be recomputed.
# ============================================================================
from __future__ import annotations

from warp2.store.context import Context
from warp2.store.overgraph import Overgraph
from warp2.store.store import Store


def test_research_link_reaches_task_context_without_term_or_web_matching(tmp_path):
    """Intention: research recorded as supporting this task must reach its worker's known view."""
    store = Store(tmp_path / "state", view_path=tmp_path / "research-view.sqlite3")
    store.assert_fact("target.py", "has", attr="intention", value="the task itself")
    store.assert_fact("finding:linked", "has", attr="kind", value="finding")
    store.assert_fact("finding:linked", "has", attr="summary", value="a stored research conclusion")
    store.assert_fact("finding:linked", "supports", "target.py", confidence=700)
    store.assert_fact("finding:elsewhere", "has", attr="summary", value="unrelated conclusion")
    store.assert_fact("finding:elsewhere", "supports", "other.py", confidence=700)
    context = Context(store)
    sliced = context.slice("target.py", budget=20, config={"terms": 0})
    summaries = [i for i in sliced["items"] if i.get("attr") == "summary"]
    assert [i["value"] for i in summaries] == ["a stored research conclusion"]
    assert "research" in summaries[0]["why"]
    assert "a stored research conclusion" in context.render(sliced)
    bounded = context.slice("target.py", budget=1, config={"terms": 0})
    assert bounded["used"] == 1 and bounded["available"] > 1
    assert bounded["items"][0]["subject"] == "target.py"


def _world(tmp_path):
    store = Store(tmp_path / "state", run="ctx", view_path=tmp_path / "view.sqlite3")
    layer = Overgraph(store)
    store.distiller = layer
    store.assert_fact("kg/store.py", "has", attr="intention",
                      value="the single writer with the shrink guard")
    store.assert_fact("kg/store.py", "has", attr="status", value="BUILT")
    store.assert_fact("kg/store.py", "depends_on", "kg/schema.py")
    store.assert_fact("kg/client.py", "depends_on", "kg/store.py")
    store.assert_fact("kg/schema.py", "has", attr="intention",
                      value="the vocabulary and the shrink guard rules")
    store.assert_fact("ui/theme.py", "has", attr="intention",
                      value="colours for the observer window")
    return store, Context(store, layer)


def test_the_thing_itself_outranks_everything(tmp_path):
    store, context = _world(tmp_path)
    items = context.slice("kg/store.py")["items"]
    assert items[0]["why"] == "the thing itself"
    assert all(i["why"] == "the thing itself" for i in items[:3])


def test_the_slice_reaches_both_ways(tmp_path):
    # Intention: a thing's context is what it needs AND what needs it —
    # "what breaks if I change this" is the question a builder asks most.
    store, context = _world(tmp_path)
    reasons = {(i["subject"], i["object"]): i["why"]
               for i in context.slice("kg/store.py")["items"] if i["object"]}
    assert reasons[("kg/store.py", "kg/schema.py")] == "the thing itself"
    assert reasons[("kg/client.py", "kg/store.py")] == "this reaches it"


def test_the_tag_network_brings_in_what_the_thing_is_about(tmp_path):
    store, context = _world(tmp_path)
    items = context.slice("kg/store.py")["items"]
    shared = [i for i in items if i["subject"] == "kg/schema.py" and i["attr"] == "intention"]
    assert shared, "the file sharing 'shrink guard' should be in the slice"
    assert "shares" in shared[0]["why"]


def test_what_has_nothing_to_do_with_it_stays_out(tmp_path):
    store, context = _world(tmp_path)
    subjects = {i["subject"] for i in context.slice("kg/store.py")["items"]}
    assert "ui/theme.py" not in subjects


def test_the_plumbing_is_never_handed_to_a_worker(tmp_path):
    """THE FIRST RUN'S DEFECT, AS A TEST.

    Intention: walking `derives` filled the structural half of the slice with
    `phrase:single-writer derives kg/store.py`, labelled "this depends on it" —
    machinery presented as meaning. A worker asking what it needs to know about
    a file is never handed the address of the phrase that indexes it.
    """
    store, context = _world(tmp_path)
    for item in context.slice("kg/store.py", budget=50)["items"]:
        for end in (item["subject"], item["object"]):
            assert not str(end or "").startswith(("point:", "phrase:", "tag:", "config:"))


def test_the_budget_bounds_it_and_it_says_what_it_left_out(tmp_path):
    # Intention: a slice that quietly drops half the context is worse than one
    # that says it did.
    store, context = _world(tmp_path)
    sliced = context.slice("kg/store.py", budget=2)
    assert len(sliced["items"]) == 2
    assert sliced["available"] > sliced["used"]


def test_a_fact_reached_twice_keeps_its_best_reason(tmp_path):
    # Intention: without this the same fact arrives once per path and the slice
    # fills with duplicates of the thing it is most sure about.
    store, context = _world(tmp_path)
    items = context.slice("kg/store.py", budget=50)["items"]
    keys = [i["key"] for i in items]
    assert len(keys) == len(set(keys))


def test_history_is_off_unless_it_is_asked_for(tmp_path):
    # Intention: what used to be true explains a decision; it does not make one.
    store, context = _world(tmp_path)
    store.assert_fact("kg/store.py", "has", attr="status", value="PROVEN_WORKED")
    plain = context.slice("kg/store.py", budget=50)["items"]
    assert not any(i["why"] == "no longer true" for i in plain)
    with_history = context.slice("kg/store.py", budget=50, config={"history": 1})["items"]
    assert any(i["why"] == "no longer true" and i["value"] == "BUILT" for i in with_history)


def test_a_slice_writes_nothing(tmp_path):
    """Intention: a slice is a question, not an asset. WARP kept its board on
    disk; it reached 71 MB, went stale, and still had to be recomputed."""
    store, context = _world(tmp_path)
    before = store.lane.weight()["next_seq"]
    context.slice("kg/store.py", budget=50)
    context.slice("kg/schema.py", budget=50)
    assert store.lane.weight()["next_seq"] == before


def test_a_term_that_covers_everything_does_not_flood_the_slice(tmp_path):
    # Intention: the tag network is the one source that can run away — a common
    # word reaches half the store, and a slice made of it says nothing.
    store = Store(tmp_path / "state", run="ctx", view_path=tmp_path / "view.sqlite3")
    layer = Overgraph(store)
    store.distiller = layer
    for i in range(40):
        store.assert_fact(f"f{i}.py", "has", attr="intention", value="the model runs the work")
    store.assert_fact("focus.py", "has", attr="intention", value="the model runs the work")
    sliced = Context(store, layer).slice("focus.py", budget=20)
    assert sliced["used"] <= 20
    assert sum(1 for i in sliced["items"] if i["why"].startswith("shares")) < 20


def test_the_knobs_change_the_slice(tmp_path):
    # Intention: the slice is a reading like a search is, so it has knobs, and
    # which values are right is a question for use — same weights, same rule.
    store, context = _world(tmp_path)
    without_terms = context.slice("kg/store.py", budget=50, config={"terms": 0.0})["items"]
    with_terms = context.slice("kg/store.py", budget=50)["items"]
    assert len(with_terms) > len(without_terms)


def test_it_renders_as_lines_a_model_can_read(tmp_path):
    store, context = _world(tmp_path)
    from warp2.tags.dehydrate import IN_WORDS, trees
    text = context.render(context.slice("kg/store.py", budget=4))
    assert text.startswith("# context for kg/store.py")
    # Intention (BUILD_LOG 2648): hydrated for the model - one line saying how to read it, then one fact a line in
    # plain words; no tag is in what a model reads.
    assert IN_WORDS in text and "(the thing itself; " in text
    assert text.count("\n") == 5
    facts = [line for line in text.split(IN_WORDS, 1)[1].splitlines() if line.startswith("- ")]
    assert len(facts) == 4 and all("kg/store.py" in line for line in facts[:1]) and not trees(text)
