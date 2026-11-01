# WARP2/projects/behemoth_eye/pairs/tests/test_value_loss_pixel_weights.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/pairs/tests/test_value_loss_pixel_weights.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : pairs/value_loss.py, pairs/pop_pair.py, pairs/fronts.py; torch.
#  Description:
#    Each value can count by its own weight: a value with weight nought adds
#    nothing to the loss, equal weights give the old loss exactly, and from
#    the same start a value ends closer when it is weighted heavily.
#  User intention (Andrew, 2026-10-25): "per pixel correction weighted to
#    error". BUILD_LOG 666.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.pairs.fronts import VECTOR  # noqa: E402
from behemoth_eye.pairs.pop_pair import PopPair  # noqa: E402
from behemoth_eye.pairs.value_loss import value_loss  # noqa: E402


def test_a_value_weighted_nought_adds_nothing_and_equal_weights_are_the_old_loss():
    """Intention: the weights decide how much each value's error counts."""
    actual = torch.tensor([[0.0, 0.0, 0.0, 0.9]])
    wanted = torch.zeros(1, 4)
    assert float(value_loss(actual, wanted, pixel_weights=torch.tensor([[1.0, 1.0, 1.0, 0.0]]))) == 0.0
    assert torch.allclose(value_loss(actual, wanted, pixel_weights=torch.ones(1, 4)), value_loss(actual, wanted))


def _taught(weights: list) -> torch.Tensor:
    """Intention: the same pair, same start, taught two values with these weights; how far off each ends."""
    torch.manual_seed(0)
    pair = PopPair("weighted values", ["a", "b"], VECTOR, "cpu", width=6)
    x = torch.randn(64, 6)
    wanted = torch.full((64, 2), 0.8)
    for _ in range(40):
        pair.learn_values(x, wanted, pixel_weights=torch.tensor([weights]).repeat(64, 1))
    return (pair.read_values(x) - wanted).abs().mean(dim=0)


def test_a_value_comes_closer_when_it_is_weighted_heavily():
    """Intention: from the same start, each value ends closer when it carries the heavy weight than when it carries the light one."""
    a_heavy, b_heavy = _taught([9.0, 0.1]), _taught([0.1, 9.0])
    assert float(a_heavy[0]) < float(b_heavy[0])
    assert float(b_heavy[1]) < float(a_heavy[1])
