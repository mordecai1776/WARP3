# Path: WARP2/projects/adaptive_layers_by_attention/front_rig/reading.py
#
# Intention (Andrew, 07:48, "looks the same in every angle from whom this is
# pointed, but ... enough internal knowledge over those 8 images that you got one
# equal out to a deeper view"): how the eight views are read is a choice.
# "stacked" lays the eight views side by side with what each value carries.
# "harmonic" reads each ring as a series around the angle, so a turn of the
# picture is a phase: the sizes of the series are the same from every angle,
# and the phase differences between views are the "deeper view" the eight give.

from __future__ import annotations

import torch
from torch import nn


class Stacked(nn.Module):
    """The eight views side by side, each value with what it carries."""

    def __init__(self, carried: nn.Module) -> None:
        super().__init__()
        self.carried = carried
        self.width = carried.width

    def forward(self, values: torch.Tensor, where: torch.Tensor) -> torch.Tensor:
        return self.carried(values, where)


class Harmonic(nn.Module):
    """Series around the angle per ring: sizes (same from every angle) + phases between views."""

    def __init__(self, sampler: nn.Module, channels: int) -> None:
        super().__init__()
        v, rings, spokes = sampler.carried.shape[:3]
        terms = spokes // 2 + 1
        # sizes for every view, then cos/sin of each view's phase against the first view
        self.width = v * channels * rings * terms + (v - 1) * channels * rings * terms * 2

    def forward(self, values: torch.Tensor, where: torch.Tensor) -> torch.Tensor:
        series = torch.fft.rfft(values, dim=-1)  # (B, V, C, rings, terms)
        sizes = series.abs()
        phase = torch.angle(series)
        against_first = phase[:, 1:] - phase[:, :1]
        return torch.cat([sizes.flatten(1), torch.cos(against_first).flatten(1), torch.sin(against_first).flatten(1)], 1)


def make_reading(choice: str, sampler: nn.Module, carried: nn.Module, channels: int) -> nn.Module:
    # Intention: one place that turns the operator's word into the part.
    if choice == "stacked":
        return Stacked(carried)
    if choice == "harmonic":
        return Harmonic(sampler, channels)
    raise ValueError(f"unknown reading choice {choice!r}; use stacked or harmonic")
