# Path: APEX/UHE/src/uhe/primitives/superposition.py
#
# Used by: encoder/pipeline.py
# Uses:    (torch only)
#
# Description:
#   Weighted superposition of HD vectors. Accumulates a batch of HD vectors
#   into a single holographic memory vector, with each component scaled by
#   its attention weight.
#
# User intention:
#   SMOOTH: the accumulation is a weighted sum — a smooth, differentiable
#     operation. There is no discretisation, no threshold, no hard gating.
#   CLEAN: superposition produces a single vector that contains all
#     components simultaneously. The output is L2-normalised so its
#     magnitude does not grow with the number of components.

from __future__ import annotations

import torch
from torch import Tensor


def weighted_superpose(vectors: Tensor, weights: Tensor) -> Tensor:
    """Weighted superposition of HD vectors into a single memory vector.

    Args:
        vectors: Tensor of shape (batch, seq_len, dim) — HD vectors to superpose.
        weights: Tensor of shape (batch, seq_len) — non-negative attention weights.
                 Need not sum to 1 — normalisation is applied internally.

    Returns:
        Tensor of shape (batch, dim) — the superposed holographic memory vector,
        L2-normalised to unit length.

    Intention (SMOOTH): the output is a continuous function of both the input
    vectors and the weights. As a weight approaches zero, that component's
    contribution to the superposition fades smoothly to zero — it does not
    snap off at a threshold. The L2-normalisation at the end ensures the
    output stays on the unit hypersphere regardless of how many vectors are
    superposed.
    """
    # weights: (batch, seq_len) → (batch, seq_len, 1) for broadcast.
    w = weights.unsqueeze(-1)
    # Weighted sum across the sequence dimension.
    acc = (vectors * w).sum(dim=1)  # (batch, dim)
    # L2-normalise to unit length.
    return torch.nn.functional.normalize(acc, dim=-1)
