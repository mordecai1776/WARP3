# Path: APEX/UHE/src/uhe/encoder/pipeline.py
#
# Used by: uhe/model.py
# Uses:    encoder/attention.py, primitives/codebook.py, primitives/position.py,
#          primitives/binding.py, primitives/superposition.py, uhe/config.py
#
# Description:
#   Universal holographic encoder pipeline. Takes any input binary tensor,
#   flattens it to a 1-D scalar sequence, attends over it, encodes each
#   position as an HDC vector, and accumulates a single holographic memory
#   vector via weighted superposition.
#
# User intention:
#   UNIVERSAL: the encoder makes no assumptions about input shape, modality,
#     or size. Any float tensor is flattened to (batch, N) and processed
#     identically. The only parameter is the holographic dimension D.
#   SMOOTH: the chunked accumulation is mathematically identical to processing
#     all N positions at once. The chunk_size is a VRAM knob, not a semantic
#     boundary. The output is the same for any chunk_size >= 1.
#   CLEAN: the encoder produces exactly one unit-norm vector of dimension D
#     per sample. All downstream components depend only on this vector and D.

from __future__ import annotations

import torch
from torch import Tensor, nn
from torch.nn.functional import normalize

from uhe.config import EncoderConfig
from uhe.encoder.attention import ScalarAttention
from uhe.primitives.codebook import HDCCodebook
from uhe.primitives.position import sinusoidal_position_encode
from uhe.primitives.binding import bind
from uhe.primitives.superposition import weighted_superpose


class HolographicEncoder(nn.Module):
    """Universal binary-first holographic encoder.

    Maps any input tensor to a fixed-size unit-norm holographic vector.

    Forward pass:
        1. Flatten input to (batch, N) and clamp to [0, 1].
        2. Compute scalar attention weights: (batch, N).
        3. For each chunk of positions:
            a. Look up HDC vectors for the scalar values.
            b. Bind with sinusoidal position encoding.
            c. Accumulate weighted into the holographic memory.
        4. L2-normalise the accumulated vector.

    Args:
        config: EncoderConfig with dim, codebook_seed, attention settings.
    """

    def __init__(self, config: EncoderConfig) -> None:
        super().__init__()
        self._config = config
        # Attention network: scalar → importance weight per position.
        # Intention: shared across all positions and all modalities.
        # The attention learns what scalar value patterns matter, not
        # where in the sequence they appear (position is handled by HDC).
        self.attention = ScalarAttention(
            hidden_dim=config.attention_hidden,
            dropout=config.attention_dropout,
        )
        # HDC codebook: scalar values → high-dimensional vectors.
        # Intention: fixed (non-trained) random codebook. The attention
        # is the only learned component of the encoder. The codebook is
        # the coordinate system the attention navigates.
        self.codebook = HDCCodebook(
            dim=config.dim,
            num_entries=256,
            seed=config.codebook_seed,
        )

    @property
    def output_dim(self) -> int:
        return self._config.dim

    def forward(self, x: Tensor) -> Tensor:
        """Encode any input tensor to a holographic vector.

        Args:
            x: Tensor of any shape (batch, ...) with values in [0, 1].
               Values outside [0, 1] are clamped — no error is raised.

        Returns:
            Tensor of shape (batch, dim) — unit-norm holographic vectors.
        """
        batch = x.shape[0]
        # Flatten to (batch, N) — universal: shape beyond batch dimension
        # does not matter. The encoder sees only the scalar values.
        flat = x.reshape(batch, -1).clamp(0.0, 1.0)
        N = flat.shape[1]

        # Step 1: compute attention weights over all N positions at once.
        # Intention: attention sees the full sequence before any chunking.
        # This ensures the importance weights are globally normalised —
        # weight(i) reflects position i's importance relative to ALL positions,
        # not just to its local chunk.
        step = self._config.chunk_size
        weight_total = torch.zeros(batch, 1, device=x.device, dtype=torch.float32)
        for start in range(0, N, step):
            end = min(start + step, N)
            weight_total = weight_total + self.attention.scores(flat[:, start:end]).sum(dim=1, keepdim=True)
        weight_total = weight_total.clamp(min=1e-8)

        # Step 2: chunk-wise HDC accumulation.
        # Intention: mathematically identical to processing all N at once.
        # For large N the full (batch, N, dim) matrix may not fit in VRAM;
        # chunking keeps peak memory bounded at (batch, chunk_size, dim).
        acc = torch.zeros(batch, self._config.dim, device=x.device, dtype=torch.float32)

        for start in range(0, N, step):
            end = min(start + step, N)
            sub_vals = flat[:, start:end]               # (batch, chunk)
            sub_weights = self.attention.scores(sub_vals) / weight_total

            # Absolute position indices for this chunk.
            # Intention: absolute indices ensure that chunk boundaries are
            # invisible to the position encoding. Position i in the full
            # sequence always gets the same encoding regardless of chunk_size.
            positions = torch.arange(start, end, device=x.device, dtype=torch.float32)

            # Codebook lookup: scalar values → HD vectors.
            hd_vecs = self.codebook.lookup(sub_vals)  # (batch, chunk, dim)

            # Bind with position encoding to distinguish positions.
            hd_vecs = sinusoidal_position_encode(hd_vecs, positions)  # (batch, chunk, dim)

            # Weighted accumulation into the holographic memory.
            # Intention: each position contributes proportionally to its
            # attention weight. High-weight positions dominate the memory;
            # low-weight positions contribute negligibly.
            acc = acc + (hd_vecs * sub_weights.unsqueeze(-1)).sum(dim=1)

        # L2-normalise: keep the output on the unit hypersphere.
        return normalize(acc, dim=-1)
