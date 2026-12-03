# Path: WARP3/projects/adaptive_layers_by_attention/front_rig/carried.py
#
# Intention (Andrew, 07:48, "still have an inclination of where it came from"):
# what rides with each value is a choice to be measured. "none" gives the value
# only its slot in the row (the control). "beside" puts
# the angle, scale, offset and view next to the value as numbers (Perceiver /
# NaViT way). "bound" multiplies the value by a fixed sign code for its place
# (HRR way), so a later sum still knows which value was where.

from __future__ import annotations

import torch
from torch import nn


class Nothing(nn.Module):
    """Value only, placed by its slot. The control: if beside or bound do not beat it, the carried numbers are not being used."""

    def __init__(self, sampler: nn.Module, channels: int) -> None:
        super().__init__()
        v, rings, spokes = sampler.carried.shape[:3]
        self.width = v * channels * rings * spokes

    def forward(self, values: torch.Tensor, carried: torch.Tensor) -> torch.Tensor:
        return values.flatten(1)


class Beside(nn.Module):
    """Each cell becomes [values..., cos a, sin a, log r, dx, dy, view]."""

    def __init__(self, sampler: nn.Module, channels: int) -> None:
        super().__init__()
        v, rings, spokes, k = sampler.carried.shape
        self.width = v * rings * spokes * (channels + k)

    def forward(self, values: torch.Tensor, carried: torch.Tensor) -> torch.Tensor:
        cells = values.permute(0, 1, 3, 4, 2)  # (B, V, rings, spokes, C)
        where = carried[None].expand(cells.shape[0], -1, -1, -1, -1)
        return torch.cat([cells, where], -1).flatten(1)


class Bound(nn.Module):
    """Each value is multiplied by a fixed +1/-1 code for its (view, ring, spoke, channel)."""

    def __init__(self, sampler: nn.Module, channels: int) -> None:
        super().__init__()
        v, rings, spokes = sampler.carried.shape[:3]
        g = torch.Generator().manual_seed(0)  # the code is a fixed key, not learned
        self.register_buffer("code", torch.randint(0, 2, (v, channels, rings, spokes), generator=g).float() * 2 - 1)
        self.width = v * channels * rings * spokes

    def forward(self, values: torch.Tensor, carried: torch.Tensor) -> torch.Tensor:
        return (values * self.code).flatten(1)


def make_carried(choice: str, sampler: nn.Module, channels: int) -> nn.Module:
    # Intention: one place that turns the operator's word into the part.
    parts = {"none": Nothing, "beside": Beside, "bound": Bound}
    if choice not in parts:
        raise ValueError(f"unknown carried choice {choice!r}; use none, beside or bound")
    return parts[choice](sampler, channels)
