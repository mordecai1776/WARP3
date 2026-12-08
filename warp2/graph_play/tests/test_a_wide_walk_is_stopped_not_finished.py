# WARP3/warp2/graph_play/tests/test_a_wide_walk_is_stopped_not_finished.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/graph_play/tests/test_a_wide_walk_is_stopped_not_finished.py
#  Used by   : CHECK_FIXES.bat, pytest.
#  Uses      : warp2/graph_play/shapes.py (Shapes, Shape, LOOK_OVER),
#              warp2/store/store.py (a store in a test folder).
#  Description:
#    BUILD_LOG 2804: evolve_on_graph ran 6,000+ s (3.5x its usual) walking a
#    hub's links, each thing checked on the dehydrated KG. A walk that reaches
#    more things than LOOK_OVER (or a chain's last step more than MOST_ANSWERS) now stops at once and gives no answers
#    (never a part set); the hub's links past the cap are not looked at. A
#    narrow walk still gives its whole set. Fails on the old code (no
#    bound; the old walk looks at every link and gives the wide set).
#  User intention (Andrew, 2026-10-28): "Evolve on graph ... try to add that
#    in too"; standing grant 2026-10-16: get everything in working order.
# ============================================================================
"""A too-wide graph walk is stopped early and its shape dropped."""
from __future__ import annotations

from warp2.graph_play import Shapes
from warp2.graph_play.shapes import LOOK_OVER, Shape
from warp2.store.store import Store


def test_a_wide_walk_is_stopped_and_gives_no_answers(tmp_path):
    """Intention: a hub with more children than LOOK_OVER gives [] and is not walked to its end."""
    store = Store(tmp_path / "state", run="t", stamp={"code": "t"})
    for i in range(LOOK_OVER + 30):
        store.assert_fact("module:hub", "contains", f"file:f{i}")
        store.assert_fact(f"file:f{i}", "defines", f"thing:t{i}")
    store.assert_fact("module:small", "contains", "file:f0")
    shapes = Shapes(store, seed=0)
    looked = []
    real_out = shapes._out
    shapes._out = lambda thing, relation=None: (looked.append(thing), real_out(thing, relation))[1]
    assert shapes.run(Shape("chain 2", ["module:hub"], [("contains", "out"), ("defines", "out")])) == []
    assert len(looked) <= LOOK_OVER + 2
    # Intention: a chain whose last step is past MOST_ANSWERS is dropped without walking every child.
    looked.clear()
    assert shapes.run(Shape("chain 1", ["module:hub"], [("contains", "out")])) == []
    assert len(looked) == 1
    assert shapes.run(Shape("chain 2", ["module:small"], [("contains", "out"), ("defines", "out")])) == ["thing:t0"]
