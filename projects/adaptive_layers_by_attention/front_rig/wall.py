# Path: WARP2/projects/adaptive_layers_by_attention/front_rig/wall.py
#
# Intention (Andrew, 16:36, "throw everything at the wall and see what sticks"): a
# front is a grid (pixels or circles), a fixed front (none, scattering, random) and
# a reader (conv, rotated, flex), any with any. The circumstances it is scored
# under are here too: the trained size, smaller and bigger pictures, a quarter turn,
# a small turn, and a shift - so every combination gets the same questions.

from __future__ import annotations

import math

import torch
from torch import nn
from torch.nn import functional as F

from .fixed_fronts import make_fixed
from .grids import make_grid
from .readers import Reader


class WallFront(nn.Module):
    """grid -> fixed front -> reader, each by name."""

    def __init__(self, choices: dict, channels: int, classes: int) -> None:
        super().__init__()
        self.choices = dict(choices)
        self.grid = make_grid(choices["grid"], channels, choices)
        self.fixed = make_fixed(choices["fixed"], self.grid.channels, choices)
        self.reader = Reader(choices["reader"], self.fixed.channels, choices["widths"], classes,
                             choices["flex_share"], choices["flex_hidden"], choices["flex_basis"])

    def forward(self, pictures: torch.Tensor) -> torch.Tensor:
        grid = self.grid(pictures)
        return self.reader(self.fixed(grid.values, grid.wraps), grid.wraps)


class TwoReads(nn.Module):
    """The pixel grid and the circles read side by side, joined before the classes.

    Intention (Andrew, 00:18, "get the best we have in the places they need to be"):
    the wall showed the two reads fail in opposite places - pixels break on turns and
    bigger pictures, circles break on shifts. Here each keeps its own reader and the
    classes are read from both vectors at once, so the net can lean on whichever read
    holds under the circumstance. The circles' centre is a choice (fixed or found).
    Any fixed front applies to both grids.
    """

    def __init__(self, choices: dict, channels: int, classes: int) -> None:
        super().__init__()
        self.choices = dict(choices)
        self.pixels = make_grid("pixels", channels, choices)
        self.circles = make_grid("circles", channels, choices)
        self.pixel_fixed = make_fixed(choices["fixed"], self.pixels.channels, choices)
        self.circle_fixed = make_fixed(choices["fixed"], self.circles.channels, choices)
        widths = choices["widths"]
        self.pixel_reader = Reader(choices["reader"], self.pixel_fixed.channels, widths, classes,
                                   choices["flex_share"], choices["flex_hidden"], choices["flex_basis"])
        self.circle_reader = Reader(choices["reader"], self.circle_fixed.channels, widths, classes,
                                    choices["flex_share"], choices["flex_hidden"], choices["flex_basis"])
        self.join = choices.get("join", "concat")
        self.out = nn.Linear(2 * widths[-1], classes)
        self.side_losses = []

    def forward(self, pictures: torch.Tensor) -> torch.Tensor:
        p, c = self.pixels(pictures), self.circles(pictures)
        a = self.pixel_reader.features(self.pixel_fixed(p.values, p.wraps), p.wraps)
        b = self.circle_reader.features(self.circle_fixed(c.values, c.wraps), c.wraps)
        if self.join == "concat":
            return self.out(torch.cat([a, b], 1))
        if self.join == "gated":
            # Intention (BUILD_LOG 1372): the plain join leaned on the pixel read and lost the circles'
            # steadiness. Here each read answers on its own, and the answers are mixed by how sure each
            # read is of itself, so a read that is lost under a turn weighs less. Each read also keeps
            # its own loss, so the circles' answer stays as good as the circles alone.
            pa, pb = self.pixel_reader.out(a), self.circle_reader.out(b)
            self.side_losses = [pa, pb]
            sure_a = F.softmax(pa, 1).amax(1, keepdim=True)
            sure_b = F.softmax(pb, 1).amax(1, keepdim=True)
            wa = sure_a / (sure_a + sure_b)
            return wa * F.log_softmax(pa, 1) + (1 - wa) * F.log_softmax(pb, 1)
        raise ValueError(f"unknown join {self.join!r}; use concat or gated")


def make_wall_front(choices: dict, channels: int, classes: int) -> nn.Module:
    # Intention: one place that turns the operator's word into the front; "both" is the two reads.
    if choices["grid"] == "both":
        return TwoReads(choices, channels, classes)
    return WallFront(choices, channels, classes)


class Conditions:
    """The circumstances a front is scored under, each a change to the test pictures.

    Intention: the field reports its fronts under turns, zooms and shifts, and so must
    we, with the same pictures for every combination. Names are what the record says.
    """

    def __init__(self, trained_size: int, sizes: list[int], small_turn_degrees: float, shift_share: float) -> None:
        self.trained_size, self.sizes = trained_size, sizes
        self.small_turn, self.shift_share = small_turn_degrees, shift_share

    def names(self) -> list[str]:
        return [f"size{s}" for s in self.sizes] + ["quarter_turn", f"turn{int(self.small_turn)}", "shift"]

    def apply(self, name: str, pictures: torch.Tensor) -> torch.Tensor:
        if name.startswith("size"):
            size = int(name[4:])
            if size == pictures.shape[-1]:
                return pictures
            return F.interpolate(pictures, size=(size, size), mode="bilinear", align_corners=False)
        if name == "quarter_turn":
            return torch.rot90(pictures, 1, dims=(-2, -1))
        if name.startswith("turn"):
            return self._turn(pictures, math.radians(float(name[4:])))
        if name == "shift":
            step = int(round(self.shift_share * pictures.shape[-1]))
            return torch.roll(pictures, shifts=(step, step), dims=(-2, -1))
        raise ValueError(f"unknown condition {name!r}")

    @staticmethod
    def _turn(pictures: torch.Tensor, angle: float) -> torch.Tensor:
        c, s = math.cos(angle), math.sin(angle)
        theta = pictures.new_tensor([[c, -s, 0.0], [s, c, 0.0]]).expand(pictures.shape[0], -1, -1)
        grid = F.affine_grid(theta, list(pictures.shape), align_corners=False)
        return F.grid_sample(pictures, grid, mode="bilinear", padding_mode="border", align_corners=False)
