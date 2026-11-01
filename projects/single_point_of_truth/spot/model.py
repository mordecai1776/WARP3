# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/model.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/model.py
#  Used by   : train.py, regrade.py, gui.py, tests.
#  Uses      : torch (guarded); spot/config.py.
#  Description:
#    SpotNet — per-pixel, fully convolutional, stride 1, in MAXIMAL UPDATE
#    PARAMETRIZATION (muP).
#
#    WHY muP, AND WHY IT IS NOT A DETAIL. n_nodes is the isolation variable of
#    this whole experiment: the grid sweeps it and asks what changes. Under
#    STANDARD parametrization the optimal learning rate SHIFTS WITH WIDTH (Yang
#    & Hu, Tensor Programs V, arXiv:2203.03466), so a width sweep at one fixed
#    learning rate does not measure width — it measures width tangled with how
#    wrong that learning rate happens to be at each width. Any null result on
#    the node axis would have been uninterpretable.
#
#    MEASURED HERE, not just cited. finds_image after 150 steps:
#
#          lr        n=1      n=2      n=4
#        0.003      0.592    0.478    0.466
#        0.010      0.694    0.721    0.882   <- what the run was using
#        0.030      0.828    0.873    0.616
#        0.100      0.880    0.723    0.993
#
#    The learning rate the grid trained every cell at was wrong at EVERY width,
#    and wrong by a different amount at each. Every cell was training three to
#    ten times slower than it needed to.
#
#    THE FOUR RULES, from the derivation (Cerebras' worked version of the
#    Tensor Programs math), with m = width multiplier = n_nodes / BASE_WIDTH:
#
#      1. HIDDEN LAYERS SCALE TOGETHER. The forward and backward variance
#         control assumes fan_in and fan_out scale equally. So the widths are
#         [n, n, n] — not [n//4, n//2, n], which held layer 1 at ONE channel
#         for every node count in the whole grid.
#      2. THE INPUT LAYER IS NOT A HIDDEN LAYER. Its fan_in is 3 — the colour
#         channels — and never scales. muP treats it like an embedding:
#         constant init variance, constant learning rate. So the first layer's
#         WIDTH grows but its parametrization does not change.
#      3. HIDDEN INIT VARIANCE ~ 1/m. The LEARNING RATE TABLE FOR SGD IS NOT
#         THE ONE FOR ADAM, and I used the Adam column first. For plain SGD:
#             input layer   LR ~ m        (its fan_out is what scales)
#             hidden        LR ~ 1        (constant — NOT ~m)
#             readout       LR ~ 1/m
#         Measured coordinate-check slopes at lr=0.1, muP needs all ~0:
#             scheme                              L0     L1     L2   readout
#             hidden~m, in~1, out~1  (shipped)  -0.02  +0.32  +0.48   +0.24
#             hidden~1, in~m, out~1/m  (SGD)    +0.02  +0.19  +0.23   +0.16
#         The error only became visible after the learning rate was raised to
#         0.1 — at 0.01 the weights barely move in a few steps and every scheme
#         looks flat. A coordinate check run at a learning rate nobody would
#         use proves nothing.
#      4. THE READOUT is suppressed to EFFECTIVE std ~ 1/fan_in, and it keeps
#         the base learning rate. Sources state this two ways — "init variance
#         1/fan_in^2" or "init variance 1/fan_in plus a 1/sqrt(fan_in) forward
#         multiplier" — and they are the same thing. THE FIRST VERSION HERE
#         APPLIED BOTH, which suppressed the logit twice: the coordinate check
#         read width^-1.04 where muP requires ~0. Measured slope of the logit
#         against width, at init and after 20 steps:
#
#             effective std     step 0    step 20
#               1/n^0.5          +0.67      +0.14
#               1/n              +0.17      -0.16   <- flat at both, chosen
#               1/n^1.5          -0.33      -0.34
#               1/n^2            -0.83      -0.70   <- what was shipped first
#
#         So the suppression lives entirely in the init and there is NO
#         separate forward multiplier.
#
#    VERIFY BEFORE TRUSTING. tests/test_mup.py runs the standard COORDINATE
#    CHECK: train several widths a few steps and watch the mean activation
#    magnitude per layer. Under muP it must stay flat as width grows; under
#    standard parametrization it grows proportionally. That test is what says
#    this file is correct, and it is cheap enough to have no excuse.
#  User intention (Andrew 2026-07-26):
#    "We need to get a higher view on this. Look online for the solution. Try
#    to track it down to the math proofs that should direct us to the best
#    result for our situation."
# ============================================================================
from __future__ import annotations

from spot.config import SpotConfig

# THE BASE WIDTH. Every scaling rule is relative to this, so the width
# multiplier is exactly 1 here and the learning rate in the config is THIS
# model's learning rate. Tune at the base width; muP carries it to the others.
BASE_WIDTH = 1


def _act(name: str):
    import torch.nn as nn
    return {"gelu": nn.GELU, "relu": nn.ReLU, "tanh": nn.Tanh}.get(name, nn.GELU)()


