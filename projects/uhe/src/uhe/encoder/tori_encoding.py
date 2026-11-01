# Path: APEX/UHE/src/uhe/encoder/tori_encoding.py
#
# Used by: encoder/tori_pipeline.py
# Uses:    adaptive_layers.config, adaptive_layers.model, uhe.overseer (+ torch)
#
# Description:
#   Core tori encoding primitives. Each "torus" in this system is a circle
#   (T¹) that maps a scalar value x ∈ [0, 1] to a 2D point (cos θ, sin θ)
#   via a learned frequency f: θ = 2π · f · x.
#
#   The "pole" is the reference point at x=0: (cos 0, sin 0) = (1, 0).
#   It simultaneously serves as the input anchor — x is measured as angular
#   displacement from the pole — and as the origin of the encoding space.
#   Nearby values produce nearby points on the circle; the periodicity wraps
#   smoothly so the encoding is continuous everywhere in [0, 1].
#
#   PopUpMetaNetwork is the single, unified meta model of the TORI system. It
#   uses the same PopUpGraphModel core as the main adaptive-layers network and
#   owns THREE decisions, which together are the TORI substitute for holo's
#   attention:
#     1. attention  — per-position scores (which positions matter).
#     2. frequency  — one positive offset per torus, cumsummed into an ordered
#                     series so every torus stays structurally distinct.
#     3. count      — how many of THIS model's built tori to actually use (a
#                     continuous active count the encoder consumes as a smooth
#                     mask). This is USAGE within a model of fixed capacity.
#
#   Note — two distinct count decisions exist; do not conflate them:
#     * This count head (here) chooses how much of an already-built model's
#       num_tori capacity carries signal, as a smooth in-forward mask.
#     * The sweep-level ToriCountMetaNetwork (uhe/tori_count.py) is separate and
#       still active: from sweep history it picks the num_tori CAPACITY the next
#       model is built with. It was NOT removed. The two operate at different
#       levels (usage-within-a-model vs. capacity-to-build) and coexist.
#
# User intention:
#   SMOOTH: the mapping x → (cos 2πfx, sin 2πfx) is infinitely differentiable.
#     Nearby inputs produce nearby encodings. No discrete bins or thresholds.
#     The active count is likewise a smooth, differentiable value masked with a
#     sigmoid ramp — never a hard integer cutoff.
#   ADAPTIVE: PopUpMetaNetwork learns attention scores, frequency offsets AND
#     how many tori to use from the data via gradient descent. No hand-tuned
#     frequency schedule or fixed count is required, and TORI does not use the
#     separate ScalarAttention MLP. There is no option to disable any of the
#     three heads — the encoder requires all of them to train properly.
#   CLEAN: frequencies are stored in sorted order (cumsum of positive deltas),
#     making the set easy to inspect, log, and compare across runs.

from __future__ import annotations

import math

import torch
import torch.nn.functional as F
from torch import Tensor, nn

from adaptive_layers.config import GraphConfig, GroupingConfig
from adaptive_layers.model import PopUpGraphModel
from uhe.overseer import attach_overseer_network

# ── PopUp meta-network ────────────────────────────────────────────────────────

