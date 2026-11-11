# Path: WARP2/projects/adaptive_layers_by_attention/front_rig/fronts.py
#
# Intention: the two fronts under test share one head and one training loop, so
# the only difference measured is the front. CircleFront is Andrew's design made
# of the chosen parts; StemFront is the conv stem the holographic project measured
# at 85.1% on CIFAR-10 (the standard to equal or beat).

from __future__ import annotations

import torch
from torch import nn
from torch.nn import functional as F

from adaptive_layers.model import ResidualFeatureExtractor

from .carried import make_carried
from .centre import make_centre
from .circles import CircleSampler, Flower, Views
from .polar_head import PolarHead
from .reading import make_reading


class Head(nn.Module):
    """Two layers from the front's vector to the classes. The same for every front."""

    def __init__(self, width_in: int, hidden: int, classes: int) -> None:
        super().__init__()
        self.net = nn.Sequential(nn.LayerNorm(width_in), nn.Linear(width_in, hidden), nn.GELU(),
                                 nn.Linear(hidden, hidden), nn.GELU(), nn.Linear(hidden, classes))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x)


class CircleFront(nn.Module):
    """Centre -> circles -> what each value carries -> how the views are read -> head.

    Intention: every stage is the operator's choice by name, so a run's record says
    exactly which design was measured.
    """

    def __init__(self, choices: dict, channels: int, classes: int) -> None:
        super().__init__()
        self.choices = dict(choices)
        flower = Flower(choices["rings"], choices["spokes"], choices["ratio"], choices["overlap"], choices["disc_points"],
                        choices.get("spacing", "geometric"))
        self.sampler = CircleSampler(flower, Views(choices.get("views", "eight")))
        self.centre = make_centre(choices["centre"], channels, choices["centre_width"], choices["centre_look"])
        if choices["reading"] == "polar":
            # the grid reader: ring x spoke convolution, views as channels (BUILD_LOG 1367)
            self.reading = None
            self.head = PolarHead(len(self.sampler.views), channels, choices["polar_widths"], classes)
        else:
            carried = make_carried(choices["carried"], self.sampler, channels)
            self.reading = make_reading(choices["reading"], self.sampler, carried, channels)
            self.head = Head(self.reading.width, choices["hidden"], classes)

    def forward(self, pictures: torch.Tensor) -> torch.Tensor:
        centre = self.centre(pictures)
        values = self.sampler(pictures, centre)
        if self.reading is None:
            return self.head(values)
        return self.head(self.reading(values, self.sampler.carried))


class StemFront(nn.Module):
    """The conv stem (resize to its size, residual stages, pool) and the same head.

    Intention: the standard. It must see the picture at one fixed size, which is
    the thing the circle front does not need; the any-size runs show that cost.
    """

    def __init__(self, choices: dict, channels: int, classes: int) -> None:
        super().__init__()
        self.choices = dict(choices)
        self.size = choices["stem_size"]
        self.features = ResidualFeatureExtractor(choices["stem_widths"], choices["stem_blocks"], 0.0)
        self.head = Head(self.features.output_dim, choices["hidden"], classes)

    def forward(self, pictures: torch.Tensor) -> torch.Tensor:
        if pictures.shape[-1] != self.size or pictures.shape[-2] != self.size:
            pictures = F.interpolate(pictures, size=(self.size, self.size), mode="bilinear", align_corners=False)
        return self.head(self.features(pictures))


def make_front(choices: dict, channels: int, classes: int) -> nn.Module:
    # Intention: one place that turns the operator's word into the front.
    if choices["front"] == "circles":
        return CircleFront(choices, channels, classes)
    if choices["front"] == "stem":
        return StemFront(choices, channels, classes)
    raise ValueError(f"unknown front {choices['front']!r}; use circles or stem")
