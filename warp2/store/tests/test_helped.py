# WARP2/warp2/store/tests/test_helped.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/store/tests/test_helped.py
#  Used by   : pytest.
#  Uses      : warp2/store/{helped,store,context,overgraph}.py,
#              warp2/work/loop.py (`_recipe_in`, `tags_helped`).
#  Description:
#    Every tag that brings something into a unit's context is told how the
#    work went, in proportion to how much it brought. How much it helped is
#    how much better work went with it than that kind goes overall, pulled
#    toward nothing while there is little use behind it. The next context
#    gives a helpful tag more room. Recipes are credited from what was written.
#  User intention (Andrew, 2026-09-18):
#    "a thing that tells how much or if something helped if used for
#    something in the kg so we have a record of that in there to do things
#    with."
# ============================================================================
from __future__ import annotations

from warp2.store.context import Context
from warp2.store.helped import ALL, Helped, shares_of
from warp2.store.overgraph import Overgraph
from warp2.store.store import Store
from warp2.work.loop import Loop


def _store(tmp_path):
    return Store(tmp_path / "store", run="helped", view_path=tmp_path / "view.sqlite3")


def test_a_tag_used_on_work_that_goes_well_is_recorded_as_helping(tmp_path):
    """Intention: good with it, worse on the whole -> positive lift; the reverse -> negative."""
    helped = Helped(_store(tmp_path))
    for _ in range(10):
        helped.unit("build", True, {"phrase:good": 1.0})
        helped.unit("build", False, {"phrase:bad": 1.0})
    assert helped.lift("phrase:good", "build") > 300
    assert helped.lift("phrase:bad", "build") < -300
    assert helped.outcome(ALL, "build")[1] == 20
    assert helped.lift("phrase:good", "test") == 0


def test_one_lucky_use_is_believed_only_a_little(tmp_path):
    """Intention: few uses pull the lift toward nothing."""
    helped = Helped(_store(tmp_path))
    helped.unit("build", False, {})
    helped.unit("build", True, {"phrase:once": 1.0})
    one = helped.lift("phrase:once", "build")
    for _ in range(8):
        helped.unit("build", True, {"phrase:often": 1.0})
        helped.unit("build", False, {})
    assert 0 < one < helped.lift("phrase:often", "build")


def test_a_small_share_moves_the_record_less(tmp_path):
    """Intention: credit in proportion to how much of the context a tag brought."""
    helped = Helped(_store(tmp_path))
    helped.unit("build", True, {"phrase:most": 0.9, "phrase:little": 0.1})
    assert helped.outcome("phrase:most", "build")[1] == 1.0
    assert round(helped.outcome("phrase:little", "build")[1], 3) == round(0.1 / 0.9, 3)


def test_the_factor_is_one_when_nothing_is_known_and_grows_with_help(tmp_path):
    """Intention: smooth, 0.5..2, and neutral with no record."""
    helped = Helped(_store(tmp_path))
    assert helped.factor("phrase:new", "build") == 1.0
    for _ in range(10):
        helped.unit("build", True, {"phrase:good": 1.0})
        helped.unit("build", False, {})
    assert 1.0 < helped.factor("phrase:good", "build") <= 2.0


def test_shares_come_from_where_each_item_came_from():
    """Intention: only items a tag brought count, split by their weight."""
    items = [{"via": "phrase:a", "weight": 3.0}, {"via": "phrase:b", "weight": 1.0},
             {"via": "", "weight": 9.0}]
    assert shares_of(items) == {"phrase:a": 0.75, "phrase:b": 0.25}
    assert shares_of([]) == {}


def test_the_record_is_not_indexed_as_words_nor_shown_as_context(tmp_path):
    """Intention: a tag's score is plumbing, never a new tag and never context."""
    store = _store(tmp_path)
    graph = Overgraph(store)
    assert graph.should_cover("helped:build", "612.5") is False
    assert graph.should_cover("helped_uses:build", "3.25") is False


def test_a_slice_says_which_tag_brought_each_item_and_favours_one_that_helped(tmp_path):
    """Intention: `via` is set, and a tag with a good record weighs more than it did."""
    store = _store(tmp_path)
    graph = Overgraph(store)
    for name, text in (("thing:a", "shrink guard holds"), ("thing:b", "shrink guard waits"),
                       ("thing:c", "shrink guard sleeps")):
        store.assert_fact(name, "has", attr="summary", value=text)
        graph.cover(name, text)
    helped = Helped(store)
    before = Context(store, graph, helped=helped).slice("thing:a", action_kind="build")
    shared = [i for i in before["items"] if i["via"]]
    assert shared, before["items"]
    term = shared[0]["via"]
    for _ in range(10):
        helped.unit("build", True, {term: 1.0})
        helped.unit("build", False, {})
    after = Context(store, graph, helped=helped).slice("thing:a", action_kind="build")
    was = {i["key"]: i["weight"] for i in shared}
    now = [i for i in after["items"] if i["key"] in was and i["via"] == term]
    assert now and all(i["weight"] > was[i["key"]] for i in now)


class _Cookbook:
    """Intention: one recipe whose body defines `clamp`."""

    def body(self, recipe):
        return b"def clamp(x, lo, hi):\n    return max(lo, min(hi, x))\n"


def test_a_recipe_counts_as_used_when_its_code_is_in_what_was_written():
    """Intention: models never say which recipe they used, so it is read from the files."""
    loop = Loop.__new__(Loop)
    loop.cookbook = _Cookbook()
    assert loop._recipe_in("recipe:clamp", "y = clamp(v, 0, 1)\n") is True
    assert loop._recipe_in("recipe:clamp", "y = min(v, 1)\n") is False
