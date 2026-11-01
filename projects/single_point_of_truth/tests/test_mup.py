# WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_mup.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_mup.py
#  Used by   : the test suite.
#  Uses      : torch, numpy; spot/{config,model,scene,train,balance}.
#  Description:
#    THE COORDINATE CHECK — the standard verification that a muP
#    implementation is actually muP, and the thing that must pass before any
#    result on the node axis is worth reading.
#
#    WHAT IT DOES. Train several widths for a handful of steps and record the
#    mean absolute activation at each layer. Under muP that magnitude does not
#    grow with width. Under standard parametrization it grows roughly in
#    proportion to width, and THAT growth is the mechanism by which the optimal
#    learning rate moves — which is what made the whole node sweep
#    uninterpretable.
#
#    WHY IT IS WORTH ITS RUNTIME. n_nodes is the isolation variable of this
#    experiment. If the parametrization is wrong, every number in the node
#    column is width tangled with learning-rate mismatch, and four weeks of
#    running produces a result nobody can read. This test is the difference.
#  User intention (Andrew 2026-07-26):
#    "Try to track it down to the math proofs that should direct us to the best
#    result for our situation."
# ============================================================================
from __future__ import annotations

import dataclasses

import numpy as np
import pytest

from spot.config import SpotConfig
from spot import model as M

torch = pytest.importorskip("torch")

WIDTHS = (1, 2, 4, 8)


def _cfg(n, **kw):
    return dataclasses.replace(SpotConfig(), n_nodes=n, batch_size=2,
                               image_size=16, aug_context_canvas_multiplier=2,
                               **kw)


def _activation_sizes(cfg, steps=4):
    """Mean |activation| at each layer after a few real training steps."""
    import torch.nn as nn
    from spot import scene as S
    from spot import train as T
    from spot.balance import FluidBalance

    net = M.build(cfg)
    opt = torch.optim.SGD(M.param_groups(net, cfg), momentum=cfg.momentum)
    bal = FluidBalance(cfg)
    sizes = {}
    hooks = []

    def mk(i):
        def hook(_m, _inp, out):
            sizes.setdefault(i, []).append(float(out.detach().abs().mean()))
        return hook

    convs = [m for m in net.body if isinstance(m, nn.Conv2d)]
    for i, c in enumerate(convs):
        hooks.append(c.register_forward_hook(mk(i)))
    # THE READOUT IS MEASURED AFTER ITS MULTIPLIER, not before. A forward hook
    # on net.head sees the raw conv output, which the 1/fan_in multiplier has
    # not touched yet — so removing the multiplier changed nothing the check
    # could see, and the violation test caught exactly that. What matters is
    # the logit that actually reaches the tanh.

    for st in range(steps):
        xn, zn = T._build_batch(
            cfg, "cube", "octahedron", st * cfg.batch_size, cfg.batch_size)
        x = torch.from_numpy(xn)
        tm = torch.from_numpy(np.stack([S.target_map(z) for z in zn]))
        opt.zero_grad(set_to_none=True)
        with torch.no_grad():
            logit = net.head(net.body(x)) * net.readout_mult
            sizes.setdefault("readout", []).append(float(logit.abs().mean()))
        pm = net.pixel_map(x)
        wp, wn = bal.weights(float((tm > 0).float().mean()))
        w = torch.where(tm > 0, torch.full_like(tm, wp), torch.full_like(tm, wn))
        ((w * (pm - tm) ** 2).mean()).backward()
        opt.step()
        bal.observe(float(pm.std().detach()))
    for h in hooks:
        h.remove()
    return {k: float(np.mean(v)) for k, v in sizes.items()}


def test_widths_are_uniform():
    """RULE 1. The old schedule put ONE channel in layer 1 at every node count
    in the grid, so the node axis never varied the layer where colour
    invariance has to be built."""
    for n in WIDTHS:
        assert M.widths(_cfg(n)) == [n, n, n], M.widths(_cfg(n))


def test_the_input_layer_is_not_parametrized_as_hidden():
    """RULE 2. Its fan_in is the colour channels and never scales."""
    import torch.nn as nn
    net = M.build(_cfg(4))
    convs = [m for m in net.modules() if isinstance(m, nn.Conv2d)]
    roles = [getattr(c, "_spot_role", None) for c in convs]
    assert roles[0] == "input", roles
    assert roles[-1] == "readout", roles
    assert all(r == "hidden" for r in roles[1:-1]), roles