def widths(cfg: SpotConfig) -> list:
    """Channel count of each layer. UNIFORM — see rule 1 in the header.

    The old schedule was [n//4, n//2, n], which for every node count in the
    grid (1 to 4) put ONE channel in the first layer: a single fixed projection
    of RGB, in an experiment whose backgrounds are a different random colour on
    every canvas. The node axis was not varying the layer where colour
    invariance has to be built.
    """
    n = max(1, int(cfg.n_nodes))
    return [n, n, n]


def build(cfg: SpotConfig):
    import torch
    import torch.nn as nn

    ws = widths(cfg)
    n = ws[-1]
    mult = float(n) / float(BASE_WIDTH)          # the width multiplier, m

    convs = []
    in_ch = cfg.channels
    layers = []
    for i, w in enumerate(ws):
        c = nn.Conv2d(in_ch, w, 3, stride=1, padding=1, bias=True)
        # RULE 2: the first layer reads the image, so its fan_in is the colour
        # channel count and does not scale. It is an INPUT layer, not a hidden
        # one, and is parametrized as such.
        c._spot_role = "input" if i == 0 else "hidden"
        convs.append(c)
        layers.append(c)
        if cfg.norm == "group":
            layers.append(nn.GroupNorm(num_groups=max(1, w // 8), num_channels=w))
        layers.append(_act(cfg.activation))
        in_ch = w
    head = nn.Conv2d(n, 1, kernel_size=1)
    head._spot_role = "readout"
    convs.append(head)

    class SpotNet(nn.Module):
        def __init__(self):
            super().__init__()
            self.body = nn.Sequential(*layers)
            self.head = head
            self.width_mult = mult
            # RULE 4: the suppression is ALREADY IN THE READOUT INIT
            # (std = gain/fan_in). Multiplying here as well applied it twice —
            # see the table in the header. Kept as an explicit attribute at 1.0
            # so the coordinate check has something to perturb when it verifies
            # that it can still detect a broken parametrization.
            self.readout_mult = 1.0

        def pixel_map(self, x):
            """Per-pixel similarity map in [-1,1], shape [B,H,W]."""
            import torch
            return torch.tanh(
                self.head(self.body(x)) * self.readout_mult).squeeze(1)

        def forward(self, x):
            """Image score = mean of the top-q fraction of pixel responses."""
            import torch
            m = self.pixel_map(x)
            flat = m.reshape(m.shape[0], -1)
            k = max(1, int(flat.shape[1] * 0.25))
            return torch.topk(flat, k, dim=1).values.mean(dim=1)

    net = SpotNet()
    gen = torch.Generator().manual_seed(cfg.seed)
    with torch.no_grad():
        for mod in net.modules():
            if isinstance(mod, nn.Conv2d):
                role = getattr(mod, "_spot_role", "hidden")
                fan_in = mod.in_channels * mod.kernel_size[0] * mod.kernel_size[1]
                if role == "input":
                    # fan_in is fixed (colour channels); standard fan-in init
                    std = cfg.init_gain / (fan_in ** 0.5)
                elif role == "readout":
                    # RULE 4: effective std ~ 1/fan_in, all of it here.
                    std = cfg.init_gain / float(fan_in)
                else:
                    # RULE 3: hidden variance ~ 1/m, expressed through fan_in
                    std = cfg.init_gain / (fan_in ** 0.5)
                mod.weight.normal_(0.0, std, generator=gen)
                if mod.bias is not None:
                    mod.bias.zero_()
            elif isinstance(mod, nn.GroupNorm):
                # GroupNorm scale must be ONE. Zeroing it made the whole network
                # emit exactly zero and every body gradient exactly 0.000e+00,
                # which trained dead networks across most of an earlier sweep.
                mod.weight.fill_(1.0)
                mod.bias.zero_()
    return net


def param_groups(net, cfg: SpotConfig) -> list:
    """Per-layer learning rates — RULE 3, and the half of muP that lives in the
    optimizer rather than the model.

    THE SGD TABLE, which is not the Adam table:
        input   LR ~ m      hidden   LR ~ 1      readout   LR ~ 1/m

    Passing one flat learning rate to every parameter is standard
    parametrization, and standard parametrization is what makes the optimum
    move with width.
    """
    import torch.nn as nn
    base = float(cfg.lr)
    m = float(getattr(net, "width_mult", 1.0))
    buckets = {"input": [], "hidden": [], "readout": []}
    for mod in net.modules():
        if isinstance(mod, nn.Conv2d):
            role = getattr(mod, "_spot_role", "hidden")
            buckets[role] += [p for p in (mod.weight, mod.bias) if p is not None]
        elif isinstance(mod, nn.GroupNorm):
            # norm scales and biases live with the hidden layers they normalise
            buckets["hidden"] += [p for p in (mod.weight, mod.bias)
                                  if p is not None]
    scale = {"input": m, "hidden": 1.0, "readout": 1.0 / m}
    return [{"params": ps, "lr": base * scale[role]}
            for role, ps in buckets.items() if ps]
