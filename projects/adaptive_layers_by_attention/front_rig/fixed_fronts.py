# Path: WARP2/projects/adaptive_layers_by_attention/front_rig/fixed_fronts.py
#
# Intention (section 10 of the input knowledge): the fronts with a mathematical basis
# that need no training - a wavelet scattering layer (fixed Morlet bank, modulus,
# average), and a fixed random bank (what the Eye's random map is in spirit) - as
# pieces that sit between the grid and the reader, so each can be measured with
# every sampler and every reader. "none" is the control.

from __future__ import annotations

import math

import torch
from torch import nn
from torch.nn import functional as F


def pad_grid(x: torch.Tensor, pad: int, wraps: bool) -> torch.Tensor:
    # Intention: the same padding rule everywhere - wrap the angle axis when the grid wraps, else edge values.
    if wraps:
        x = F.pad(x, (pad, pad, 0, 0), mode="circular")
        return F.pad(x, (0, 0, pad, pad), mode="replicate")
    return F.pad(x, (pad, pad, pad, pad), mode="replicate")


class NoFront(nn.Module):
    """Passes the grid through. The control."""

    def __init__(self, channels: int) -> None:
        super().__init__()
        self.channels, self.shrink = channels, 1

    def forward(self, x: torch.Tensor, wraps: bool) -> torch.Tensor:
        return x


class Scattering(nn.Module):
    """First-order wavelet scattering: fixed Morlet filters at scales and angles, modulus, local average.

    Intention: Mallat's front - provably steady under small deformations, no training,
    the one the field found wins when data is short. Built here in a few lines
    (first order only), not imported, so every number is from this code.
    """

    def __init__(self, channels: int, scales: int, angles: int, size: int) -> None:
        super().__init__()
        bank = []
        for j in range(scales):
            sigma = 0.8 * (2 ** j)
            for a in range(angles):
                bank.append(self._morlet(size, sigma, math.pi * a / angles))
        self.register_buffer("bank", torch.stack(bank)[:, None])  # (J*L, 1, k, k) complex
        self.in_channels, self.scales = channels, scales
        self.shrink = 2 ** (scales - 1)
        self.channels = channels * (1 + scales * angles)
        self.size = size

    @staticmethod
    def _morlet(size: int, sigma: float, theta: float) -> torch.Tensor:
        r = torch.arange(size) - size // 2
        y, x = torch.meshgrid(r, r, indexing="ij")
        xr = x * math.cos(theta) + y * math.sin(theta)
        gauss = torch.exp(-(x ** 2 + y ** 2) / (2 * sigma ** 2))
        wave = torch.exp(1j * (3.0 / sigma) * xr)
        morlet = gauss * (wave - wave.real.mean() / gauss.mean())  # zero mean
        return (morlet / morlet.abs().sum()).to(torch.complex64)

    def forward(self, x: torch.Tensor, wraps: bool) -> torch.Tensor:
        b, c, h, w = x.shape
        flat = x.reshape(b * c, 1, h, w)
        padded = pad_grid(flat, self.size // 2, wraps)
        real = F.conv2d(padded, self.bank.real)
        imag = F.conv2d(padded, self.bank.imag)
        modulus = torch.sqrt(real ** 2 + imag ** 2 + 1e-8)
        out = torch.cat([flat, modulus], 1)  # order 0 and order 1
        out = F.avg_pool2d(out, self.shrink, ceil_mode=True) if self.shrink > 1 else out
        return out.reshape(b, -1, out.shape[-2], out.shape[-1])


class RandomBank(nn.Module):
    """A fixed random filter bank, never trained, then a rectifier.

    Intention: the Eye's random map, as a front to measure. The field's number (76%
    on CIFAR-10 from random depthwise filters + a linear readout) says a random front
    carries a lot when it is wide; this is where we find out what ours carries.
    """

    def __init__(self, channels: int, width: int, size: int) -> None:
        super().__init__()
        g = torch.Generator().manual_seed(0)
        self.register_buffer("bank", torch.randn(width, channels, size, size, generator=g) / math.sqrt(channels * size * size))
        self.channels, self.shrink, self.size = width, 1, size

    def forward(self, x: torch.Tensor, wraps: bool) -> torch.Tensor:
        return F.relu(F.conv2d(pad_grid(x, self.size // 2, wraps), self.bank))


def make_fixed(choice: str, channels: int, choices: dict) -> nn.Module:
    # Intention: one place that turns the operator's word into the front.
    if choice == "none":
        return NoFront(channels)
    if choice == "scattering":
        return Scattering(channels, choices["scat_scales"], choices["scat_angles"], choices["scat_size"])
    if choice == "random":
        return RandomBank(channels, choices["random_width"], choices["random_size"])
    raise ValueError(f"unknown fixed front {choice!r}; use none, scattering or random")
