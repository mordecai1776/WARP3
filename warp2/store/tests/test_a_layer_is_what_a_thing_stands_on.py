# WARP3/warp2/store/tests/test_a_layer_is_what_a_thing_stands_on.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/tests/test_a_layer_is_what_a_thing_stands_on.py
#  Used by   : CHECK_FIXES.bat; bench/vm_tests.py.
#  Uses      : warp2/store/layers.py.
#  Description:
#    THAT NOBODY HAS TO LABEL A LAYER, AND THAT A RING CANNOT HANG IT. The whole worth of working a layer out
#    instead of declaring it is that it is right the moment a thing is written and there is nothing to keep
#    consistent. These hold that, and they hold the two cases a walk like this dies on: a ring, and a chain
#    longer than Python will call itself.
#  User intention (Andrew, 2026-12-01): sources at the bottom, inference layers above, until nothing more can be
#    inferred. BUILD_LOG 2499.
# ============================================================================
"""That a layer is worked out from what a thing stands on, and that rings and long chains are safe."""
from __future__ import annotations

from warp2.store import layers


def test_a_thing_that_stands_on_nothing_is_the_bottom():
    """Intention: a paper, an intention, a result - they came from outside and rest on nothing here, so they are
    the bottom layer, and that is what is kept compressed."""
    stands = {"note:a": {"paper:1"}}
    held = layers.layers_of(stands)
    assert held["paper:1"] == 0 and held["note:a"] == 1
    assert layers.ground(stands, held) == ["paper:1"]


def test_a_thing_is_one_above_the_deepest_thing_it_stands_on():
    """Intention: a note over two notes is not at the layer of the shallower one. The deepest ground decides,
    or a layer would mean nothing about how far the inference has gone."""
    stands = {"note:a": {"paper:1"}, "note:b": {"note:a"}, "note:c": {"paper:1", "note:b"}}
    held = layers.layers_of(stands)
    assert held["note:a"] == 1 and held["note:b"] == 2 and held["note:c"] == 3


def test_a_thing_nobody_has_built_on_is_read_as_the_bottom():
    """Intention: a paper nothing has been made from never enters the working at all, and must still answer the
    question - it is a source, so it is 0."""
    stands = {"note:a": {"paper:1"}}
    held = layers.layers_of(stands)
    assert layers.layer_of(stands, held, "paper:never-used") == 0
    assert layers.layer_of(stands, held, "note:a") == 1


def test_a_ring_never_hangs_and_never_grows_without_end():
    """Intention: the case a walk like this dies on. Where things stand on each other in a circle the way back
    is stepped over and read as ground, so a ring of three settles at three layers and stops - it costs its own
    length and not one layer more, and it never hangs. A ring is a fault in the graph, not a shape to model: the
    one thing this has to promise is that it finishes and stays finite."""
    stands = {"a": {"b"}, "b": {"c"}, "c": {"a"}}
    held = layers.layers_of(stands)
    assert held == {"c": 1, "b": 2, "a": 3}
    assert max(held.values()) == len(stands)
    # Intention: and a ring hanging off real ground is still above that ground.
    stands = {"x": {"paper:1", "y"}, "y": {"x"}}
    held = layers.layers_of(stands)
    assert held["paper:1"] == 0 and held["x"] == 2 and held["y"] == 1


def test_a_chain_far_longer_than_python_will_call_itself_is_fine():
    """Intention: the inference web is meant to go until nothing more can be inferred, so the depth is not
    something to be bounded by how a walk was written. Five thousand deep, walked with a stack."""
    stands = {f"n{at}": {f"n{at - 1}"} for at in range(1, 5000)}
    stands["n0"] = {"paper:1"}
    held = layers.layers_of(stands)
    # Intention: n0 stands on the paper, so n0 is 1 and n4999 is 5000.
    assert held["n4999"] == 5000 and layers.deepest(held) == 5000 and held["paper:1"] == 0


def test_a_thing_standing_on_itself_says_nothing_about_depth(monkeypatch):
    """Intention: a self-edge is noise in the graph, not a layer. It is dropped where the shape is read."""
    class StandIn:
        """Intention: a store that answers only the one question layers asks of it."""

        def pairs(self, relation):
            """Intention: the edges of this relation, with a self-edge among them."""
            return [("a", "a"), ("a", "paper:1")] if relation == "derives" else []
    stands = layers.stands_on(StandIn())
    assert stands == {"a": {"paper:1"}}
    assert layers.layers_of(stands)["a"] == 1


def test_what_a_turn_can_say_about_the_shape():
    """Intention: "until nothing more can be inferred" has to be a thing a turn can measure, not a thing anyone
    has to judge - so the deepest layer and the count in each are said plainly."""
    stands = {"note:a": {"paper:1"}, "note:b": {"note:a"}, "note:c": {"note:a"}}
    held = layers.layers_of(stands)
    said = layers.says(stands, held)
    assert said["deepest"] == 2 and said["at_the_bottom"] == 1
    assert said["in_each_layer"] == {0: 1, 1: 1, 2: 2}
    assert said["edges"] == 3 and said["things"] == 4
    assert layers.by_layer(held)[2] == ["note:b", "note:c"]
