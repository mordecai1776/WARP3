# Path: WARP2/projects/adaptive_layers_by_attention/front_rig/centre.py
#
# Intention (Andrew, 07:49, "that centralized point is the best inclination that
# you have ... if you don't have that, then you can't really extrapolate"): the
# centre is a choice to be measured. Fixed = the middle of the picture. Predicted =
# a small net says where the centre is (the Polar Transformer way), learned end to
# end through the sampler.

from __future__ import annotations

import torch
from torch import nn
from torch.nn import functional as F


class FixedCentre(nn.Module):
    """The middle of the picture, always.

    Intention: the control. If a predicted centre does not beat this, the
    prediction is not earning its keep.
    """

    def forward(self, pictures: torch.Tensor) -> torch.Tensor:
        return pictures.new_zeros(pictures.shape[0], 2)


class PredictedCentre(nn.Module):
    """A small conv net reads a shrunk copy and says where the centre is (-1..1).

    Intention: the net picks the point everything is measured from; the sampler's
    bilinear reads carry the gradient back, so a better centre is a lower loss.
    The shrink makes it the same cost at any picture size.
    """

    def __init__(self, channels: int, width: int, look: int) -> None:
        super().__init__()
        self.look = look
        self.net = nn.Sequential(
            nn.Conv2d(channels, width, 3, padding=1), nn.ReLU(),
            nn.Conv2d(width, width, 3, stride=2, padding=1), nn.ReLU(),
            nn.AdaptiveAvgPool2d(1), nn.Flatten(), nn.Linear(width, 2),
        )
        nn.init.zeros_(self.net[-1].weight)  # starts at the middle, moves when it pays
        nn.init.zeros_(self.net[-1].bias)

    def forward(self, pictures: torch.Tensor) -> torch.Tensor:
        small = F.interpolate(pictures, size=(self.look, self.look), mode="bilinear", align_corners=False)
        return torch.tanh(self.net(small))


def make_centre(choice: str, channels: int, width: int, look: int) -> nn.Module:
    # Intention: one place that turns the operator's word into the part.
    if choice == "fixed":
        return FixedCentre()
    if choice == "predicted":
        return PredictedCentre(channels, width, look)
    raise ValueError(f"unknown centre choice {choice!r}; use fixed or predicted")
