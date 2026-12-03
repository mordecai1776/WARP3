# WARP3/warp2/store/tests/test_the_cockpit_learns_per_model_per_tag.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/tests/test_the_cockpit_learns_per_model_per_tag.py
#  Used by   : CHECK_FIXES.bat; bench/vm_tests.py.
#  Uses      : warp2/store/context_reading.py.
#  Description:
#    THAT WHAT A MODEL NEEDS IS LEARNED PER TAG, AND THAT NOTHING THAT CAME BEFORE CHANGED.
#    Andrew, 2026-12-01: what the KG gives a model should have "its own system for data it needs for each model
#    doing each tag that is tracked and recorded."
#    The second half of that is the half a test earns its place on: the tag board is NARROWER than the model's,
#    its prior is the model's own board, and a caller that gives no tag gets exactly the chain it always got.
#    A change to a learned chain that quietly moved the old boards would throw away everything the warp has
#    learned about every model, so this is pinned.
#  User intention (Andrew, 2026-12-01): per model, per tag, tracked and recorded. BUILD_LOG 2500.
# ============================================================================
"""That the context reading learns per model per tag, and that the chain without a tag is untouched."""
from __future__ import annotations

from warp2.store.context_reading import ContextReading


class StandInTagnet:
    """Intention: a tag network that only remembers what it was asked and told."""

    def __init__(self) -> None:
        """Intention: nothing asked yet."""
        self.chosen: list = []
        self.recorded: list = []

    def choose(self, board, stream="", under=(), among=()):
        """Intention: the board it was asked on, and the chain behind it."""
        self.chosen.append((board, tuple(under)))
        return among[0] if among else ""

    def record_use(self, reading, returned=0, chosen_rank=None, worked=False, purpose=""):
        """Intention: which board a use was recorded on."""
        self.recorded.append(purpose)
        return purpose


def a_reading(fleet_of=None):
    """Intention: the thing under test, with a stand-in network."""
    net = StandInTagnet()
    return net, ContextReading(net, ("wide", "narrow"), fleet_of=fleet_of)


def test_the_tag_board_is_narrower_than_the_models_and_rests_on_it():
    """Intention: a tag nobody has done yet starts from how THIS MODEL does THIS KIND of work, rather than from
    nothing - which is what makes a new tag cheap instead of a cold start."""
    _net, reading = a_reading()
    held = reading.boards("build", "qwen", "point")
    assert held[0].endswith(":qwen:tag=point")
    assert held[1].endswith(":qwen")
    assert held[2].endswith(":build")
    assert len(held) == 4 and held[3] == "context"


def test_a_caller_that_gives_no_tag_gets_the_chain_it_always_got():
    """Intention: THE ONE THAT PROTECTS WHAT IS ALREADY LEARNED. Every caller in the warp gives no tag, and if
    this chain moved, everything the warp has learned about every model would be on boards nobody reads."""
    _net, reading = a_reading()
    assert reading.boards("build", "qwen") == ("context:build:qwen", "context:build", "context")
    assert reading.boards("build", "") == ("context:build", "context")
    assert reading.boards("", "") == ("context",)


def test_a_tag_without_a_model_still_has_a_board_of_its_own():
    """Intention: the model is only known for sure after the work is done, so a pick with a tag and no model
    must still land somewhere narrower than the kind."""
    _net, reading = a_reading()
    assert reading.boards("build", "", "point") == ("context:build:tag=point", "context:build", "context")
    assert reading.boards("", "", "point") == ("context:tag=point", "context")


def test_the_tag_board_is_recorded_on_and_not_only_chosen_on():
    """Intention: "tracked AND recorded". A board that is picked from and never written to never learns, so the
    use is recorded on every board in the chain, the tag's included."""
    net, reading = a_reading()
    reading.record("wide", "build", "qwen", used=3, worked=True, tag="point")
    assert net.recorded == ["context:build:qwen:tag=point", "context:build:qwen", "context:build", "context"]
    net.recorded.clear()
    reading.record("wide", "build", "qwen", used=3, worked=True)
    assert net.recorded == ["context:build:qwen", "context:build", "context"]


def test_a_pick_reads_the_narrowest_board_with_the_rest_behind_it():
    """Intention: the pick is made on the tag's own board with the broader ones as its prior, which is the shape
    the file already used for the model's board and is why a tag costs nothing to add."""
    net, reading = a_reading(fleet_of=lambda: type("F", (), {"likely": staticmethod(lambda kind: "qwen")})())
    reading.pick("build", stream="s", tag="point")
    board, under = net.chosen[-1]
    assert board == "context:build:qwen:tag=point"
    assert under == ("context:build:qwen", "context:build", "context")
