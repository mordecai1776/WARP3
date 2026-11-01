# Path: APEX/Holographic Input/src/holographic_input/pipeline.py
#
# Used by: model.py
# Uses:    codebook.py, encoder.py, attention.py
#
# Description:
#   Implements HolographicPipeline — the drop-in replacement for ResidualFeatureExtractor.
#   Accepts any input tensor of any shape, flattens it to a 1D sequence of scalar
#   float values in [0, 1], and produces a single holographic feature vector per
#   batch item via learned attention-weighted superposition.
#
#   This is a binary-first, modality-agnostic design. The pipeline makes no
#   assumptions about spatial structure, channels, or 2D layout. Any input —
#   image, audio, text embeddings, raw bytes — is treated as a flat sequence of
#   float scalars. The HDC encoder represents each scalar's identity (via codebook
#   lookup) and its position in the sequence (via sinusoidal encoding), then
#   attention allocates representational budget across all N positions.
#
#   Smoothness: the entire forward pass is a continuous function of the input.
#   - No structural chunking: the accumulation loop over compute_chunk_size steps
#     produces a result mathematically identical to processing all N at once.
#     The step size is invisible in the output.
#   - No 2D spatial assumptions: flatten is the only structural operation.
#   - No hard quantization: values are clamped to [0, 1] then passed as floats
#     into smooth codebook interpolation.
#   - Attention uses sigmoid+normalize (not softmax) so focus remains sparse
#     regardless of how large N is.
#
# User intention:
#   Every operation from raw input to final holographic vector must be smooth —
#   no hard bucket assignments, no integer rounding boundaries, no step functions.
#   The pipeline must work with any data of any size, like the tori system.
#   compute_chunk_size is a MEMORY-MANAGEMENT parameter only — it controls how
#   many positions are accumulated per kernel without affecting the output.

from __future__ import annotations

import torch
from torch import nn
from torch.nn.functional import normalize

from holographic_input.attention import PatchAttention
from holographic_input.codebook import Codebook
from holographic_input.config import HolographicConfig
from holographic_input.encoder import HolographicEncoder