def test_the_sgd_learning_rate_table_not_the_adam_one():
    """RULE 3. For SGD: input ~ m, hidden ~ 1, readout ~ 1/m.

    The Adam column has hidden ~ 1/m and was used here by mistake in the first
    version — a mistake invisible at lr=0.01, because in a few steps at that
    rate nothing moves enough for the coordinate check to see.
    """
    import torch.nn as nn
    for n in WIDTHS:
        cfg = _cfg(n)
        net = M.build(cfg)
        m = n / M.BASE_WIDTH
        # PARAMETER -> RATE, not rate -> parameters. At n=1 the multiplier is
        # 1 so all three roles share one rate, and keying on the rate collapsed
        # them into a single entry that dropped two thirds of the network.
        lr_of = {}
        for g in M.param_groups(net, cfg):
            for prm in g["params"]:
                lr_of[id(prm)] = g["lr"]
        want = {"input": cfg.lr * m, "hidden": cfg.lr, "readout": cfg.lr / m}
        for mod in net.modules():
            if not isinstance(mod, nn.Conv2d):
                continue
            role = getattr(mod, "_spot_role", "hidden")
            got = lr_of.get(id(mod.weight))
            assert got is not None, (n, role, "weight is in no parameter group")
            assert abs(got - want[role]) < 1e-9, (n, role, got, want[role])


def _slope_vs_width(sizes_by_width, key):
    """Slope of log(activation) against log(width).

    THIS IS THE RIGHT SHAPE FOR THE TEST, and the first version was not. A
    max-over-min ratio cannot tell a TREND from a WOBBLE: the readout row came
    out [0.128, 0.518, 0.210, 0.124] — a 4.2x ratio driven entirely by one
    noisy width, with the largest width giving the SMALLEST value. That is not
    growth, and failing on it would have been a false alarm.

    Under standard parametrization activations grow roughly in proportion to
    width, so this slope is near 1. Under muP it is near 0. A slope is what the
    theory actually predicts, so a slope is what gets measured.
    """
    xs = np.log([w for w in WIDTHS])
    ys = np.log([max(sizes_by_width[w][key], 1e-9) for w in WIDTHS])
    return float(np.polyfit(xs, ys, 1)[0])


def _mean_sizes(n, seeds=3):
    """Averaged over inits — one seed on a four-step average is mostly noise."""
    acc = {}
    for s in range(seeds):
        one = _activation_sizes(_cfg(n, seed=SpotConfig().seed + 101 * s))
        for k, v in one.items():
            acc.setdefault(k, []).append(v)
    return {k: float(np.mean(v)) for k, v in acc.items()}


@pytest.mark.slow
def test_coordinate_check_activations_do_not_grow_with_width():
    """THE COORDINATE CHECK. Activation magnitude must not TREND with width —
    that flatness is what keeps the optimal learning rate in place."""
    sizes = {n: _mean_sizes(n) for n in WIDTHS}
    for k in sorted(sizes[WIDTHS[0]], key=str):
        slope = _slope_vs_width(sizes, k)
        assert abs(slope) < 0.5, (
            f"layer {k} activation scales as width^{slope:+.2f} — muP requires "
            f"~0, standard parametrization gives ~1. "
            f"{[round(sizes[n][k], 4) for n in WIDTHS]}")


@pytest.mark.slow
def test_the_coordinate_check_would_catch_a_real_violation():
    """The guard is only worth having if it fails when muP is broken.

    Disabling the readout multiplier reintroduces exactly the defect rule 4
    exists to prevent, and the check must see it.
    """
    import torch
    real_build = M.build

    def broken(cfg):
        # Put the readout back to plain fan-in init — effective std 1/sqrt(n)
        # instead of 1/n, which is the suppression rule 4 exists to impose.
        net = real_build(cfg)
        fan = net.head.in_channels
        with torch.no_grad():
            g = torch.Generator().manual_seed(cfg.seed)
            net.head.weight.normal_(0.0, 1.0 / (fan ** 0.5), generator=g)
        return net

    M.build = broken
    try:
        sizes = {n: _mean_sizes(n) for n in WIDTHS}
        slope = _slope_vs_width(sizes, "readout")
    finally:
        M.build = real_build
    assert slope > 0.5, (
        f"with the readout multiplier removed the check still passed "
        f"(slope {slope:+.2f}) — it cannot detect a broken parametrization")


def test_the_readout_suppression_is_applied_exactly_once():
    """RULE 4. Effective scale must be ~1/fan_in — and applying the init AND a
    separate forward multiplier applies it twice, which is what shipped first
    and read width^-1.04 on the coordinate check.

    AVERAGED OVER SEEDS, because a single model's readout is a handful of
    samples from a normal and its RMS is mostly luck: at n=1 the weight is ONE
    number, and the realised values across widths came out 0.30 / 1.69 / 1.27 /
    0.67 times the target purely from the draw. Estimating the scale needs
    many draws, so this asks about the RULE rather than about one roll of it.
    """
    import torch
    for n in WIDTHS:
        rms = []
        for s in range(30):
            net = M.build(_cfg(n, seed=SpotConfig().seed + 7919 * s))
            w = net.head.weight.detach().flatten()
            rms.append(float((w.pow(2).mean()).sqrt()) * net.readout_mult)
            assert abs(net.readout_mult - 1.0) < 1e-12, (
                "a forward multiplier is back on top of the init")
        fan = M.build(_cfg(n)).head.in_channels
        eff = float(np.mean(rms))
        assert 0.6 / fan < eff < 1.6 / fan, (n, eff, 1.0 / fan)
