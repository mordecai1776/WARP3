# Path: APEX/Holographic Input/src/holographic_input/encoder.py
#
# Used by: pipeline.py
# Uses:    codebook.py, permutation.py, binding.py, superposition.py
#
# encode_positions: exposes the pre-superposition (batch, seq_len, dim) bound vectors
# so pipeline.py can accumulate them in compute_chunk_size steps without materializing
# the full (batch, N, dim) tensor. The mathematical result is identical to forward()
# over all N at once -- compute_chunk_size is invisible in the output.
#
# Description:
#   Implements HolographicEncoder -- a stateless nn.Module that maps a continuous
#   float sequence (values in [0, 1]) to a single holographic vector of dimension
#   `dim`. Uses smooth operations throughout: interpolated codebook lookup,
#   sinusoidal position encoding, bind, and weighted superposition.
#   No hard discretization exists anywhere in the forward pass.
#
# User intention:
#   Binary-first, modality-agnostic encoder. A flat sequence of scalar float values
#   is all that is required -- no 2D spatial assumptions, no channel structure.
#   All operations are smooth and continuous functions of the input: no integer
#   casts, no hard bucket boundaries, no discrete roll amounts.

from __future__ import annotations

import torch
from torch import nn

from holographic_input.binding import bind
from holographic_input.codebook import Codebook
from holographic_input.permutation import sinusoidal_position_encode
from holographic_input.superposition import superpose


class HolographicEncoder(nn.Module):
    """Stateless HDC encoder: continuous float sequence -> holographic vector.

    Encodes a flat sequence of float values in [0, 1] into a single holographic
    vector by chaining four smooth HDC operations:

    1. Continuous lookup: each float value -> interpolated codebook vector.
       No quantization -- a value of 0.503 blends codebook[128] and codebook[129].
    2. Sinusoidal position encoding: continuous cos/sin encoding multiplied in.
       Adjacent positions are smoothly connected -- no integer roll steps.
    3. Bind: element-wise multiply with the original value vector to couple
       "what value" and "where in sequence" into one combined representation.
    4. Weighted superpose: weighted sum + L2 normalize.

    No parameters are trained. The codebook is fixed at construction.

    Intention: isolates the per-position HDC computation as a pure smooth function
    of the input float values. No operation in this class contains a hard boundary,
    integer cast, or step function -- the entire forward pass is a continuous map
    from scalar values to holographic vectors.
    """

    def __init__(self, codebook: Codebook, dim: int) -> None:
        super().__init__()
        self._codebook = codebook
        self._dim = dim

    @property
    def dim(self) -> int:
        return self._dim

    def forward(
        self,
        float_sequences: torch.Tensor,
        spatial_weights: torch.Tensor | None = None,
    ) -> torch.Tensor:
        """Encode a batch of float sequences into holographic vectors.

        Args:
            float_sequences: float32 tensor of shape (batch, seq_len) or (seq_len,).
                Values should be in [0, 1]. Values outside this range are clamped
                inside lookup_continuous().
            spatial_weights: optional float32 (batch, seq_len) or (seq_len,).
                Per-position weights for superposition. When None, uniform weights.

        Returns:
            float32 (batch, dim) or (dim,) -- one L2-normalized holographic vector.
        """
        has_batch = float_sequences.ndim == 2
        if not has_batch:
            float_sequences = float_sequences.unsqueeze(0)
            if spatial_weights is not None:
                spatial_weights = spatial_weights.unsqueeze(0)

        batch_size, seq_len = float_sequences.shape

        # Step 1: Smooth codebook lookup.
        # Shape: (batch, seq_len, dim)
        value_vectors = self._codebook.lookup_continuous(float_sequences)

        # Step 2: Sinusoidal position encoding -- continuous analytic function.
        positions = torch.arange(seq_len, device=float_sequences.device, dtype=torch.float32)
        # Shape: (batch, seq_len, dim)
        positioned_vectors = sinusoidal_position_encode(value_vectors, positions)

        # Step 3: Bind -- couple value identity and position.
        # Shape: (batch, seq_len, dim)
        bound_vectors = bind(positioned_vectors, value_vectors)

        # Step 4: Weighted superpose -- collapse to one vector per sequence.
        # Shape: (batch, dim)
        holographic_vector = superpose(bound_vectors, weights=spatial_weights)

        if not has_batch:
            holographic_vector = holographic_vector.squeeze(0)

        return holographic_vector

    def encode_positions(
        self,
        float_values: torch.Tensor,
        positions: torch.Tensor,
    ) -> torch.Tensor:
        """Return per-position bound vectors before superposition.

        This method exposes the intermediate (batch, seq_len, dim) tensor that
        forward() collapses via superpose(). The pipeline uses it to accumulate
        weighted sums across compute_chunk_size subsets of the full sequence
        without ever materializing the full (batch, N, dim) tensor -- keeping
        memory bounded while preserving mathematical equivalence to all-at-once.

        Steps performed (same as forward() steps 1-3, no step 4):
            1. Continuous codebook lookup: float_values -> (batch, seq_len, dim)
            2. Sinusoidal position encoding with the provided positions tensor.
            3. Bind: element-wise multiply positioned x value vectors.

        Args:
            float_values: float32 (batch, seq_len) -- values in [0, 1].
                A slice of the full flattened input sequence for this window.
            positions: float32 (seq_len,) -- absolute position indices for this
                slice within the full sequence (e.g. torch.arange(start, end)).
                The sinusoidal encoding is a continuous analytic function of these
                values, so the encoding at position 100 is identical whether it
                arrives in window 0 or window 1. The accumulation boundary is
                invisible to the encoder.

        Returns:
            float32 (batch, seq_len, dim) -- one bound holographic vector per
            sequence position, ready to be weighted and summed by the pipeline.

        Intention: the window boundary is invisible in the output because the
        sinusoidal position encoding is a continuous function of the absolute
        position index. Splitting the sequence at any point and accumulating the
        weighted sums in pieces yields the same result as processing the whole
        sequence in one pass -- compute_chunk_size is a memory parameter only.
        """
        # Step 1: Smooth codebook lookup.
        # Shape: (batch, seq_len, dim)
        value_vectors = self._codebook.lookup_continuous(float_values)

        # Step 2: Sinusoidal position encoding with global absolute positions.
        # Shape: (batch, seq_len, dim)
        positioned_vectors = sinusoidal_position_encode(value_vectors, positions)

        # Step 3: Bind -- couple value identity and position.
        # Shape: (batch, seq_len, dim)
        bound_vectors = bind(positioned_vectors, value_vectors)

        return bound_vectors
