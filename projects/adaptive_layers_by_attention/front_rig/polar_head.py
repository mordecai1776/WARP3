# Path: WARP2/projects/adaptive_layers_by_attention/front_rig/polar_head.py
#
# Intention (BUILD_LOG 1367): the first pass read the circles with a plain two-layer
# head while the stem had convolution over its pixel grid - conv against no conv,
# apples to oranges. This head gives the circles the same kind of reader: small
# convolutions over the (ring, spoke) grid, wrapping around the angle so the last
# spoke is next to the first (a turn of the picture is a slide along this axis),
# with the eight views as channels. It is the Polar Transformer idea with the
# circles doing the log-polar read.

from __future__ import annotations

import torch
from torch import nn
from torch.nn import functional as F


class RingSpokeConv(nn.Module):
    """One conv over (ring, spoke) that wraps around the spoke axis."""

    def __init__(self, width_in: int, width_out: int) -> None:
        super().__init__()
        self.conv = nn.Conv2d(width_in, width_out, 3, padding=0, bias=False)
        self.norm = nn.BatchNorm2d(width_out)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        # pad the angle axis by wrapping, the ring axis by its edge value
        x = F.pad(x, (1, 1, 0, 0), mode="circular")
        x = F.pad(x, (0, 0, 1, 1), mode="replicate")
        return F.relu(self.norm(self.conv(x)))


class PolarHead(nn.Module):
    """Views and colours as channels, convs over rings x spokes, pooled, then the classes.

    Intention: the same shape of reader the stem has, placed on the circles'
    grid instead of the pixel grid, so what is measured is the sampling, not
    the head. The carried numbers are not needed here: ring and spoke are the
    grid's own axes.
    """

    def __init__(self, views: int, channels: int, widths: list[int], classes: int) -> None:
        super().__init__()
        layers, width_in = [], views * channels
        for width in widths:
            layers += [RingSpokeConv(width_in, width), RingSpokeConv(width, width)]
            width_in = width
        self.body = nn.Sequential(*layers)
        self.out = nn.Linear(width_in, classes)

    def forward(self, values: torch.Tensor) -> torch.Tensor:
        b, v, c, rings, spokes = values.shape
        x = self.body(values.reshape(b, v * c, rings, spokes))
        return self.out(x.mean((2, 3)))
