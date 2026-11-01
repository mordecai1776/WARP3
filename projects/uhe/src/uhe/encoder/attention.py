from __future__ import annotations

import torch
from torch import Tensor, nn


class ScalarAttention(nn.Module):
    """Smooth scalar attention for the holographic encoder.

    `scores()` returns unnormalised per-position gates so encoders can stream
    the global normalisation in chunks. `forward()` keeps the old API for code
    that can safely materialise the whole sequence.
    """

    def __init__(self, hidden_dim: int = 64, dropout: float = 0.1) -> None:
        super().__init__()
        self.mlp = nn.Sequential(
            nn.Linear(1, hidden_dim),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(hidden_dim, 1),
        )

    def scores(self, values: Tensor) -> Tensor:
        """Compute unnormalised smooth attention scores for scalar values."""
        logits = self.mlp(values.unsqueeze(-1)).squeeze(-1)
        return torch.sigmoid(logits)

    def forward(self, values: Tensor) -> Tensor:
        """Compute L1-normalised attention weights."""
        scores = self.scores(values)
        return scores / scores.sum(dim=-1, keepdim=True).clamp(min=1e-8)
