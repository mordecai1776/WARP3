# Path: WARP3/projects/adaptive_layers_by_attention/front_rig/tests/test_the_front_keeps_where_a_value_came_from.py
#
# Intention (BUILD_LOG 1366): the two things the circle front must do that the
# toroid attempt did not - take a picture at any size and read the same cells,
# and keep where each value came from. Fails without front_rig (there was no
# such front); passes with it.

from __future__ import annotations

import sys
from pathlib import Path

import torch
from torch.nn import functional as F

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent / "src"))

from front_rig.circles import CircleSampler, Flower, Views  # noqa: E402
from front_rig.fronts import make_front  # noqa: E402


def _sampler() -> CircleSampler:
    return CircleSampler(Flower(rings=4, spokes=8, ratio=1.5, overlap=1.5, disc_points=16), Views())


def test_the_same_picture_at_another_size_reads_as_the_same_cells():
    torch.manual_seed(0)
    picture = F.interpolate(torch.rand(1, 3, 8, 8), size=(32, 32), mode="bilinear", align_corners=False)
    bigger = F.interpolate(picture, size=(64, 64), mode="bilinear", align_corners=False)
    sampler = _sampler()
    centre = torch.zeros(1, 2)
    a, b = sampler(picture, centre), sampler(bigger, centre)
    assert a.shape == b.shape
    assert (a - b).abs().mean() < 0.02 * a.abs().mean() + 1e-3


def test_a_shifted_picture_reads_as_different_cells():
    torch.manual_seed(0)
    picture = F.interpolate(torch.rand(1, 3, 8, 8), size=(32, 32), mode="bilinear", align_corners=False)
    shifted = torch.roll(picture, shifts=8, dims=-1)
    sampler = _sampler()
    centre = torch.zeros(1, 2)
    assert (sampler(picture, centre) - sampler(shifted, centre)).abs().mean() > 0.05


def test_a_turned_picture_slides_along_the_spokes():
    # Intention: on the ring x spoke grid a quarter turn of the picture is a slide of a quarter of the spokes.
    torch.manual_seed(0)
    picture = F.interpolate(torch.rand(1, 3, 8, 8), size=(32, 32), mode="bilinear", align_corners=False)
    turned = torch.rot90(picture, 1, dims=(-2, -1))
    sampler = _sampler()
    centre = torch.zeros(1, 2)
    a, b = sampler(picture, centre), sampler(turned, centre)
    slid = torch.roll(a, shifts=a.shape[-1] // 4, dims=-1)
    assert (slid - b).abs().mean() < 0.05 * a.abs().mean() + 1e-3 or (torch.roll(a, -a.shape[-1] // 4, dims=-1) - b).abs().mean() < 0.05 * a.abs().mean() + 1e-3


def test_even_rings_step_out_by_the_same_gap_and_one_view_is_one():
    # Intention: the flower choices mean what they say.
    even = Flower(rings=4, spokes=8, ratio=1.5, overlap=1.5, disc_points=8, spacing="even")
    gaps = even.radii[1:] - even.radii[:-1]
    assert torch.allclose(gaps, gaps[:1].expand_as(gaps))
    assert float(even.radii[-1]) == 1.0
    assert len(Views("one")) == 1 and len(Views("eight")) == 8


def test_every_choice_builds_and_answers_at_any_size():
    for front in ("circles", "stem"):
        for centre in ("fixed", "predicted"):
            for carried in ("none", "beside", "bound"):
                for reading in ("stacked", "harmonic", "polar"):
                    choices = dict(front=front, centre=centre, carried=carried, reading=reading, rings=3, spokes=8,
                                   ratio=1.5, overlap=1.5, disc_points=8, centre_width=4, centre_look=8, hidden=16,
                                   stem_size=32, stem_widths=[4, 8], stem_blocks=[1, 1], polar_widths=[4, 8])
                    net = make_front(choices, 3, 10)
                    for size in (32, 20, 48):
                        assert net(torch.rand(2, 3, size, size)).shape == (2, 10)
