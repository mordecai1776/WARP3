# WARP2/projects/behemoth_eye/pairs/tests/test_an_edit_always_has_its_network.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/pairs/tests/test_an_edit_always_has_its_network.py
#  Used by   : pytest; WARP2/CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/pairs (PopNet, compensate); torch;
#              (stdlib) gc.
#  Description:
#    A pop network whose compensated apply_edit was left made for a network
#    that is gone (a let-go copy) wraps its edits again before its own turns,
#    so an edit never raises "the network this edit was for is gone"; a wrap
#    that already serves it is kept as it is.
#  User intention (Andrew, 2026-10-16): "get everything in working order".
#    BUILD_LOG 1088 (live train_eye child 2908, 2026-11-02 11:10 UTC:
#    ReferenceError('the network this edit was for is gone'), step lost).
# ============================================================================
from __future__ import annotations

import gc
import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.pairs.compensate import compensating  # noqa: E402
from behemoth_eye.pairs.fronts import VECTOR  # noqa: E402
from behemoth_eye.pairs.pop_net import PopNet  # noqa: E402


def _learned(name: str, seed: int) -> tuple:
    """Intention: a small vector network past its first epoch, and the inputs it learns on."""
    torch.manual_seed(seed)
    net = PopNet(name, 4, VECTOR, "cpu", width=8)
    x = torch.randn(64, 8)
    for _ in range(4):
        net.learn_values(x, torch.tanh(x[:, :4]))
    net.epoch = 2
    return net, x


def _wrap_for_a_gone_network(net) -> None:
    """Intention: put on net's model the wrap a let-go network left there — it reads its nodes on a network that is gone."""
    other = PopNet("test:edit_gone_other", 4, VECTOR, "cpu", width=8)
    model = net.model
    model.apply_edit = compensating(type(model).apply_edit.__get__(model), model, other._probe_inputs)
    del other
    gc.collect()
    assert model.apply_edit._inputs() is None


def _serves_net(net) -> bool:
    """Intention: the wrap on net's model edits that model and reads its nodes on net itself."""
    wrap = net.model.apply_edit
    inputs = wrap._inputs()
    return wrap._model() is net.model and inputs is not None and inputs.__self__ is net


def test_a_wrap_left_for_a_gone_network_is_made_again_at_the_batch_turn():
    """Intention: past the first epoch, a batch's turn wraps the edits for this network again, and learning goes on."""
    net, x = _learned("test:edit_follows", 0)
    _wrap_for_a_gone_network(net)
    for _ in range(6):
        net.learn_values(x, torch.tanh(x[:, :4]))
    assert _serves_net(net)


def test_the_epoch_turn_makes_it_again_too():
    """Intention: the epoch pass (removals and growth) also edits through a wrap made for this network."""
    net, _ = _learned("test:edit_follows_epoch", 1)
    _wrap_for_a_gone_network(net)
    net._epoch_turn()
    assert _serves_net(net)


def test_a_wrap_that_serves_is_kept_as_it_is():
    """Intention: a wrap made for this network is not replaced on every turn."""
    net, x = _learned("test:edit_kept", 2)
    before = net.model.apply_edit
    net._wrap_edits()
    assert net.model.apply_edit is before
    assert before.serves(net.model, net)
