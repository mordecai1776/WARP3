# WARP3/warp2/store/tests/test_context_reading.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/tests/test_context_reading.py
#  Used by   : pytest.
#  Uses      : warp2/store/context_reading.py, warp2/store/tagnet.py,
#              warp2/store/store.py.
#  Description:
#    The lens folded into the tag network: the context reading is learned per
#    model and kind, a new board starts from the broader one, and a model's
#    name is never handed back as a reading.
#  User intention (Andrew, 2026-09-15 / 2026-09-18):
#    "It also changes with each model." — fold the lens into the tag network.
# ============================================================================
from __future__ import annotations

from warp2.store.context_reading import ContextReading
from warp2.store.store import Store
from warp2.store.tagnet import TagNet


class _Fleet:
    """Intention: a fleet whose likeliest model is fixed, for the test."""

    def __init__(self, name: str) -> None:
        self.name = name

    def likely(self, kind: str) -> str:
        """Intention: always the same model."""
        return self.name


def _net(tmp_path):
    """Intention: the two readings the loop registers, plus a model in the same net."""
    net = TagNet(Store(tmp_path / "store"))
    net.register("near", hops=1, terms=0.35, depth=1)
    net.register("wide", hops=2, terms=0.90, depth=3, expand=1)
    net.register("qwen-1.5b")
    return net


def test_the_boards_run_narrow_to_broad():
    """Intention: model on kind, then kind, then everything."""
    boards = ContextReading(None, ()).boards("build", "qwen-1.5b")
    assert boards == ("context:build:qwen-1.5b", "context:build", "context")
    assert ContextReading(None, ()).boards("", "") == ("context",)


def test_a_model_name_is_never_the_reading(tmp_path):
    """Intention: the fleet shares this net; only readings may answer."""
    net = _net(tmp_path)
    picker = ContextReading(net, ("near", "wide"), fleet_of=lambda: _Fleet("qwen-1.5b"))
    names = {picker.pick("build", stream=f"work:{n}").name for n in range(20)}
    assert names <= {"near", "wide"}


def test_a_use_is_learned_on_every_board(tmp_path):
    """Intention: the model's board and the broad ones all move."""
    net = _net(tmp_path)
    picker = ContextReading(net, ("near", "wide"))
    picker.record("near", "build", "qwen-1.5b", used=3, worked=True)
    for board in ("context:build:qwen-1.5b", "context:build", "context"):
        assert net.trials("near", board) == 1


def test_a_new_models_board_starts_from_what_is_already_known(tmp_path):
    """Intention: smooth — a new model inherits the broad weight, not neutral."""
    net = _net(tmp_path)
    picker = ContextReading(net, ("near", "wide"))
    for _ in range(6):
        picker.record("wide", "build", "old-model", used=2, worked=True)
    fresh = picker.boards("build", "new-model")
    assert net.weight("wide", fresh[0], fresh[1:]) == net.weight("wide", "context:build", ("context",))
    assert net.weight("wide", fresh[0], fresh[1:]) > 500


def test_a_models_own_record_outweighs_the_prior(tmp_path):
    """Intention: what this model did counts for more as it piles up."""
    net = _net(tmp_path)
    picker = ContextReading(net, ("near", "wide"))
    for _ in range(6):
        picker.record("wide", "build", "old-model", used=2, worked=True)
    for _ in range(12):
        picker.record("wide", "build", "new-model", used=0, worked=False)
    board = picker.boards("build", "new-model")
    assert net.weight("wide", board[0], board[1:]) < net.weight("wide", "context:build", ("context",))
