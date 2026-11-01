# Path: APEX/Holographic Input/src/holographic_input/attention.py
#
# Used by: pipeline.py
# Uses:    (none)
#
# Description:
#   Implements PatchAttention -- the trainable budget allocator for the holographic
#   pipeline. Takes a scalar feature per sequence position and outputs sigmoid+normalize
#   attention weights over all N positions. Sigmoid allows sparse, focused attention
#   regardless of N -- unlike softmax which collapses to near-uniform ~1/N weights
#   when N is large (e.g. 3072 for CIFAR-10 or millions for other modalities).
#
# User intention:
#   The attention network is the only part of the holographic pipeline with trainable
#   parameters. It learns which positions in the flat byte sequence carry the most
#   discriminative information and allocates representational budget accordingly.
#   The binary-first pipeline passes a scalar mean value per sequence position as the
#   feature -- simple, differentiable, modality-agnostic. Sigmoid+normalize is the
#   correct design here: it lets the network focus on a small subset of positions
#   (sparse attention) regardless of how large N is, which is the whole point of
#   attention in a modality-agnostic encoder that may see N from 3072 to millions.

from __future__ import annotations

import torch
from torch import nn


class PatchAttention(nn.Module):
    """Trainable budget allocator: position features -> sigmoid+normalize attention weights.

    Takes one feature per sequence position (the scalar float value in [0, 1]),
    passes it through a 2-layer MLP, and applies sigmoid+normalize to produce
    attention weights that sum to 1 across all N positions.

    Architecture:
        Linear(feature_dim, hidden) -> GELU -> Dropout -> Linear(hidden, 1)
        -> squeeze -> sigmoid -> normalize (div sum, clamp for stability)

    Why sigmoid+normalize instead of softmax:
        Softmax over N positions produces weights that average ~1/N each. For large N
        (3072 for CIFAR-10, potentially millions for other binary inputs) these weights
        are near-uniform -- attention cannot focus on any small subset of positions
        because every logit gap produces a negligible probability gap. Sigmoid gives
        each position an independent gate in (0, 1); then normalizing by the total
        makes the weights sum to 1 while preserving the sparse structure learned by
        the MLP. A position with sigmoid=0.9 and 3000 positions with sigmoid near 0
        will correctly dominate the output regardless of N.

    Intention: this module is the adaptive core of the binary-first pipeline. The
    rest of the pipeline is a fixed smooth function; this is what learns. Sigmoid
    enables the sparse, focused attention that makes the holographic encoder
    adaptive rather than a uniform average over all positions.
    """

    def __init__(
        self,
        patch_feature_dim: int,
        hidden_dim: int,
        dropout: float,
    ) -> None:
        super().__init__()
        # Two-layer MLP: maps each position's scalar feature to a logit score.
        # patch_feature_dim is 1 in the binary-first pipeline (scalar float value).
        self.mlp = nn.Sequential(
            nn.Linear(patch_feature_dim, hidden_dim),
            nn.GELU(),
            nn.Dropout(p=dropout),
            nn.Linear(hidden_dim, 1),
        )

    def forward(self, patch_features: torch.Tensor) -> torch.Tensor:
        """Compute sigmoid+normalize attention weights over N sequence positions.

        Args:
            patch_features: shape (batch, N, feature_dim).
                Each position's feature is its scalar float value in [0, 1].
                N may be arbitrarily large -- the sigmoid gate handles any sequence
                length without weight collapse.

        Returns:
            Shape (batch, N) -- attention weights summing to 1 per sample, with
            sparse structure preserved: high-sigmoid positions dominate regardless
            of how many near-zero positions exist.

        Intention: the output weights are passed to the pipeline's accumulation
        loop. Each weight determines how strongly that position's holographic
        bound vector contributes to the final superposed representation. Sigmoid
        allows a learned sparse focus; the normalization ensures the weights are
        a valid convex combination that preserves the L2-normalized output range.
        """
        # MLP maps each position feature to a scalar logit.
        # Shape: (batch, N, 1) -> squeeze -> (batch, N)
        logits = self.mlp(patch_features).squeeze(-1)

        # Sigmoid: each position gets an independent gate in (0, 1).
        # Intention: unlike softmax, sigmoid does not force competition between
        # positions -- a high logit at position i does not suppress position j.
        # This allows the network to learn a sparse focus set.
        weights = torch.sigmoid(logits)

        # Normalize so weights sum to 1 -- makes the output a convex combination.
        # clamp(min=1e-8) prevents division by zero if all logits are very negative.
        # Intention: normalization preserves the sparse structure from sigmoid while
        # ensuring the weighted sum in the accumulation loop is well-scaled.
        weights = weights / weights.sum(dim=-1, keepdim=True).clamp(min=1e-8)

        return weights
