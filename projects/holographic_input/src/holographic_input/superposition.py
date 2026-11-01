# Path: APEX/Holographic Input/src/holographic_input/superposition.py
#
# Used by: encoder.py, pipeline.py
# Uses:    (none)
#
# Description:
#   Implements superpose and normalize — the HDC aggregation operations. Superpose
#   combines multiple holographic vectors into one of the same dimensionality via
#   weighted sum followed by L2 normalization. normalize is the shared L2-norm
#   utility used throughout the HDC pipeline to maintain vector magnitude stability.
#
# User intention:
#   Superposition is what makes HDC holographic: all N input vectors contribute to
#   the output simultaneously, and the representation can be queried for any of them
#   with a cosine similarity operation. Weighting by attention budget means the most
#   informative patches dominate the representation — this is the bridge between the
#   HDC math and the learned attention mechanism.

from __future__ import annotations

import torch


def normalize(vectors: torch.Tensor, eps: float = 1e-8) -> torch.Tensor:
    """L2-normalize vectors along the last dimension.

    Divides each vector by its L2 norm, clamped at eps to avoid division by zero.
    Used after every superposition step to maintain magnitude stability regardless
    of the number of items superposed.

    Args:
        vectors: float tensor of any shape (..., dim).
        eps:     minimum norm clamp to prevent zero-division.

    Returns:
        Tensor of the same shape with each vector unit-normalized.

    Intention: keeps holographic vectors on the unit hypersphere so that cosine
    similarity (the HDC distance measure) is meaningful even after weighted
    superposition of many items with varying attention weights.
    """
    norm = vectors.norm(dim=-1, keepdim=True).clamp(min=eps)
    return vectors / norm


def superpose(
    vectors: torch.Tensor,
    weights: torch.Tensor | None = None,
) -> torch.Tensor:
    """Combine multiple holographic vectors into one via weighted superposition.

    Computes a weighted sum over the num_items dimension, then L2-normalizes
    the result. When weights is None, uniform weights are used (equivalent to
    the unweighted sum of all vectors, then normalized).

    Args:
        vectors: shape (..., num_items, dim).
        weights: shape (..., num_items) or None.
                 When provided, each item's contribution is scaled by its weight.
                 Weights need not sum to 1 — normalization handles that.

    Returns:
        Shape (..., dim) — one holographic vector per leading batch dimension.

    Intention: the core aggregation operation. At the patch level in pipeline.py,
    attention weights make high-attention patches dominate the final holographic
    vector. At the byte level in encoder.py, uniform weights treat all bytes in a
    patch equally. In both cases the output size is the same as each input — there
    is no information bottleneck.
    """
    if weights is None:
        # Uniform superposition: simple mean along the items dimension.
        summed = vectors.mean(dim=-2)
    else:
        # Weighted superposition: expand weights to broadcast over the dim axis.
        # weights shape: (..., num_items) → (..., num_items, 1)
        w = weights.unsqueeze(-1)
        summed = (vectors * w).sum(dim=-2)

    return normalize(summed)
