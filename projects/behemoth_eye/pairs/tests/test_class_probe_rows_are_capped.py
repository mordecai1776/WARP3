# WARP2/projects/behemoth_eye/pairs/tests/test_class_probe_rows_are_capped.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/pairs/tests/test_class_probe_rows_are_capped.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : pairs/pop_net.py (learn, PROBE_ROWS, probe).
#  Description:
#    A class-taught batch bigger than PROBE_ROWS is kept in the ability probe
#    as an even sample of PROBE_ROWS rows with their own targets and weights;
#    a smaller batch is still kept whole. (BUILD_LOG 921: concept pairs kept
#    whole 8,000-41,000-row batches, 11.8 GB on the graphics card.)
#  User intention (Andrew, 2026-10-02): "then lets fix it" — the memory.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.pairs import pop_net  # noqa: E402
from behemoth_eye.pairs.fronts import VECTOR  # noqa: E402
from behemoth_eye.pairs.pop_net import PopNet  # noqa: E402
from behemoth_eye.pairs.targets import normal, soft_loss  # noqa: E402


def _batch(rows: int):
    torch.manual_seed(1)
    x = torch.randn(rows, 8)
    labels = (x[:, 0] > 0).long()
    return x, normal(labels, 2)


def test_a_big_class_batch_is_kept_as_a_sample_with_its_own_rows_loss(monkeypatch):
    monkeypatch.setattr(pop_net, "PROBE_ROWS", 50)
    net = PopNet("test:class probe cap", 2, VECTOR, "cpu", width=8)
    x, t = _batch(300)
    w = torch.rand(300) + 0.1
    net.learn(x, t, weights=w)
    inputs, loss_of, *_ = net.probe.batches()[-1]
    assert inputs.shape == (50, 8), "the probe keeps PROBE_ROWS rows, not the whole batch"
    # The kept rows are rows of the batch, and the loss is theirs, with their own weights.
    match = [(x == row).all(dim=1).nonzero().flatten() for row in inputs]
    assert all(m.numel() == 1 for m in match)
    index = torch.cat(match)
    with torch.no_grad():
        logits = net.model(inputs)
        assert torch.allclose(loss_of(logits), soft_loss(logits.float(), t[index], w[index]))


def test_a_small_class_batch_is_still_kept_whole(monkeypatch):
    monkeypatch.setattr(pop_net, "PROBE_ROWS", 50)
    net = PopNet("test:class probe small", 2, VECTOR, "cpu", width=8)
    x, t = _batch(40)
    net.learn(x, t)
    assert net.probe.batches()[-1][0].shape == (40, 8)


def test_the_cap_is_set():
    assert 0 < pop_net.PROBE_ROWS <= 8192
