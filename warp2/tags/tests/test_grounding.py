# WARP3/warp2/tags/tests/test_grounding.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/tests/test_grounding.py
#  Used by   : pytest (run_tests.py, RUN_TESTS.bat).
#  Uses      : warp2/tags/grounding.py, warp2/store/store.py, warp2/store/context.py.
#  Description:
#    Ground truth proven: every fact is graded as it is written and keeps its
#    grade through the tags and a rebuild; the writer's word decides who is
#    speaking; a weaker word never replaces a stronger one but is kept as a
#    claim; a model is handed ground truth before anything less sure, told
#    how each fact is known; the grade never lifts a loose neighbour above
#    the thing itself; a mined pattern is not proof.
#  User intention (Andrew, 2026-09-25): "ground things in logic and previous
#    known results to where the kg has a ground truth".
# ============================================================================
from __future__ import annotations


def _store(tmp_path):
    """Intention: a real store in a scratch state folder."""
    from warp2.store.store import Store, store_home
    return Store(store_home(tmp_path / "state"), run="ground", view_path=tmp_path / "view.sqlite3")


def test_every_fact_is_graded_and_keeps_its_grade(tmp_path):
    """Intention: by shape, by who is speaking, and the same after the view is built again from the tags."""
    from warp2.tags import grounding as g
    store = _store(tmp_path)
    store.assert_fact("a.py", "has", attr="verified_bytes", value="abc")
    store.assert_fact("a.py", "has", attr="note", value="hello")
    with store.as_source(g.STATED):
        store.assert_fact("a.py", "has", attr="user_said", value="make it fast")
    graded = {f["attr"]: f["proof"] for f in store.current(subject="a.py")}
    assert graded == {"verified_bytes": g.PROVEN, "note": g.NOT_KNOWN, "user_said": g.STATED}
    store.rebuild()
    assert {f["attr"]: f["proof"] for f in store.current(subject="a.py")} == graded
    assert g.of_thing(store, "a.py") == g.STATED
    store.close()


def test_a_weaker_word_never_replaces_a_stronger_one(tmp_path):
    """Intention: a proven value stands; the weaker one is kept beside it as a claim; an equal one replaces it."""
    from warp2.tags import grounding as g
    store = _store(tmp_path)
    with store.as_source(g.PROVEN):
        store.assert_fact("a.py", "has", attr="outcome", value="passed")
    with store.as_source(g.ONE_MODEL):
        store.assert_fact("a.py", "has", attr="outcome", value="failed")
    assert store.current(subject="a.py", attr="outcome")[0]["value"] == "passed"
    assert store.current(subject="a.py", attr="claimed:outcome")[0]["value"] == "failed"
    with store.as_source(g.PROVEN):
        store.assert_fact("a.py", "has", attr="outcome", value="failed")
    assert store.current(subject="a.py", attr="outcome")[0]["value"] == "failed"
    store.close()


def test_ground_truth_is_handed_first_and_said(tmp_path):
    """Intention: of two facts reached the same way, the proven one ranks first, and the render names each grade."""
    from warp2.store.context import Context
    from warp2.tags import grounding as g
    store = _store(tmp_path)
    store.assert_fact("a.py", "has", attr="note", value="maybe slow")
    with store.as_source(g.PROVEN):
        store.assert_fact("a.py", "has", attr="measured", value="slow")
    context = Context(store)
    sliced = context.slice("a.py")
    assert [i["attr"] for i in sliced["items"]][:2] == ["measured", "note"]
    text = context.render(sliced)
    assert "proven)" in text and "not known)" in text
    store.close()


class _OneMate:
    """Intention: a stand-in for the webs — one web-mate, at full weight, whatever is asked."""

    def __init__(self, mate: str) -> None:
        self.mate = mate

    def offer(self, focus, kind, most=0):
        return [(self.mate, 1.0, "old:action")]


def test_the_thing_itself_comes_before_its_web_mates(tmp_path):
    """Intention: a proven web-mate with many facts never pushes the thing's own facts out (the 2026-09-25 skill:syntax slice)."""
    from warp2.store.context import Context
    from warp2.tags import grounding as g
    store = _store(tmp_path)
    for n in range(3):
        store.assert_fact("skill:syntax", "has", attr=f"need_{n}", value="x")
    with store.as_source(g.PROVEN):
        for n in range(40):
            store.assert_fact("motif:big", "defines", f"node:action:step_{n}")
    sliced = Context(store, webs=_OneMate("motif:big")).slice("skill:syntax", budget=10)
    whys = [i["why"] for i in sliced["items"]]
    assert whys[:3] == ["the thing itself"] * 3
    assert sum(1 for w in whys if w == "the thing itself") == 3
    store.close()


def test_a_mined_pattern_is_not_proven_but_code_read_is():
    """Intention: "defines" / "contains" count as proof only on a path in the tree, never on a mined motif."""
    from warp2.tags import grounding as g
    assert g.rule({"subject": "motif:01b3", "relation": "defines", "object": "node:action:x"}) == g.NOT_KNOWN
    assert g.rule({"subject": "action:practice", "relation": "contains", "object": "motif:01b3"}) == g.NOT_KNOWN
    assert g.rule({"subject": "warp2/run.py", "relation": "defines", "object": "warp2/run.py::main"}) == g.PROVEN
    assert g.rule({"subject": "warp2", "relation": "contains", "object": "warp2/run.py"}) == g.PROVEN
    assert g.is_tree_path("warp2/run.py::main") and g.is_tree_path("run_tests.py")
    assert not g.is_tree_path("motif:01b3") and not g.is_tree_path("")


def test_a_part_of_a_file_brings_its_file(tmp_path):
    """Intention: a function's context holds its file's facts, below its own (the 2026-09-25 connect unit had 1 fact)."""
    from warp2.store.context import Context
    store = _store(tmp_path)
    store.assert_fact("a.py", "defines", "a.py::render")
    store.assert_fact("a.py", "has", attr="note", value="draws the page")
    sliced = Context(store).slice("a.py::render")
    whys = {i["attr"] or i["relation"]: i["why"] for i in sliced["items"]}
    assert whys.get("note") == "its file"
    store.close()
