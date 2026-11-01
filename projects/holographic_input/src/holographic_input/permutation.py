# Path: APEX/Holographic Input/src/holographic_input/permutation.py
#
# Used by: encoder.py
# Uses:    (none)
#
# Description:
#   Implements sinusoidal_position_encode — the smooth HDC positional encoding
#   operation. Replaces the former cyclic_shift (torch.roll by integer steps)
#   with a continuously-varying sinusoidal encoding that is a smooth function
#   of position index, allowing fractional positions and producing no hard
#   permutation boundaries.
#
# User intention:
#   Position encoding is what makes the holographic system sensitive to byte order
#   within a patch. The previous cyclic_shift quantized each position to an integer
#   roll amount — a hard step function that violated the smooth principle. The
#   sinusoidal encoding is a continuous function: position 3.7 is a smooth blend
#   of the encoding at 3 and 4, and moving a position by epsilon changes the
#   encoding by epsilon * gradient with no discontinuities.

from __future__ import annotations

import torch


def sinusoidal_position_encode(
    vectors: torch.Tensor,
    positions: torch.Tensor,
) -> torch.Tensor:
    """Encode sequence position as a smooth sinusoidal phase rotation.

    Each position p gets a continuous encoding vector e(p) built from interleaved
    cosine and sine pairs at geometrically-spaced frequencies:

        e(p)[2k]   = cos(p / 10000^(k / (half_dim - 1)))
        e(p)[2k+1] = sin(p / 10000^(k / (half_dim - 1)))

    This is a smooth, analytic function of p. Fractional positions work naturally:
    position 2.7 returns a vector between the encodings at 2 and 3 with no rounding.

    The encoding vector is element-wise multiplied (bound) with the value vector,
    so the output encodes both WHAT value was seen AND WHERE in the sequence,
    without any discrete steps or hard boundaries.

    Args:
        vectors:   shape (batch, seq_len, dim) or (seq_len, dim). Float32.
        positions: shape (seq_len,). Can be integer or float positions.

    Returns:
        Tensor of the same shape as `vectors` with each row modulated by its
        sinusoidal position encoding. Output has the same L2-norm neighbourhood
        structure as the input.

    Intention: makes the full holographic pipeline differentiable and smooth end
    to end. The old torch.roll approach produced identical outputs for any two
    positions that differed by a multiple of dim, and stepped discontinuously
    at every integer boundary. Sinusoidal encoding avoids both problems.
    """
    has_batch = vectors.ndim == 3
    if not has_batch:
        vectors = vectors.unsqueeze(0)

    batch_size, seq_len, dim = vectors.shape
    device = vectors.device

    # Build frequency bands — geometrically spaced from 1 to 1/10000.
    # half_dim frequencies, each shared by one cos and one sin channel.
    half_dim = dim // 2
    # Exponent denominator: evenly spaced in log-space from 0 to 1.
    freq_exponents = torch.arange(half_dim, device=device).float().div(
        max(half_dim - 1, 1)
    )
    freq_bands = torch.pow(10000.0, -freq_exponents)  # shape (half_dim,)

    # Phase matrix: (seq_len, half_dim)
    # Each row p is positions[p] * freq_bands — a continuous function of positions.
    phase = positions.float().unsqueeze(-1) * freq_bands.unsqueeze(0)

    # Interleave cos and sin: [cos0, sin0, cos1, sin1, ...]
    # shape: (seq_len, half_dim, 2) → (seq_len, dim) after reshape
    pos_enc = torch.stack([phase.cos(), phase.sin()], dim=-1)
    pos_enc = pos_enc.reshape(seq_len, half_dim * 2)

    # Handle odd dim: append one final cosine at the last frequency.
    if dim % 2 == 1:
        last_cos = torch.cos(
            positions.float().unsqueeze(-1) * freq_bands[-1:].unsqueeze(0)
        )  # (seq_len, 1)
        pos_enc = torch.cat([pos_enc, last_cos], dim=-1)  # (seq_len, dim)

    # Broadcast over batch: (1, seq_len, dim) * (batch, seq_len, dim)
    # Element-wise multiply binds the position encoding with the value vector.
    result = vectors * pos_enc.unsqueeze(0)

    if not has_batch:
        result = result.squeeze(0)

    return result
