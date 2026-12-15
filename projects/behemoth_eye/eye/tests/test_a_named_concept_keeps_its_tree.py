# WARP3/projects/behemoth_eye/eye/tests/test_a_named_concept_keeps_its_tree.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_named_concept_keeps_its_tree.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/eye/dependencies.py (Dependencies.rename),
#              projects/behemoth_eye/eye/loops.py (OrderBook.rename),
#              projects/behemoth_eye/eye/tree_wake.py (TreeWake.renamed),
#              projects/behemoth_eye/eye/eye.py (Eye._renamed, Eye.name_hidden).
#  Description:
#    BUILD_LOG 2952: a concept the Eye found, once a person named it, kept its relations and its place in the
#    hierarchy but lost every link of its tree (what feeds it, what it feeds), the least of its tree it had fired
#    with, and its place in the learned order - all still under the old name, which no pair has. With the trees
#    waking the concepts (2950) that left it a concept nothing fed. Fails on the old code: Dependencies and
#    OrderBook have no rename, and Eye._renamed touches none of the three.
#  User intention (Andrew, 2026-12-13): "The concepts should fire in layers and they should feed into each
#    other. That should narrow them down because they should form trees that funnel into bigger concepts."
# ============================================================================
from __future__ import annotations

from behemoth_eye.eye import Eye
from behemoth_eye.eye.dependencies import Dependencies
from behemoth_eye.eye.loops import OrderBook


def test_a_pairs_dependencies_follow_its_name() -> None:
    """Intention: what fed the old name feeds the new one and what it fed is fed by the new one; the old name is
    in nothing; a dependency the new name already had is added to."""
    book = Dependencies()
    book.saw("hidden 3", {"paw": 2.0, "ear": 1.0})
    book.saw("animal", {"hidden 3": 4.0})
    book.saw("cat", {"paw": 1.0})
    book.rename("hidden 3", "cat")
    assert book.weights == {("paw", "cat"): 3.0, ("ear", "cat"): 1.0, ("cat", "animal"): 4.0}
    assert sorted(book.under("cat")) == ["paw"] and book.feeds("cat") == ["animal"]
    assert not book.fed("hidden 3") and book.feeds("hidden 3") == [] and book.share("hidden 3", {"paw"}) is None
    assert book.share("cat", {"paw"}) == 1.0


def test_a_pair_is_never_made_to_rest_on_itself_by_a_naming() -> None:
    """Intention: where the old name and the new one rested on each other, that link is let go - a pair is not
    its own feeder."""
    book = Dependencies()
    book.saw("cat", {"hidden 3": 1.0, "paw": 1.0})
    book.rename("hidden 3", "cat")
    assert book.weights == {("paw", "cat"): 1.0}


def test_a_pairs_place_in_the_learned_order_follows_its_name() -> None:
    """Intention: the tally moves to the new name and adds to one already there; a name with no tally leaves no mark."""
    order = OrderBook()
    order.record("hidden 3", 4)
    order.record("cat", 2)
    order.rename("hidden 3", "cat")
    order.rename("nothing", "dog")
    assert order.kept() == {"tally": {"cat": [2, 6.0]}}


def test_the_eye_carries_the_tree_when_a_person_names_a_concept_it_found() -> None:
    """Intention: on a real Eye, naming a found concept leaves its feeders, what it feeds, its least share and
    its order tally under the new name and nothing under the old."""
    eye = Eye(slots=2, device="cpu")
    found = eye.concepts.add_hidden([]).name
    eye.concept_activation.join(found)
    eye.concept_dependencies.saw(found, {"paw": 2.0})
    eye.concept_dependencies.saw("animal", {found: 1.0})
    eye.concept_cycle.wake.least[found] = 0.5
    eye.concept_cycle.order.record(found, 3)
    named = eye.name_hidden(found, "cat", "a small animal that purrs", "Andrew").name
    assert named == "cat"
    assert eye.concept_dependencies.under("cat") == ["paw"] and eye.concept_dependencies.feeds("cat") == ["animal"]
    assert eye.concept_cycle.wake.least == {"cat": 0.5}
    assert eye.concept_cycle.order.kept() == {"tally": {"cat": [1, 3.0]}}
    assert not eye.concept_dependencies.fed(found)
