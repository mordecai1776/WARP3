# Path: APEX/UHE/src/uhe/primitives/position.py
#
# Used by: encoder/pipeline.py
# Uses:    (torch only)
#
# Description:
#   Sinusoidal position encoding for HDC. Each position index i is mapped
#   to a unique HD vector using sine/cosine waves at different frequencies.
#   Bound with the value vector to produce a position-tagged representation.
#
# User intention:
#   SMOOTH: sinusoidal encoding is continuous and differentiable in the
#     position dimension. Nearby positions produce nearby encodings.
#   ADAPTIVE: the encoding handles any position index without a learned
#     embedding table. New positions (longer sequences) work automatically
#     without retraining. The design is the limit — not a hardcoded max.

from __future__ import annotations

import math

import torch
from torch import Tensor


def sinusoidal_position_encode(vectors: Tensor, positions: Tensor) -> Tensor:
    """Add sinusoidal position information to a batch of HD vectors.

    Each position i modulates the vector via element-wise multiplication
    with a sinusoidal encoding, binding position identity into the vector
    without disrupting its holographic properties.

    Args:
        vectors:   Tensor of shape (batch, seq_len, dim) — HD value vectors.
        positions: Tensor of shape (seq_len,) — absolute position indices
                   (float, allowing fractional positions for smooth interpolation).

    Returns:
        Tensor of shape (batch, seq_len, dim) — position-tagged HD vectors,
        re-normalised to unit length.

    Intention: absolute position indices so that chunked processing produces
    the same position encoding as full processing. Chunk boundaries are
    invisible to the encoding — the position of a value in the full sequence
    is always the same regardless of which chunk it falls into.
    """
    dim = vectors.shape[-1]
    device = vectors.device
    dtype = vectors.dtype

    # Build a (seq_len, dim) sinusoidal encoding matrix.
    # Frequency bands: omega_k = 1 / 10000^(2k/dim) for k = 0 ... dim/2-1.
    # Intention: the exponential frequency spread ensures that every pair
    # of positions has at least one frequency band where they differ
    # substantially — positions are uniquely identifiable in HD space.
    half_dim = dim // 2
    freqs = torch.exp(
        -math.log(10000.0) * torch.arange(half_dim, device=device, dtype=dtype) / max(half_dim - 1, 1)
    )  # (half_dim,)

    pos = positions.to(dtype)  # (seq_len,)
    angles = pos.unsqueeze(-1) * freqs.unsqueeze(0)  # (seq_len, half_dim)
    sin_enc = torch.sin(angles)
    cos_enc = torch.cos(angles)

    # Interleave sin and cos into a (seq_len, dim) encoding.
    # Intention: interleaving keeps neighbouring frequency components adjacent
    # in memory, which can improve cache behaviour for large dim.
    enc = torch.stack([sin_enc, cos_enc], dim=-1).reshape(len(positions), dim)
    # Normalise to unit length so the binding stays on the hypersphere.
    enc = torch.nn.functional.normalize(enc, dim=-1)

    # Bind: modulate the value vector with the position encoding.
    # Expand enc to (1, seq_len, dim) so it broadcasts over the batch.
    enc = enc.unsqueeze(0)  # (1, seq_len, dim)
    bound = vectors * enc
    return torch.nn.functional.normalize(bound, dim=-1)