def _build_scalar_popup_graph(
    *,
    output_dim: int,
    node_bank_size: int,
    max_levels: int,
) -> PopUpGraphModel:
    """Build a PopUpGraphModel for scalar meta-network work.

    The adaptive-layers PopUpGraphModel normally begins with a CNN feature
    extractor. TORI meta decisions are scalar, so this helper swaps that stem
    for Identity and rebuilds level_zero for one input feature.
    """
    graph_cfg = GraphConfig(
        node_bank_size=node_bank_size,
        initial_active_nodes=min(node_bank_size, max(4, node_bank_size // 2)),
        max_nodes=node_bank_size,
        max_levels=max_levels,
        push_node_strategy="first_member",
        connectivity_mode="previous_groups_only",
        test_level_limits=[max_levels],
    )
    model = PopUpGraphModel(
        stage_widths=[max(8, node_bank_size)],
        stage_blocks=[1],
        num_classes=output_dim,
        dropout=0.0,
        graph_config=graph_cfg,
        grouping_config=GroupingConfig(),
    )
    attach_overseer_network(model)
    model.features = nn.Identity()
    model.feature_dim = 1
    model.level_zero = nn.Linear(1, node_bank_size)
    nn.init.kaiming_uniform_(model.level_zero.weight, a=5**0.5)
    nn.init.zeros_(model.level_zero.bias)
    return model


class PopUpMetaNetwork(nn.Module):
    """PopUpGraph-based meta-network for the tori encoder.

    This module replaces ScalarAttention in the TORI path. It uses the main
    adaptive-layers PopUpGraphModel for three meta decisions:

    1. Per-position scalar scores, normalised into attention-like weights.
    2. Per-torus frequency deltas, cumsummed into an ordered frequency series.
    3. A single continuous active count in [1, num_tori] — how many tori to use.

    This gives:
        - TORI attention replacement uses the PopUpGraph core.
        - frequency_0 > 0
        - frequency_{i+1} > frequency_i
        - 1 <= active_count <= num_tori, learned, not hand-set
        - no separate MLP attention path and no separate count network in TORI

    Args:
        num_tori:  Tori CAPACITY (= number of distinct frequencies available).
                   The active count head decides how many of these are used.
        min_delta: Minimum spacing between consecutive frequencies. Prevents
                   frequencies from collapsing to nearly-identical values even
                   before training has established separation.
                   Intention: the floor is a design guarantee, not a clamp
                   applied after the fact. softplus always produces a value
                   above this floor, so the guarantee is unconditional.
        init_freq: Target frequency for torus 0 at initialization. Used to
                   bias the first graph output so frequencies start near
                   [init_freq, init_freq + delta, init_freq + 2*delta, ...].
        count_smoothing: Temperature of the smooth active-count mask. Larger =
                   gentler on/off ramp across tori; smaller = sharper.
                   Intention: SMOOTH — the count never becomes a hard cutoff.
        node_bank_size: Width of each PopUpGraph node bank.
        max_levels: Number of PopUpGraph levels in each meta graph.
    """

    def __init__(
        self,
        num_tori: int,
        min_delta: float = 0.5,
        init_freq: float = 1.0,
        count_smoothing: float = 1.0,
        node_bank_size: int = 64,
        max_levels: int = 2,
    ) -> None:
        super().__init__()
        if num_tori < 1:
            raise ValueError(f"num_tori must be >= 1, got {num_tori}.")
        self._num_tori = num_tori
        self._min_delta = min_delta
        # Temperature of the active-count mask. Floored so it can never be a
        # hard step (which would break differentiability of the count).
        self._count_temp = max(1e-3, float(count_smoothing))

        self.attention_graph = _build_scalar_popup_graph(
            output_dim=1,
            node_bank_size=node_bank_size,
            max_levels=max_levels,
        )
        self.frequency_graph = _build_scalar_popup_graph(
            output_dim=1,
            node_bank_size=node_bank_size,
            max_levels=max_levels,
        )
        # Count head: a third PopUpGraph that reads a single constant seed and
        # emits one scalar — the active count. It is the same core as the other
        # two heads, so the whole meta is one unified model. Intention: ADAPTIVE
        # — the count is learned by the same network family as the encoding.
        self.count_graph = _build_scalar_popup_graph(
            output_dim=1,
            node_bank_size=node_bank_size,
            max_levels=max_levels,
        )

        seeds = torch.linspace(0.0, 1.0, steps=num_tori).unsqueeze(-1)
        self.register_buffer("frequency_seeds", seeds)
        # A single constant input for the count head. Registered as a buffer so
        # it moves with .to(device) and is saved/loaded with the module.
        self.register_buffer("count_seed", torch.ones(1, 1))

        self._initialise_frequency_head(init_freq=init_freq, min_delta=min_delta)
        # Start near full capacity so reconstruction is not crippled at init;
        # the count can then smoothly fall as the meta learns it needs fewer.
        self._initialise_count_head(start_fraction=0.99)

    def _initialise_frequency_head(self, *, init_freq: float, min_delta: float) -> None:
        """Bias the frequency graph toward the old sensible starting spread."""
        first_target = max(init_freq - min_delta, 1e-3)
        rest_target = max(1.0 - min_delta, 1e-3)

        def _inv_softplus(y: float) -> float:
            return math.log(math.exp(y) - 1.0)

        with torch.no_grad():
            self.frequency_graph.classifier.weight.zero_()
            bias = _inv_softplus(rest_target)
            self.frequency_graph.classifier.bias.fill_(bias)
            first_bias = _inv_softplus(first_target)
            if self._num_tori == 1:
                self.frequency_graph.classifier.bias.fill_(first_bias)

    def _initialise_count_head(self, *, start_fraction: float) -> None:
        """Bias the count graph so active_count() ≈ start_fraction · num_tori.

        Mirrors _initialise_frequency_head: the classifier weight is zeroed and
        the bias is set so the count head emits a sensible starting value before
        any data is seen. active_count() maps the raw scalar through a sigmoid
        into [1, num_tori]; here we invert that mapping to find the bias that
        lands on the requested fraction of full capacity.

        Intention: ADAPTIVE — the count is learned, but it must START near full
        capacity so reconstruction is not crippled at init. It can then fall
        smoothly as the meta learns it needs fewer tori. SMOOTH — nothing here
        rounds to an integer; the start point is a real value.
        """
        with torch.no_grad():
            self.count_graph.classifier.weight.zero_()
            if self._num_tori == 1:
                # One torus is always the whole capacity; the head is a no-op.
                self.count_graph.classifier.bias.zero_()
                return
            target_count = start_fraction * self._num_tori
            # Fraction the sigmoid must emit so 1 + frac·(num_tori-1) == count.
            target_frac = (target_count - 1.0) / (self._num_tori - 1.0)
            target_frac = min(max(target_frac, 1e-3), 1.0 - 1e-3)
            raw = math.log(target_frac / (1.0 - target_frac))  # inverse sigmoid
            self.count_graph.classifier.bias.fill_(raw)

    @property
    def num_tori(self) -> int:
        return self._num_tori

    def attention_weights(self, values: Tensor) -> Tensor:
        """Compute normalised PopUpGraph meta weights for scalar positions."""
        weights = self.attention_scores(values)
        return weights / weights.sum(dim=-1, keepdim=True).clamp(min=1e-8)

    def attention_scores(self, values: Tensor) -> Tensor:
        """Compute unnormalised smooth PopUpGraph meta scores."""
        batch, seq_len = values.shape
        logits = self.attention_graph(values.reshape(-1, 1)).reshape(batch, seq_len)
        return torch.sigmoid(logits)

    def frequencies(self) -> Tensor:
        """Compute the current ordered frequency tensor from PopUpGraph output.

        Returns:
            Tensor of shape (num_tori,) - strictly increasing frequencies.

        Intention: gradients flow through the PopUpGraph frequency head, so the
        tori pattern is learned by the same core network family as the rest of
        the system.
        """
        seeds = self.frequency_seeds.to(
            device=next(self.frequency_graph.parameters()).device,
            dtype=next(self.frequency_graph.parameters()).dtype,
        )
        raw = self.frequency_graph(seeds).squeeze(-1)
        deltas = F.softplus(raw) + self._min_delta
        return torch.cumsum(deltas, dim=0)

    def active_count(self) -> Tensor:
        """Continuous number of active tori, a scalar in [1, num_tori].

        The count head reads its constant seed and emits one raw scalar, which a
        sigmoid squashes into (0, 1) and then rescales to [1, num_tori]. The
        result is a real value — never rounded — so the count stays
        differentiable end to end.

        Intention: ADAPTIVE — produced by the same PopUpGraph family as the
        attention and frequency heads, so "how many tori" is learned, not set.
        SMOOTH — bounded and continuous, with at least one torus always active.
        """
        params = next(self.count_graph.parameters())
        seed = self.count_seed.to(device=params.device, dtype=params.dtype)
        raw = self.count_graph(seed).reshape(())
        frac = torch.sigmoid(raw)
        return 1.0 + frac * (self._num_tori - 1)

    def count_mask(self) -> Tensor:
        """Smooth per-torus on/off ramp of shape (num_tori,).

        Torus i is weighted sigmoid((k - i) / temp), where k = active_count().
        Tori below the active count sit near 1, tori above it ramp toward 0, and
        the boundary is a differentiable slope whose sharpness is set by
        count_smoothing.

        Intention: SMOOTH — this is the TORI substitute for a hard integer
        cutoff. Lowering the count never drops a torus discontinuously; it just
        slides the ramp, so gradients keep flowing to every torus and to the
        count head itself.
        """
        k = self.active_count()
        idx = torch.arange(self._num_tori, device=k.device, dtype=k.dtype)
        return torch.sigmoid((k - idx) / self._count_temp)


# Backwards-compatible alias for older checkpoints/imports.
MetaPatternNetwork = PopUpMetaNetwork


# ── Core tori encoding function ───────────────────────────────────────────────

def tori_encode(values: Tensor, frequencies: Tensor) -> Tensor:
    """Encode scalar values onto a set of circles via sinusoidal projection.

    For each value x and frequency f_i, the encoding is:
        (cos(2π · f_i · x),  sin(2π · f_i · x))

    The pole — the reference point at x=0 — maps to (1, 0) for every torus,
    since cos(0)=1 and sin(0)=0. Each value x is then the angular displacement
    from the pole, scaled by frequency f_i. Higher frequencies give finer
    angular resolution at the cost of shorter periodicity.

    Args:
        values:      Tensor of shape (batch, seq_len) — scalar values in [0, 1].
        frequencies: Tensor of shape (num_tori,) — distinct learned frequencies.

    Returns:
        Tensor of shape (batch, seq_len, num_tori * 2) — interleaved (cos, sin)
        pairs, one pair per torus per position. The interleaving order is:
            [cos_f0, sin_f0, cos_f1, sin_f1, ..., cos_fN, sin_fN]
        Intention: interleaving keeps each torus's (cos, sin) pair adjacent in
        memory, which is natural for the projection layer that follows.
    """
    # angles: (batch, seq_len, num_tori)
    # Expand values to (batch, seq_len, 1) and frequencies to (1, 1, num_tori)
    # so that every (batch, position) gets all num_tori angles simultaneously.
    angles = 2.0 * math.pi * values.unsqueeze(-1) * frequencies.unsqueeze(0).unsqueeze(0)

    cos_enc = torch.cos(angles)  # (batch, seq_len, num_tori)
    sin_enc = torch.sin(angles)  # (batch, seq_len, num_tori)

    # Interleave cos/sin: stack on a new last dim then reshape.
    # (batch, seq_len, num_tori, 2) → (batch, seq_len, num_tori * 2)
    enc = torch.stack([cos_enc, sin_enc], dim=-1)
    batch, seq_len, num_tori, _ = enc.shape
    return enc.reshape(batch, seq_len, num_tori * 2)
