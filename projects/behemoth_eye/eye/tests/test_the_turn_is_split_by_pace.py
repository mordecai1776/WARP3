# WARP3/projects/behemoth_eye/eye/tests/test_the_turn_is_split_by_pace.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_the_turn_is_split_by_pace.py
#  Used by   : pytest.
#  Uses      : eye/turn_split.py, eye/warp_eye.py (WarpEye.claims),
#              eye/tensegrity/trainable.py (PairTrainable.watched_right).
#  Description:
#    A training turn's seconds are split by what each claimant's due work
#    costs at its measured pace; the master claims by its backlog; the held-
#    back pieces are read as a share right.
#  User intention (Andrew, 2026-11-01): "If there is no improvement from
#    training there is a problem. It means we need better training."
# ============================================================================
from __future__ import annotations

from types import SimpleNamespace

import torch


def test_the_seconds_follow_the_claims_and_add_up():
    """Intention: 100 s claimed against 300 s gets a quarter; nothing is lost."""
    from projects.behemoth_eye.eye.turn_split import split
    got = split(400.0, {"a": 100.0, "b": 300.0})
    assert abs(got["a"] - 100.0) < 1e-9 and abs(got["b"] - 300.0) < 1e-9


def test_an_unmeasured_claim_is_the_measured_mean_and_none_measured_is_even():
    """Intention: nothing unseen is starved or given the whole turn."""
    from projects.behemoth_eye.eye.turn_split import split
    got = split(300.0, {"a": 100.0, "b": 200.0, "new": None})
    assert abs(got["new"] - 100.0) < 1e-9 and abs(sum(got.values()) - 300.0) < 1e-9
    assert split(90.0, {"a": None, "b": 0.0, "c": True}) == {"a": 30.0, "b": 30.0, "c": 30.0}
    assert split(10.0, {}) == {}


def test_the_master_claims_by_its_backlog_and_a_resting_part_claims_nothing():
    """Intention: the master's claim is its seconds a piece times what waits; a part not due claims nothing."""
    from projects.behemoth_eye.eye.warp_eye import EVERYTHING, WarpEye
    warp = object.__new__(WarpEye)
    master = f"{EVERYTHING}web"
    warp.pending = {master: [("x", "y", "z")] * 300, "math": [("a", "b", "c")] * 10, "rest": [("a", "b", "c")] * 10,
                    "new": [("a", "b", "c")] * 4}
    warp.parts = {master: {"pace": {"rounds": 3, "each": 2.0}},
                  "math": {"classes": ["right"], "pace": {"rounds": 3, "mean": 1.0, "each": 5.0}},
                  "rest": {"classes": ["right"], "pace": {"rounds": 3, "mean": -1.0, "square": 0.0, "each": 5.0,
                                                          "rest": 4, "waited": 0}},
                  "new": {"classes": ["right"]}}
    warp.used_by_master = SimpleNamespace(owed=lambda names: [])
    got = warp.claims()
    assert got[master] == 600.0 and got["math"] == 50.0 and got["new"] is None and "rest" not in got


class _Net:
    def __init__(self, logits):
        self._logits = logits

    def logits(self, inputs):
        return self._logits[: inputs.size(0)]


def test_the_watched_pieces_are_read_as_a_share_right():
    """Intention: two of three watched rows answered with their own class is 2/3; none watched is None."""
    from projects.behemoth_eye.eye.tensegrity.trainable import PairTrainable
    logits = torch.tensor([[5.0, 0.0], [0.0, 5.0], [5.0, 0.0]])
    pair = SimpleNamespace(normal=_Net(logits), inverse=_Net(logits), share=SimpleNamespace(share=0.0))
    spreads = torch.tensor([[1.0, 0.0], [0.0, 1.0], [0.0, 1.0]])
    seen = PairTrainable(pair, torch.zeros(1, 3), spreads[:1], torch.zeros(3, 3), spreads)
    assert abs(seen.watched_right() - 2.0 / 3.0) < 1e-6
    assert PairTrainable(pair, torch.zeros(1, 3), spreads[:1]).watched_right() is None
