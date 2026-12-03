# WARP3/projects/behemoth_eye/eye/tests/test_a_put_back_controller_edits_the_live_network.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_put_back_controller_edits_the_live_network.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/tensegrity/trainable.py (PairTrainable), pairs/compensate.py
#              (compensating); torch; (stdlib) gc.
#  Description:
#    BUILD_LOG 927. Live 2026-10-29 seq 11770, train_eye failed after 767 s:
#    "the network this edit was for is gone". A round grew a network, so
#    the pair was put back the whole way; the quick copy then kept a
#    controller copied from the network that was let go. The next quick
#    put-back gave the live network that controller: it edited a copy of
#    the OLD model, whose edit wrapper read the gone network. These tests
#    fail on the old code and pass on the new: after a whole put-back and
#    then a quick one, the controller edits the live network's own model,
#    and an edit through it works.
#  User intention (Andrew, 2026-09-19): "make a checkpoint for a model and
#    then it takes the limited trainset and trains on one example then see
#    the the loss then it will test how it then does on all the examples".
# ============================================================================
from __future__ import annotations

import gc
import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.tensegrity.trainable import PairTrainable  # noqa: E402
from behemoth_eye.pairs.compensate import compensating  # noqa: E402


class _Model(torch.nn.Module):
    """A stand-in pop model: a layer, and an edit that says it was applied."""

    def __init__(self, width: int = 3) -> None:
        super().__init__()
        self.layer = torch.nn.Linear(2, width)

    def apply_edit(self, proposal):
        """Intention: an edit that changes nothing and says so."""
        return {"applied": proposal}


class _Controller:
    """A stand-in growth controller: it edits the model it holds."""

    def __init__(self, model) -> None:
        self.model = model

    def edit(self, proposal):
        """Intention: as adaptive.py's _apply_proposal does — through the held model."""
        return self.model.apply_edit(proposal)


class _Net:
    """A stand-in PopNet: model wrapped for compensation, optimizer, controller."""

    def __init__(self, width: int = 3) -> None:
        self.model = _Model(width)
        self.optimizer = torch.optim.SGD(self.model.parameters(), lr=0.1)
        self.controller = _Controller(self.model)
        self.batches = 0
        self.model.apply_edit = compensating(type(self.model).apply_edit.__get__(self.model),
                                             self.model, self._probe_inputs)

    def _probe_inputs(self):
        """Intention: no recent batches, so nothing to fold."""
        return None

    def grow(self) -> None:
        """Intention: as a rebuild does — a bigger model swapped in and wrapped."""
        self.model = _Model(5)
        self.optimizer = torch.optim.SGD(self.model.parameters(), lr=0.1)
        self.controller.model = self.model
        self.model.apply_edit = compensating(type(self.model).apply_edit.__get__(self.model),
                                             self.model, self._probe_inputs)


class _Pair:
    """A stand-in pair of two networks."""

    def __init__(self) -> None:
        self.normal, self.inverse = _Net(), _Net()


def _whole_then_quick():
    """A checkpoint; a network grows (whole put-back); then a quick put-back."""
    pair = _Pair()
    trainable = PairTrainable(pair, torch.zeros(2, 2), torch.tensor([[1.0, 0.0], [0.0, 1.0]]))
    saved = trainable.checkpoint()
    pair.normal.grow()
    trainable.restore(saved)          # whole way: the grown network is let go
    gc.collect()
    trainable.restore(saved)          # quick way
    gc.collect()
    return pair


def test_the_controller_holds_the_live_networks_model():
    """After whole then quick put-back, each controller edits its own network's model."""
    pair = _whole_then_quick()
    for net in (pair.normal, pair.inverse):
        assert net.controller.model is net.model


def test_an_edit_through_the_controller_works():
    """The live 11770 error: an edit through the controller says the network is gone."""
    pair = _whole_then_quick()
    for net in (pair.normal, pair.inverse):
        assert net.controller.edit("add_node") == {"applied": "add_node"}


def test_the_put_back_is_still_exact():
    """The weights after a whole-then-quick put-back are the checkpoint's."""
    pair = _Pair()
    trainable = PairTrainable(pair, torch.zeros(2, 2), torch.tensor([[1.0, 0.0], [0.0, 1.0]]))
    before = {k: v.clone() for k, v in pair.normal.model.state_dict().items()}
    saved = trainable.checkpoint()
    pair.normal.grow()
    trainable.restore(saved)
    with torch.no_grad():
        pair.normal.model.layer.weight.add_(1.0)
    trainable.restore(saved)
    after = pair.normal.model.state_dict()
    assert all(torch.equal(before[k], after[k]) for k in before)
