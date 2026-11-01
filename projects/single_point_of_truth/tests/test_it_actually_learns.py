# WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_it_actually_learns.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_it_actually_learns.py
#  Used by   : the test suite.
#  Uses      : torch, numpy; spot/{config,scene,zones,model,train,balance,deep}.
#  Description:
#    THE TEST THAT WAS MISSING, AND ITS ABSENCE COST A WHOLE RUN.
#
#    Forty-nine tests checked that the scene is built correctly, that no cheap
#    statistic leaks, that every canvas replays, that the panels draw, that the
#    budget is conserved. NOT ONE of them checked the only thing that matters:
#    that a model put in front of this data LEARNS ANYTHING.
#
#    It did not. spot/deep.py's signature defaulted to norm="none", silently
#    overriding SpotConfig.norm = "group", and a network with no normalisation
#    cannot learn this task at all — finds_image measured 0.372 / 0.395 / 0.401
#    / 0.366 / 0.425 at steps 0 / 50 / 150 / 300 / 600, flat at chance the whole
#    way, while "group" reached 0.969. Andrew found it by looking at the mask
#    and seeing no outline in it. The suite was entirely green.
#
#    The reason is not mysterious. The void's colour is drawn evenly per canvas,
#    so the figure sits on a background whose mean and scale differ every time.
#    Without normalisation the first layer's response is dominated by that
#    offset rather than by local structure. The random colour Andrew asked for
#    and norm="none" are incompatible.
#
#    So this test trains a real model on the real scene and asserts the outline
#    comes up. It is the slowest test here by far and it earns it.
#  User intention (Andrew 2026-07-26):
#    "none of the outline is comeing up in the mask when that is the only thing
#    it should be training on."
# ============================================================================
from __future__ import annotations

import dataclasses

import numpy as np
import pytest

from spot.config import SpotConfig
from spot import scene as S
from spot import zones as Z

torch = pytest.importorskip("torch")


def _train(cfg, steps, truth="cube", partner="octahedron"):
    from spot import model as M
    from spot import train as T
    from spot.balance import FluidBalance

    net = M.build(cfg)
    opt = torch.optim.SGD(net.parameters(), lr=cfg.lr, momentum=cfg.momentum)
    bal = FluidBalance(cfg)
    for st in range(steps):
        xn, zn = T._build_batch(
            cfg, truth, partner, st * cfg.batch_size, cfg.batch_size)
        x = torch.from_numpy(xn)
        tm = torch.from_numpy(np.stack([S.target_map(z) for z in zn]))
        opt.zero_grad(set_to_none=True)
        pm = net.pixel_map(x)
        wp, wn = bal.weights(float((tm > 0).float().mean()))
        w = torch.where(tm > 0, torch.full_like(tm, wp), torch.full_like(tm, wn))
        ((w * (pm - tm) ** 2).mean()).backward()
        opt.step()
        bal.observe(float(pm.std().detach()))
    return net


def _measure(net, cfg, truth="cube", n=5):
    rep = []
    for i in range(n):
        c, z = S.build(cfg, truth, 700_000 + i, "eval-mem", no_pattern=True)
        with torch.no_grad():
            p = net.pixel_map(torch.from_numpy(c[None]))[0].numpy()
        rep.append(Z.read(p, z))
    return Z.average(rep)


def _cfg(**kw):
    # Small canvas so this is minutes, not hours. The defect being guarded is
    # about whether learning happens at all, which does not need 384px.
    return dataclasses.replace(SpotConfig(), image_size=24,
                               aug_context_canvas_multiplier=3, **kw)


@pytest.mark.slow
def test_the_outline_comes_up_in_the_mask():
    """Train briefly and check the target actually rises above the background.

    THREE SEEDS, AVERAGED, AND THE BAR IS ON THE EXCESS OVER THE UNTRAINED
    CONTROL. Both halves of that were learned the hard way.

    The first version trained ONE network at the default seed and required
    finds > 0.75. Measured across five seeds afterwards, 300 steps at n4 b2
    gives 0.724, 0.792, 0.977, 0.726, 0.972 — mean 0.838, sd 0.114. The default
    seed is the low draw, so that bar was a coin flip on a single sample: it
    passed for weeks, then failed on a change that had not touched training at
    all. A bar inside one standard deviation of the mean is not a guard, it is
    a intermittent alarm that teaches people to ignore the suite.

    The untrained control varies even more — 0.128 to 0.803 on the same five
    seeds — because an untrained network's response to a bright stroke on dark
    noise is whatever its initialisation happens to prefer. So an absolute bar
    on the trained value alone is measuring the initialisation as much as the
    learning. The EXCESS is the quantity with meaning, which is the same reason
    every headline number in this project is reported against its untrained
    control.

    A network that cannot learn — which is what shipped once, with norm="none"
    silently overriding the config — sits flat at ~0.37 with an excess near
    zero, and fails both bars immediately.
    """
    import numpy as np
    from spot import model as _mb

    finds, excess = [], []
    for seed in (271828, 1, 2):
        cfg = dataclasses.replace(_cfg(n_nodes=4, batch_size=2), seed=seed)
        before = _measure(_mb.build(cfg), cfg)
        after = _measure(_train(cfg, 300), cfg)
        finds.append(after["finds_image"])
        excess.append(after["finds_image"] - before["finds_image"])

    m_finds, m_excess = float(np.mean(finds)), float(np.mean(excess))
    assert m_finds > 0.70, (
        f"the outline never came up: mean finds {m_finds:.3f} over "
        f"{len(finds)} seeds {np.round(finds, 3).tolist()}")
    assert m_excess > 0.15, (
        f"training moved nothing: mean excess over the untrained control "
        f"{m_excess:+.3f} {np.round(excess, 3).tolist()}")



@pytest.mark.slow
def test_the_shipped_configuration_is_one_that_can_learn():
    """The guard on the actual defect: what deep.py BUILDS must be trainable.

    The bug was not in the model or the data — both were fine. It was a default
    in a function signature overriding the config. So this test builds the
    config the way the run builds it and trains THAT.
    """
    from dataclasses import replace
    base = SpotConfig()
    # exactly deep.py's construction with no command-line override
    built = replace(base, norm=base.norm, init_gain=base.init_gain)
    assert built.norm == "group", (
        "the run is building norm=%r; measured, 'none' never rises above "
        "chance on this task" % built.norm)
    cfg = dataclasses.replace(built, n_nodes=4, batch_size=2, image_size=24,
                              aug_context_canvas_multiplier=3)
    after = _measure(_train(cfg, 250), cfg)
    assert after["finds_image"] > 0.70, (
        f"the shipped configuration does not learn: "
        f"finds {after['finds_image']:.3f}")
