# WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_model_alive.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_model_alive.py
#  Used by   : pytest (skips cleanly where torch is absent).
#  Uses      : torch; spot/{config,model}.
#  Description:
#    THE DEAD-NETWORK TRIPWIRE. A build that emits a constant map and zero
#    gradients is not a training problem, it is a broken network — and it is
#    invisible from the outside, because a dead model trains quietly for days
#    and reports honest-looking zeros.
#
#    The bug this locks out: init was written as `if p.dim() > 1: xavier else:
#    p.zero_()`, which zeroed GroupNorm's SCALE (gamma is 1-D) alongside the
#    biases. gamma = 0 makes the layer emit exactly zero, killing the forward
#    pass and every upstream gradient. Three of four factor settings used
#    GroupNorm, so most of the sweep was training dead networks and every
#    result was a zero that looked like an honest measurement.
#  User intention (Andrew 2026-07-25):
#    Guessing at the collapse cost two runs. The build must prove it is alive.
# ============================================================================
from __future__ import annotations

import pytest

from spot.config import SpotConfig
from spot import model as spot_model

torch = pytest.importorskip("torch")

from dataclasses import replace   # noqa: E402


NORMS = ("group", "none")
NODES = (1, 4, 13)


@pytest.mark.parametrize("norm", NORMS)
@pytest.mark.parametrize("n", NODES)
def test_norm_scales_are_not_zeroed(n, norm):
    """GroupNorm scale must init to 1.0 — at 0.0 the layer emits nothing."""
    net = spot_model.build(replace(SpotConfig(), n_nodes=n, norm=norm))
    for mod in net.modules():
        if isinstance(mod, torch.nn.GroupNorm):
            assert float(mod.weight.abs().min()) > 0.0, "GroupNorm gamma is zero"
            assert torch.allclose(mod.weight, torch.ones_like(mod.weight))


@pytest.mark.parametrize("norm", NORMS)
@pytest.mark.parametrize("n", NODES)
def test_map_is_not_constant_and_gradients_flow(n, norm):
    """A fresh net must vary across the map AND pass gradient to every layer."""
    cfg = replace(SpotConfig(), n_nodes=n, norm=norm)
    net = spot_model.build(cfg)
    gen = torch.Generator().manual_seed(0)
    x = torch.rand(2, cfg.channels, 32, 32, generator=gen) * 2 - 1

    pmap = net.pixel_map(x)
    assert float(pmap.std()) > 1e-6, f"constant map (dead network), n={n} norm={norm}"

    pmap.pow(2).mean().backward()
    total = sum(float(p.grad.norm()) for p in net.parameters() if p.grad is not None)
    assert total > 1e-5, f"no gradient (dead network), n={n} norm={norm}, total={total:.2e}"

    body_weight_grads = [float(m.weight.grad.norm()) for m in net.modules()
                         if isinstance(m, torch.nn.Conv2d) and m.weight.grad is not None]
    assert all(g > 0.0 for g in body_weight_grads), \
        f"a conv layer received exactly zero gradient, n={n} norm={norm}"
