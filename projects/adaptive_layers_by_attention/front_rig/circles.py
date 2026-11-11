# Path: WARP2/projects/adaptive_layers_by_attention/front_rig/circles.py
#
# Intention (Andrew, 07:49, "the average of Z circles ... overlapping ... angled from
# a centralized point"): the picture is read as the area averages of circles laid
# around a centre - rings at a run of scales outward, spokes at angles, and eight
# views whose spoke angles are offset by thirds, then fifths, of a spoke step.
# The sampler works in picture-free coordinates (-1..1), so a picture of any size
# goes in and the same cells come out; that is the "any scale in".

from __future__ import annotations

import math

import torch
from torch import nn
from torch.nn import functional as F


class Views:
    """The eight angle offsets: thirds of a spoke step, then fifths (3 + 5 = 8).

    Intention: Andrew's "offset by the angles of 3, then 5". Each view is the same
    flower turned by a fraction of one spoke step, so together the eight views see
    between the spokes of any one of them.
    """

    def __init__(self, choice: str = "eight") -> None:
        # Intention: "eight" is Andrew's set; "one" is the control that says whether the eight earn their keep.
        if choice == "eight":
            self.fractions = [j / 3 for j in range(3)] + [j / 5 for j in range(5)]
        elif choice == "one":
            self.fractions = [0.0]
        else:
            raise ValueError(f"unknown views choice {choice!r}; use eight or one")

    def __len__(self) -> int:
        return len(self.fractions)


class Flower:
    """Where the circles sit: ring radii, spoke angles, and the disc each cell averages.

    Intention: rings grow outward by a ratio (a run of scales), spokes are evenly
    spaced, and each cell's circle is wide enough to overlap its neighbours. The
    disc points are a fixed sunflower spread so the average is an area average,
    not a point sample.
    """

    def __init__(self, rings: int, spokes: int, ratio: float, overlap: float, disc_points: int, spacing: str = "geometric") -> None:
        self.rings, self.spokes, self.ratio, self.overlap, self.spacing = rings, spokes, ratio, overlap, spacing
        # Outermost ring reaches the picture edge (radius 1). "geometric": inner rings shrink by
        # ratio (a run of scales, fine at the centre). "even": rings an equal step apart (the
        # same detail everywhere). Both are choices to be measured (BUILD_LOG 1368).
        if spacing == "geometric":
            self.radii = torch.tensor([ratio ** (k - (rings - 1)) for k in range(rings)])
        elif spacing == "even":
            self.radii = torch.tensor([(k + 1) / rings for k in range(rings)])
        else:
            raise ValueError(f"unknown spacing {spacing!r}; use geometric or even")
        self.angles = torch.tensor([2 * math.pi * s / spokes for s in range(spokes)])
        self.disc = self._sunflower(disc_points)

    @staticmethod
    def _sunflower(n: int) -> torch.Tensor:
        # Unit-disc points spread evenly by the golden angle: an even area sample.
        i = torch.arange(n, dtype=torch.float32) + 0.5
        r = torch.sqrt(i / n)
        t = i * math.pi * (3 - math.sqrt(5))
        return torch.stack([r * torch.cos(t), r * torch.sin(t)], dim=-1)

    def cell_radius(self) -> torch.Tensor:
        # Half the gap to the next ring out, widened by overlap, so neighbours share area.
        if self.spacing == "geometric":
            return self.radii * (self.ratio - 1) / 2 * self.overlap
        return torch.full_like(self.radii, 1.0 / self.rings / 2 * self.overlap)


class CircleSampler(nn.Module):
    """Area averages of the flower's circles around a centre, for every view.

    Output: values (B, V, C, rings, spokes) and carried (V, rings, spokes, 6) with
    cos/sin of the angle, log radius, x/y offset from the centre, and view index.

    Intention: the value is the average over the circle; what rides with it is
    where the circle was. Bilinear sampling keeps the centre differentiable, so a
    predicted centre can learn.
    """

    def __init__(self, flower: Flower, views: Views) -> None:
        super().__init__()
        self.flower, self.views = flower, views
        offsets, carried = [], []
        for v, frac in enumerate(views.fractions):
            ang = flower.angles + frac * (2 * math.pi / flower.spokes)  # (spokes,)
            r = flower.radii[:, None]  # (rings,1)
            cx, cy = r * torch.cos(ang)[None, :], r * torch.sin(ang)[None, :]  # (rings,spokes)
            rad = flower.cell_radius()[:, None].expand_as(cx)
            pts = torch.stack([cx, cy], -1)[:, :, None, :] + rad[:, :, None, None] * flower.disc[None, None]
            offsets.append(pts)  # (rings, spokes, P, 2)
            carried.append(torch.stack([torch.cos(ang).expand_as(cx), torch.sin(ang).expand_as(cx),
                                        torch.log(r).expand_as(cx), cx, cy,
                                        torch.full_like(cx, v / len(views))], -1))
        self.register_buffer("offsets", torch.stack(offsets))  # (V, rings, spokes, P, 2)
        self.register_buffer("carried", torch.stack(carried))  # (V, rings, spokes, 6)

    def forward(self, pictures: torch.Tensor, centre: torch.Tensor) -> torch.Tensor:
        # Intention: every circle's points, moved to the centre, read off the picture and averaged.
        b, c = pictures.shape[:2]
        v, rings, spokes, p, _ = self.offsets.shape
        grid = self.offsets.reshape(1, -1, 2) + centre[:, None, :]  # (B, V*rings*spokes*P, 2)
        grid = grid.clamp(-1, 1).view(b, 1, -1, 2)
        samples = F.grid_sample(pictures, grid, mode="bilinear", padding_mode="border", align_corners=False)
        samples = samples.view(b, c, v, rings, spokes, p).mean(-1)  # area average over the disc
        return samples.permute(0, 2, 1, 3, 4)  # (B, V, C, rings, spokes)
