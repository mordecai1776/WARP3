# WARP3/projects/behemoth_eye/pairs/tests/test_probe_rows.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/pairs/tests/test_probe_rows.py
#  Used by   : pytest.
#  Uses      : pairs/pop_net.py (learn_values: weights, keep, each),
#              pairs/pop_pair.py (read: aside, copies).
#  Description:
#    The ability probe keeps only the rows it is told to (an even sample with
#    its own loss); rows carry their own weights; each row's loss comes back;
#    a measuring read sets nothing aside, and what is set aside is a copy of
#    the row, not a view of the whole batch.
#  User intention (Andrew, 2026-10-04): "Lets test each one as we go ...
#    We should try to get all of them fixed."
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.pairs.fronts import VECTOR  # noqa: E402
from behemoth_eye.pairs.pop_net import PopNet, _mean_one  # noqa: E402
from behemoth_eye.pairs.pop_pair import PopPair  # noqa: E402


def test_the_probe_keeps_only_the_rows_it_is_told_and_their_own_loss():
    net = PopNet("test:probe rows", 4, VECTOR, "cpu", width=8)
    torch.manual_seed(0)
    x = torch.randn(200, 8)
    said = net.learn_values(x, torch.tanh(x[:, :4]), keep=20)
    inputs, loss_of, *_ = net.probe.batches()[-1]
    assert inputs.shape == (20, 8)
    with torch.no_grad():
        assert float(loss_of(net.model(inputs))) >= 0.0
    assert said["each"].shape == (200,)
    net.learn_values(x, torch.tanh(x[:, :4]))  # keep 0: the whole batch, as before
    assert net.probe.batches()[-1][0].shape == (200, 8)


def test_rows_carry_their_own_weights():
    w = _mean_one(torch.tensor([3.0, 1.0]), 2, "cpu")
    assert torch.allclose(w, torch.tensor([1.5, 0.5]))
    assert _mean_one(None, 2, "cpu") is None and _mean_one(torch.zeros(2), 2, "cpu") is None
    assert _mean_one(torch.ones(3), 2, "cpu") is None  # a wrong count is no weighting, never a guess
    net = PopNet("test:weights", 4, VECTOR, "cpu", width=8)
    x = torch.randn(2, 8)
    wanted = torch.tanh(x[:, :4])
    said = net.learn_values(x, wanted, weights=torch.tensor([1.0, 0.0]))
    assert abs(said["loss"] - round(float(said["each"][0]), 4)) < 2e-4, "a weight of nought takes the row out"


def test_a_measuring_read_sets_nothing_aside_and_what_is_set_aside_is_a_copy():
    pair = PopPair("test:aside", ["is", "is not"], VECTOR, "cpu", width=8)
    batch = torch.randn(64, 8)
    pair.read(batch, aside=False)
    assert len(pair.set_aside) == 0
    pair.read(batch)
    kept = pair.set_aside[0]["input"]
    assert len(pair.set_aside) == 64 and kept.untyped_storage().nbytes() == 8 * 4
