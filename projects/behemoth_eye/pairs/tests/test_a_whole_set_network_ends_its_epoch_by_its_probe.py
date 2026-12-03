# WARP3/projects/behemoth_eye/pairs/tests/test_a_whole_set_network_ends_its_epoch_by_its_probe.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/pairs/tests/test_a_whole_set_network_ends_its_epoch_by_its_probe.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/pairs (PopNet, PopPair, BATCHES_PER_EPOCH); torch.
#  Description:
#    A network taught its whole set in every step ends an epoch when its
#    ability probe has been filled with its own batches (the probe's own
#    size); a network learning from a stream still ends one every
#    BATCHES_PER_EPOCH batches; a pair marks both its networks; the mark is
#    kept and comes back on restore.
#  User intention (Andrew, 2026-10-16): "get everything in working order".
#    BUILD_LOG 1092/1094 (the say action never learned: no growth before
#    its first 500-batch epoch); Muse-1070 ("the probe gives the floor").
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.pairs import pop_net  # noqa: E402
from behemoth_eye.pairs.fronts import VECTOR  # noqa: E402
from behemoth_eye.pairs.pop_net import PopNet  # noqa: E402
from behemoth_eye.pairs.pop_pair import PopPair  # noqa: E402


def _taught(net, steps: int) -> list:
    """Intention: the same small set taught `steps` times; the epoch number after each step."""
    torch.manual_seed(0)
    x = torch.randn(6, 8)
    wanted = torch.nn.functional.one_hot(torch.arange(6) % 3, 3).float()
    out = []
    for _ in range(steps):
        net.learn(x, wanted)
        out.append(net.epoch)
    return out


def test_a_whole_set_network_ends_its_epoch_when_its_probe_is_filled():
    """Intention: epoch 2 begins right after the probe's own number of batches, and again after as many more."""
    net = PopNet("test:whole_set_epoch", 3, VECTOR, "cpu", width=8)
    net.whole_set = True
    each = net.probe.each
    epochs = _taught(net, 2 * each)
    assert epochs[each - 2] == 1
    assert epochs[each - 1] == 2
    assert epochs[2 * each - 1] == 3


def test_a_stream_network_still_waits_its_full_epoch():
    """Intention: a network not marked keeps the measured 500-batch epoch (unchanged)."""
    net = PopNet("test:stream_epoch", 3, VECTOR, "cpu", width=8)
    epochs = _taught(net, 2 * net.probe.each)
    assert set(epochs) == {1}
    assert pop_net.BATCHES_PER_EPOCH == 500


def test_a_pair_marks_both_networks_and_the_mark_comes_back():
    """Intention: PopPair.whole_set reaches both networks; kept() and restore() carry it."""
    pair = PopPair("test:whole_set_pair", ["a", "b", "c"], VECTOR, "cpu", width=8)
    assert pair.whole_set is False
    pair.whole_set = True
    assert pair.normal.whole_set and pair.inverse.whole_set
    back = PopPair.restore(pair.kept(), "cpu")
    assert back.whole_set is True and back.inverse.whole_set is True
    assert back.normal.epoch_from == back.normal.batches
