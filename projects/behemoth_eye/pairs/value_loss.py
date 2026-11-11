"""Value regression shared by the plain and pop painters and their probes.

Only callers supplying a spatial shape opt into picture losses. Other Eye
actions retain their original mean squared error. Losses stay per row so
reference confidence weights and memory-sized steps keep the same meaning.
"""
from __future__ import annotations

import torch
import torch.nn.functional as F


def value_loss(actual: torch.Tensor, wanted: torch.Tensor, shape=None, perceptual: bool | None = None,
               pixel_weights: torch.Tensor | None = None) -> torch.Tensor:
    """Pixels plus optional perceptual contrast, Laplacian sharpness, edges, and multi-scale structure.

    Intention (Andrew, 2026-10-25: "per pixel correction weighted to error";
    BUILD_LOG 666): `pixel_weights`, the same shape as `wanted`, makes each
    value's squared error count by its weight (a weighted mean per row);
    without it every value counts the same, as before.
    """
    if pixel_weights is None:
        l2 = (actual - wanted).square().mean(dim=1)
    else:
        w = pixel_weights.to(actual.device).float()
        l2 = (w * (actual - wanted).square()).sum(dim=1) / w.sum(dim=1).clamp_min(1e-8)
    if shape is None:
        return l2
    a, b = actual.reshape(-1, *shape), wanted.reshape(-1, *shape)

    # 1. Edge gradients (squared differences matching image_errors baseline)
    edges = []
    for axis in (-1, -2):
        if a.shape[axis] > 1:
            edges.append((a.diff(dim=axis) - b.diff(dim=axis)).square().flatten(1).mean(1))
    edge_loss = torch.stack(edges).mean(0) if edges else 0.0

    # 2. Multi-scale coarse pooling (squared differences matching image_errors baseline)
    coarse = []
    for scale in (2, 4):
        if min(a.shape[-2:]) >= scale:
            coarse.append((F.avg_pool2d(a, scale) - F.avg_pool2d(b, scale)).square().flatten(1).mean(1))
    coarse_loss = torch.stack(coarse).mean(0) if coarse else 0.0

    result = l2 + 0.25 * (edge_loss + coarse_loss)

    # Intention (2026-11-07): the loss is the one the policy says, or the error is raised - a broken policy used to
    # change the loss function quietly.
    from ..eye.reactive_policy import ReactivePolicy
    policy = ReactivePolicy.current()
    use_perceptual = policy.perceptual_enabled if perceptual is None else bool(perceptual)
    w = policy.loss_weights()

    if not use_perceptual:
        return result

    # 3. Perceptual L1 component
    l1 = (actual - wanted).abs().mean(dim=1)
    result = 0.5 * result + 0.5 * l1

    # 4. Local texture variance / dynamic contrast preservation (anti-washing out)
    if min(a.shape[-2:]) >= 2 and w.get("var", 0.0) > 0:
        a_std = a.std(dim=(-2, -1), unbiased=False).mean(dim=1)
        b_std = b.std(dim=(-2, -1), unbiased=False).mean(dim=1)
        result = result + float(w.get("var", 0.20)) * (a_std - b_std).abs()

    # 5. Laplacian 2D high-frequency sharpness filter (fur, whiskers, crisp contours)
    if min(a.shape[-2:]) >= 3 and w.get("high", 0.0) > 0:
        ch = a.shape[1]
        lap_kernel = torch.tensor([[0.0, 1.0, 0.0], [1.0, -4.0, 1.0], [0.0, 1.0, 0.0]], dtype=a.dtype, device=a.device)
        lap_kernel = lap_kernel.view(1, 1, 3, 3).repeat(ch, 1, 1, 1)
        a_lap = F.conv2d(a, lap_kernel, padding=1, groups=ch)
        b_lap = F.conv2d(b, lap_kernel, padding=1, groups=ch)
        result = result + float(w.get("high", 0.20)) * (a_lap - b_lap).abs().flatten(1).mean(1)

    # 6. Chromatic separation (anti-greying)
    if a.shape[1] == 3 and w.get("chroma", 0.0) > 0:
        chroma_a = a - a.mean(dim=1, keepdim=True)
        chroma_b = b - b.mean(dim=1, keepdim=True)
        result = result + float(w.get("chroma", 0.15)) * (chroma_a - chroma_b).abs().flatten(1).mean(1)

    return result

