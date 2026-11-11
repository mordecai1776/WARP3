# Path: WARP2/projects/adaptive_layers_by_attention/front_rig/grids.py
#
# Intention (Andrew, 16:36, "combinations of all of these ... what works and what
# doesn't, in what circumstance"): every front here reads a GRID - the pixel grid,
# or the circles' ring x spoke grid (which wraps around the angle). So a sampler
# turns the picture into a grid, and every fixed front and reader after it works on
# any grid, wrapping or not. That is what lets the pieces be combined freely.

from __future__ import annotations

import torch
from torch import nn

from .centre import make_centre
from .circles import CircleSampler, Flower, Views


class Grid:
    """A grid of values and whether its last axis wraps around.

    Intention: one shape for pixels and circles so the parts after them do not care.
    """

    def __init__(self, values: torch.Tensor, wraps: bool) -> None:
        self.values, self.wraps = values, wraps  # (B, C, H, W)


class PixelGrid(nn.Module):
    """The picture as it is. Channels 3, no wrap."""

    def __init__(self, channels: int) -> None:
        super().__init__()
        self.channels, self.wraps = channels, False

    def forward(self, pictures: torch.Tensor) -> Grid:
        return Grid(pictures, False)


class CircleGrid(nn.Module):
    """The circles' area averages as a ring x spoke grid, views folded into channels. Wraps on spokes.

    Intention: the even flower with the grid reader was the circles' best (section 9);
    this is that sampler, with the centre fixed in the middle unless asked otherwise.
    """

    def __init__(self, channels: int, rings: int, spokes: int, spacing: str, views: str, overlap: float, disc_points: int,
                 centre: str = "fixed", centre_width: int = 16, centre_look: int = 16) -> None:
        super().__init__()
        self.sampler = CircleSampler(Flower(rings, spokes, 1.5, overlap, disc_points, spacing), Views(views))
        self.centre = make_centre(centre, channels, centre_width, centre_look)
        self.channels, self.wraps = channels * len(self.sampler.views), True

    def forward(self, pictures: torch.Tensor) -> Grid:
        values = self.sampler(pictures, self.centre(pictures))  # (B, V, C, rings, spokes)
        b, v, c, r, s = values.shape
        return Grid(values.reshape(b, v * c, r, s), True)


def make_grid(choice: str, channels: int, choices: dict) -> nn.Module:
    # Intention: one place that turns the operator's word into the sampler.
    if choice == "pixels":
        return PixelGrid(channels)
    if choice == "circles":
        return CircleGrid(channels, choices["rings"], choices["spokes"], choices["spacing"], choices["views"],
                          choices["overlap"], choices["disc_points"], choices.get("centre", "fixed"),
                          choices.get("centre_width", 16), choices.get("centre_look", 16))
    raise ValueError(f"unknown grid {choice!r}; use pixels or circles")
