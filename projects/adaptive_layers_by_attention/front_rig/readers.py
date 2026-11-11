# Path: WARP2/projects/adaptive_layers_by_attention/front_rig/readers.py
#
# Intention (section 10): the learned readers, each on any grid (wrapping or not):
# "conv" - the plain convolutional reader (the stem's kind); "rotated" - the first
# layer applied in four turned copies with the strongest kept, so a quarter turn of
# the input is known in advance rather than learned (a small steerable step, built
# here, not the full E(2) machinery); "flex" - continuous kernels: each kernel is a
# small function of position, sized as a share of the grid, so it re-samples itself
# at any grid size (the FlexConv idea, built here in its simplest form).

from __future__ import annotations

import math

import torch
from torch import nn
from torch.nn import functional as F

from .fixed_fronts import pad_grid


class GridConv(nn.Module):
    """One 3x3 conv on a grid that may wrap, with norm and rectifier."""

    def __init__(self, width_in: int, width_out: int) -> None:
        super().__init__()
        self.conv = nn.Conv2d(width_in, width_out, 3, bias=False)
        self.norm = nn.BatchNorm2d(width_out)

    def forward(self, x: torch.Tensor, wraps: bool) -> torch.Tensor:
        return F.relu(self.norm(self.conv(pad_grid(x, 1, wraps))))


class RotatedConv(nn.Module):
    """The first conv in four quarter-turned copies; the strongest answer is kept.

    Intention: a turn of the picture then changes which copy fires, not what the
    layer says - symmetry known in advance. (The kernel turns; on a wrapping grid a
    turn of the picture is a slide, so there the plain conv already has it.)
    """

    def __init__(self, width_in: int, width_out: int) -> None:
        super().__init__()
        self.conv = nn.Conv2d(width_in, width_out, 3, bias=False)
        self.norm = nn.BatchNorm2d(width_out)

    def forward(self, x: torch.Tensor, wraps: bool) -> torch.Tensor:
        padded = pad_grid(x, 1, wraps)
        answers = [F.conv2d(padded, torch.rot90(self.conv.weight, k, dims=(2, 3))) for k in range(4)]
        return F.relu(self.norm(torch.stack(answers).amax(0)))


class FlexConv(nn.Module):
    """A conv whose kernel is a function of position, sized as a share of the grid.

    Intention: the kernel is the same function at every grid size, so a net trained
    at 16 reads 32 with the same kernel re-sampled - resolution-free by construction.
    The function is a small learned basis (a few shapes over position) mixed per
    channel pair, so the parameter count stays near the plain conv's. A Gaussian
    mask keeps the kernel local; its width is learned.
    """

    def __init__(self, width_in: int, width_out: int, share: float, hidden: int, basis: int) -> None:
        super().__init__()
        self.width_in, self.width_out, self.share = width_in, width_out, share
        self.shapes = nn.Sequential(nn.Linear(2, hidden), nn.GELU(), nn.Linear(hidden, hidden), nn.GELU(), nn.Linear(hidden, basis))
        self.mix = nn.Parameter(torch.randn(width_out, width_in, basis) / math.sqrt(width_in * basis))
        self.log_sigma = nn.Parameter(torch.tensor(math.log(0.5)))
        self.norm = nn.BatchNorm2d(width_out)

    def kernel(self, size: int, device: torch.device) -> torch.Tensor:
        r = torch.linspace(-1, 1, size, device=device)
        y, x = torch.meshgrid(r, r, indexing="ij")
        shapes = self.shapes(torch.stack([x, y], -1).reshape(-1, 2))  # (size*size, basis)
        mask = torch.exp(-(x ** 2 + y ** 2) / (2 * torch.exp(self.log_sigma) ** 2)).reshape(-1, 1)
        k = torch.einsum("pb,oib->oip", shapes * mask, self.mix)
        return k.reshape(self.width_out, self.width_in, size, size) / size

    def forward(self, x: torch.Tensor, wraps: bool) -> torch.Tensor:
        size = max(3, int(round(self.share * min(x.shape[-2:]))) | 1)  # odd, at least 3
        k = self.kernel(size, x.device)
        return F.relu(self.norm(F.conv2d(pad_grid(x, size // 2, wraps), k)))


class Reader(nn.Module):
    """Stages of two layers each, halving the grid between stages, pooled, then the classes.

    Intention: the same body for every reader kind, so the kind is the only difference.
    """

    def __init__(self, kind: str, channels: int, widths: list[int], classes: int, flex_share: float, flex_hidden: int, flex_basis: int) -> None:
        super().__init__()
        self.layers = nn.ModuleList()
        width_in = channels
        for stage, width in enumerate(widths):
            for layer in range(2):
                first = stage == 0 and layer == 0
                if kind == "flex":
                    self.layers.append(FlexConv(width_in, width, flex_share, flex_hidden, flex_basis))
                elif kind == "rotated" and first:
                    self.layers.append(RotatedConv(width_in, width))
                elif kind in ("conv", "rotated"):
                    self.layers.append(GridConv(width_in, width))
                else:
                    raise ValueError(f"unknown reader {kind!r}; use conv, rotated or flex")
                width_in = width
        self.stages = len(widths)
        self.out = nn.Linear(width_in, classes)

    def features(self, x: torch.Tensor, wraps: bool) -> torch.Tensor:
        # Intention: the pooled vector before the classes, so two readers can be joined.
        for i, layer in enumerate(self.layers):
            x = layer(x, wraps)
            if i % 2 == 1 and i // 2 < self.stages - 1 and min(x.shape[-2:]) > 2:
                x = F.avg_pool2d(x, 2, ceil_mode=True)
        return x.mean((2, 3))

    def forward(self, x: torch.Tensor, wraps: bool) -> torch.Tensor:
        return self.out(self.features(x, wraps))
