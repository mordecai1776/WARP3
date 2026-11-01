# Path: APEX/UHE/src/uhe/encoder/tori_pipeline.py
#
# Used by: model.py (ToriUHEModel)
# Uses:    encoder/attention.py, encoder/tori_encoding.py, uhe/config.py
#
# Description:
#   Tori encoder pipeline. Encodes any input tensor to a fixed-size unit-norm
#   vector using a PopUpGraph meta-network plus learned sinusoidal circle
#   encodings (tori), rather than the HDC codebook used by the holographic
#   encoder.
#
#   Pipeline steps:
#     1. Flatten input to (batch, N) and clamp to [0, 1].
#     2. Compute PopUpGraph meta weights: (batch, N).
#     3. For each chunk of N positions:
#        a. Compute the current tori frequencies from the PopUpGraph meta-net.
#        b. Encode each scalar value onto all tori: (batch, chunk, num_tori*2).
#        c. Project to the output dimension: (batch, chunk, dim).
#        d. Accumulate attention-weighted sum into the holographic memory.
#     4. L2-normalise the accumulated vector.
#
# User intention:
#   SMOOTH: the sinusoidal encoding is infinitely differentiable. The linear
#     projection and attention weights are also smooth. No discrete bins.
#   ADAPTIVE: PopUpMetaNetwork learns which positions matter and which
#     frequency set best captures the structure of the training data.
#   CLEAN: ToriEncoder has the same forward signature as HolographicEncoder.
#     The decoder, loss, and trainer are agnostic to which encoder is in use.
#     Swapping encoders requires no changes downstream.

from __future__ import annotations

import torch
from torch import Tensor, nn
from torch.nn.functional import normalize

from uhe.config import ToriEncoderConfig
from uhe.encoder.tori_encoding import PopUpMetaNetwork, tori_encode


class ToriEncoder(nn.Module):
    """Tori-based universal encoder.

    Maps any input tensor to a fixed-size unit-norm vector by encoding each
    scalar position onto a set of learned-frequency circles (tori) and
    accumulating an attention-weighted superposition.

    The PopUpMetaNetwork (the "meta" in the system) replaces scalar attention
    and owns the frequency set. It learns which positions and frequencies best
    separate the data distribution. All frequencies are structurally distinct
    through the cumsum architecture, not by a runtime check.

    Args:
        config: ToriEncoderConfig with num_tori, dim, and meta settings.
    """

    def __init__(self, config: ToriEncoderConfig) -> None:
        super().__init__()
        self._config = config

        # PopUpGraph meta-network: replaces attention in the TORI system and
        # decides the encoding pattern (frequency) for each torus.
        self.meta = PopUpMetaNetwork(
            num_tori=config.num_tori,
            min_delta=config.min_freq_delta,
            init_freq=config.init_freq,
        )

        # Linear projection: tori encoding space → output dimension.
        # Intention: the tori produce a (num_tori * 2)-dimensional vector per
        # position. The projection learns to embed that variable-size tori space
        # into the fixed encoder_dim so the decoder always sees the same shape
        # regardless of num_tori. This is the only learned linear transform
        # between the tori and the output — no hidden layers, no nonlinearity.
        # A single linear projection preserves the smoothness of the tori encoding
        # while allowing the model to orient the tori space in the output space.
        self.projection = nn.Linear(config.num_tori * 2, config.dim, bias=False)

        # Initialise projection with orthogonal columns to start with a well-
        # conditioned embedding. Intention: random init may project all tori
        # onto similar directions early in training, slowing frequency learning.
        # Orthogonal init gives each torus a distinct initial projection direction.
        nn.init.orthogonal_(self.projection.weight)

    @property
    def output_dim(self) -> int:
        return self._config.dim

    @property
    def num_tori(self) -> int:
        return self._config.num_tori

    def forward(self, x: Tensor) -> Tensor:
        """Encode any input tensor to a tori holographic vector.

        Args:
            x: Tensor of any shape (batch, ...) with values in [0, 1].
               Values outside [0, 1] are clamped — no error is raised.

        Returns:
            Tensor of shape (batch, dim) — unit-norm encoded vectors.
        """
        batch = x.shape[0]
        # Flatten to (batch, N) — universal: shape beyond batch dimension
        # does not matter. The encoder sees only the scalar values.
        flat = x.reshape(batch, -1).clamp(0.0, 1.0)
        N = flat.shape[1]

        # Step 1: get the current frequency set from PopUpMetaNetwork.
        # Intention: called once per forward pass so all chunks see the same
        # frequencies. The frequencies change each backward pass as the meta
        # network learns, but are consistent within a single forward pass.
        frequencies = self.meta.frequencies()  # (num_tori,)

        # Smooth active-count mask from the meta network's count head, expanded
        # from (num_tori,) to (num_tori*2,) to line up with the interleaved
        # (cos, sin) channels tori_encode produces. Computed once per forward so
        # every chunk sees the same mask. Intention: ADAPTIVE — the count head
        # decides how many tori carry signal; SMOOTH — tori past the active
        # count ramp off via sigmoid instead of being hard-dropped, so gradient
        # keeps reaching the count head and the cutoff is never discontinuous.
        channel_mask = self.meta.count_mask().repeat_interleave(2)  # (num_tori*2,)

        # Step 2: compute the global PopUpGraph meta normaliser by chunk.
        # Intention: TORI can handle very large raw file binaries because it
        # never materialises a full (batch, N) attention map. The normaliser is
        # still global across the whole sequence, so chunks are not local areas.
        step = self._config.chunk_size
        weight_total = torch.zeros(batch, 1, device=x.device, dtype=torch.float32)
        for start in range(0, N, step):
            end = min(start + step, N)
            scores = self.meta.attention_scores(flat[:, start:end])
            weight_total = weight_total + scores.sum(dim=1, keepdim=True)
        weight_total = weight_total.clamp(min=1e-8)

        # Step 3: chunk-wise tori accumulation.
        # Intention: mathematically identical to processing all N at once.
        # Chunking bounds peak memory at (batch, chunk_size, num_tori*2)
        # rather than (batch, N, num_tori*2).
        acc = torch.zeros(batch, self._config.dim, device=x.device, dtype=torch.float32)

        for start in range(0, N, step):
            end = min(start + step, N)
            sub_vals    = flat[:, start:end]                   # (batch, chunk)
            sub_weights = self.meta.attention_scores(sub_vals) / weight_total

            # Tori encoding: scalars → (cos, sin) pairs per torus, then gated by
            # the smooth count mask so tori past the active count contribute ~0.
            # (batch, chunk) → (batch, chunk, num_tori * 2)
            tori_vecs = tori_encode(sub_vals, frequencies) * channel_mask

            # Linear projection into the output dimension.
            # (batch, chunk, num_tori*2) → (batch, chunk, dim)
            # Intention: the projection is shared across all positions and all
            # chunks — one linear layer maps the tori space to output space.
            proj_vecs = self.projection(tori_vecs)  # (batch, chunk, dim)

            # Attention-weighted accumulation.
            # sub_weights: (batch, chunk) → (batch, chunk, 1) for broadcast.
            acc = acc + (proj_vecs * sub_weights.unsqueeze(-1)).sum(dim=1)

        # L2-normalise: keep the output on the unit hypersphere.
        return normalize(acc, dim=-1)