class HolographicPipeline(nn.Module):
    """Any input → holographic feature vector via smooth attention-weighted HDC encoding.

    Replaces ResidualFeatureExtractor as the input stem feeding PopUpGraphModel.
    Exposes the same interface: forward(x) → (batch, output_dim) float32 tensor.

    The pipeline is binary-first and modality-agnostic:
        - Any tensor shape is accepted (batch, *) — images, sequences, raw bytes.
        - Input is flattened to (batch, N) scalars and clamped to [0, 1].
        - No spatial assumptions, no channel assumptions, no fixed N.

    Forward pass:
    1. Flatten: reshape any input to (batch, N) continuous float scalars.
    2. Clamp: clip to [0, 1] — the codebook's valid interpolation range.
    3. Attend: PatchAttention computes sigmoid+normalize weights over all N
       positions. Sparse focus regardless of N — no near-uniform collapse.
    4. Accumulate (smooth, not chunked): process compute_chunk_size positions
       per step, accumulating weighted bound vectors. The result is mathematically
       identical to processing all N at once — the step size is a memory knob only.
       Each step: encode_positions → weight → sum into accumulator.
    5. Normalize: L2-normalize the accumulated vector to unit length.

    Intention: steps 1–5 are one continuous smooth function of the input. There
    are no hard boundaries, integer casts, or structural discontinuities anywhere.
    The accumulation loop is not chunking — it is an iterative partial sum that
    converges to the same result as the closed-form all-at-once computation.
    """

    def __init__(self, config: HolographicConfig) -> None:
        super().__init__()
        self._config = config

        # Fixed codebook: bipolar basis vectors seeded for reproducibility.
        # Stateless — not trained, not updated.
        self._codebook = Codebook(dim=config.dim, seed=config.codebook_seed)

        # Stateless HDC encoder — smooth lookup + sinusoidal position + bind.
        # No trainable parameters. encode_positions() exposes pre-superposition
        # (batch, seq_len, dim) bound vectors for the accumulation loop.
        self._encoder = HolographicEncoder(codebook=self._codebook, dim=config.dim)

        # Trainable attention network — the only learned component in the pipeline.
        # Input feature per position: scalar float value in [0, 1] (feature_dim=1).
        # Sigmoid+normalize output: sparse focused weights regardless of N.
        self._attention = PatchAttention(
            patch_feature_dim=1,
            hidden_dim=config.attention_hidden,
            dropout=config.attention_dropout,
        )

    @property
    def output_dim(self) -> int:
        # Downstream model reads this to set level_zero's input dimension.
        return self._config.dim

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """Encode any input into a holographic feature vector.

        Args:
            x: float32 tensor of shape (batch, *). Any number of trailing
               dimensions is accepted — images (batch, C, H, W), sequences
               (batch, T, D), raw flat tensors (batch, N), etc. Values should
               be in [0, 1]; values outside this range are clamped inside the
               codebook lookup (hard clip is at the boundary, but the encoding
               itself is a smooth interpolation of the clamped value).

        Returns:
            float32 tensor of shape (batch, dim) — one L2-normalized holographic
            feature vector per batch item.

        Intention: the entire forward pass is a smooth, continuous function of x.
        No operation has a hard boundary visible in the output. The compute_chunk_size
        loop is a memory-bounded iterative sum — not a structural decomposition.
        """
        batch = x.shape[0]

        # Step 1: Flatten any input shape to (batch, N) scalar float sequence.
        # Intention: modality-agnostic entry point. An image (batch, C, H, W),
        # audio (batch, T), or raw bytes (batch, N) all become the same structure.
        flat = x.reshape(batch, -1)  # (batch, N)
        N = flat.shape[1]

        # Step 2: Clamp to [0, 1] — the codebook's continuous interpolation range.
        # Intention: the codebook interpolates between entry i and entry i+1 for a
        # value in [i/255, (i+1)/255]. Values outside [0, 1] have no defined entry
        # so we clamp. This is the only hard boundary in the pipeline, and it occurs
        # before any learned or smooth operation. Values already in [0, 1] are
        # unaffected.
        flat = flat.clamp(0.0, 1.0)  # (batch, N), values in [0, 1]

        # Step 3: Compute attention weights over all N positions via sigmoid+normalize.
        # The attention network receives each position's scalar value as its feature.
        # Shape: (batch, N, 1) — one feature per position.
        position_features = flat.unsqueeze(-1)  # (batch, N, 1)
        # Shape: (batch, N) — sparse weights summing to 1, learned by the MLP.
        attention_weights = self._attention(position_features)

        # Step 4: Smooth accumulation over all N positions.
        # Intention: materializing (batch, N, dim) all at once would use O(N * dim)
        # memory (e.g. 3072 * 2048 * 4 bytes ≈ 24 MB per image, batch=128 → 3 GB).
        # Instead we accumulate in compute_chunk_size steps. Because superposition
        # is a weighted linear sum, partial sums are equivalent to the full sum:
        #   acc = Σ_i weight_i * bound_i  =  Σ_chunk Σ_{i in chunk} weight_i * bound_i
        # The step size is a memory parameter — it is invisible in the output.
        acc = torch.zeros(batch, self._config.dim, device=x.device, dtype=torch.float32)
        step = self._config.compute_chunk_size

        for start in range(0, N, step):
            end = min(start + step, N)

            # Sub-sequence values for this accumulation window.
            # Shape: (batch, window)
            sub_vals = flat[:, start:end]

            # Sub-sequence attention weights for this window.
            # Shape: (batch, window)
            sub_weights = attention_weights[:, start:end]

            # Absolute position indices for this window — continuous across windows.
            # Intention: arange(start, end) carries global positions so the sinusoidal
            # encoding at position 100 is identical whether computed in window 0 or
            # window 1. The accumulation boundary is invisible to the encoder.
            # Shape: (window,)
            positions = torch.arange(start, end, device=x.device, dtype=torch.float32)

            # Encode: lookup + sinusoidal position + bind.
            # Shape: (batch, window, dim)
            bound_vecs = self._encoder.encode_positions(sub_vals, positions)

            # Weight and sum into accumulator.
            # sub_weights unsqueeze(-1): (batch, window, 1) for broadcast with dim.
            # .sum(dim=1): collapse the window dimension → (batch, dim).
            acc = acc + (bound_vecs * sub_weights.unsqueeze(-1)).sum(dim=1)

        # Step 5: L2-normalize the accumulated sum to unit length.
        # Intention: holographic vectors are defined on the unit hypersphere. The
        # normalization makes the output comparable across inputs of different N and
        # with different total attention weight distributions.
        # Shape: (batch, dim)
        return normalize(acc, dim=-1)
