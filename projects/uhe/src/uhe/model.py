# Path: APEX/UHE/src/uhe/model.py
#
# Used by: trainer.py, trainer_alternating.py, sweep_tori.py, cli.py
# Uses:    encoder/pipeline.py, encoder/tori_pipeline.py, decoder/head.py,
#          uhe/config.py,
#          adaptive_layers.model (PopUpGraphModel)
#          adaptive_layers.adaptive (build_adaptive_controller)
#
# Description:
#   Full UHE model: HolographicEncoder → PopUpGraph backbone → DecoderHead.
#
#   Integration pattern mirrors build_holographic_model in the Holographic
#   Input project:
#     1. Build a PopUpGraphModel via adaptive_layers.
#     2. Replace model.features with nn.Identity() — the encoder already
#        produces a feature vector; no CNN preprocessing is needed.
#     3. Rebuild model.level_zero to accept encoder.output_dim inputs.
#     4. Replace model.classifier with DecoderHead (three-way output).
#
#   Because model.classifier is not an nn.Linear, the PopUpGraph forward
#   pass takes the full stacked-activations path (not the index-select
#   optimisation path). DecoderHead receives a (batch, node_bank_size *
#   max_levels) tensor and routes it to modality / metadata / content heads.
#
# User intention:
#   The PopUpGraph is the universal decoder. It grows its own topology to
#   learn the inverse mapping from holographic vectors back to binary data.
#   This is the same network used in the main project — consistent across
#   the APEX stack. The UHE trains it as a decoder; the main project uses
#   it as a classifier. Same graph, different role.

from __future__ import annotations

from copy import deepcopy
from dataclasses import replace

import torch
import torch.nn.functional as F
from torch import Tensor, nn

from adaptive_layers.config import GraphConfig, GroupingConfig
from adaptive_layers.model import PopUpGraphModel

from uhe.config import DecoderConfig, EncoderConfig, ToriEncoderConfig, UHEConfig
from uhe.decoder.head import DecoderHead
from uhe.encoder.pipeline import HolographicEncoder
from uhe.encoder.tori_pipeline import ToriEncoder
from uhe.overseer import attach_overseer_network


# ── Recurrent refinement (Stage 1a) ───────────────────────────────────────────

class ReconFeedback(nn.Module):
    """Embed the previous-pass reconstruction back into encoder-dim space.

    Intention (graph re-fire): each refinement pass re-runs the whole PopUpGraph,
    but conditioned on what it produced last pass. The flat reconstruction (tens
    of thousands of values) is average-pooled to a small fixed-size code so the
    feedback stays cheap and shape-agnostic, then projected to encoder_dim and
    ADDED to the holographic vector before the graph re-fires.

    Zero-initialised projection: at init feedback(·)=0, so the first pass — and
    the model on step 0 — is identical to the single-pass model. The feedback is
    learned up from zero, so turning on refinement can never make it worse at
    the start; the graph only starts using its own prior output once that helps.
    """

    def __init__(self, dim: int, pool: int = 256) -> None:
        super().__init__()
        self._pool = pool
        self.proj = nn.Linear(pool, dim)
        nn.init.zeros_(self.proj.weight)
        nn.init.zeros_(self.proj.bias)

    def forward(self, recon: Tensor) -> Tensor:
        # recon: (batch, N) in [0, 1] → fixed code (batch, pool) → (batch, dim).
        code = F.adaptive_avg_pool1d(recon.unsqueeze(1), self._pool).squeeze(1)
        return self.proj(code)


def _recurrent_decode(
    encoder: nn.Module,
    backbone: PopUpGraphModel,
    feedback: ReconFeedback,
    raw_binary: Tensor,
    passes: int,
    max_content_size: int,
) -> tuple[Tensor, Tensor, Tensor]:
    """Encode once, then re-fire the graph `passes` times, each pass conditioned
    on the previous reconstruction.

    Returns (modality, metadata, content_passes) where content_passes has shape
    (batch, passes, max_content_size). The final pass is the reconstruction;
    earlier passes are retained for deep supervision (the loss trains every pass
    against the target). Gradient flows through all passes (backprop-through-
    time), so the model is trained on the error it still leaves at each pass.

    The encoder runs ONCE (the input bytes are fixed — binary-input invariant
    preserved); only the graph + head re-fire, so the node gating re-evaluates
    with refined information each pass.
    """
    vec = encoder(raw_binary)                       # (batch, dim) — ONE encode
    batch = raw_binary.shape[0]
    recon = torch.full(
        (batch, max_content_size), 0.5, device=raw_binary.device, dtype=vec.dtype
    )
    outs: list[Tensor] = []
    modality = metadata = None
    for _ in range(max(1, int(passes))):
        graph_in = vec + feedback(recon)            # condition on previous pass
        modality, metadata, recon = backbone(graph_in)  # re-fire graph + head
        outs.append(recon)
    content_passes = torch.stack(outs, dim=1)       # (batch, passes, N)
    return modality, metadata, content_passes


# ── Model builder ────────────────────────────────────────────────────────────

def build_uhe_model(config: UHEConfig) -> "UHEModel":
    """Build the full UHE model from config.

    Steps:
      1. Build the HolographicEncoder (attention + HDC pipeline).
      2. Build a PopUpGraphModel with dummy stage_widths (CNN replaced next).
      3. Swap model.features → nn.Identity() (holographic vector is input).
      4. Rebuild level_zero for encoder.output_dim inputs.
      5. Set model.classifier → DecoderHead (three-way output).

    Returns:
        UHEModel wrapping encoder + backbone + head.
    """
    encoder = HolographicEncoder(config.encoder)
    encoder_dim = encoder.output_dim

    # Build the PopUpGraph backbone via adaptive_layers.
    # stage_widths / stage_blocks are used by the CNN feature extractor —
    # we replace that extractor below, so their exact values don't matter.
    # We use a minimal ResNet stub so the model constructs without error.
    # Intention: the backbone is valid from the first forward pass onward;
    # we just immediately override the input stem.
    graph_cfg = GraphConfig(
        node_bank_size=config.decoder.node_bank_size,
        initial_active_nodes=config.decoder.initial_active_nodes,
        max_nodes=config.decoder.max_nodes,
        max_levels=config.decoder.max_levels,
        push_node_strategy="first_member",
        connectivity_mode="previous_groups_only",
        test_level_limits=[config.decoder.max_levels],
    )
    grouping_cfg = GroupingConfig()

    # Dummy output size for the original classifier — overridden below.
    _dummy_num_classes = 2
    backbone = PopUpGraphModel(
        stage_widths=config.decoder.stage_widths,
        stage_blocks=[1] * len(config.decoder.stage_widths),
        num_classes=_dummy_num_classes,
        dropout=config.decoder.dropout,
        graph_config=graph_cfg,
        grouping_config=grouping_cfg,
    )
    attach_overseer_network(backbone, config.overseer)

    # ── Stem swap ─────────────────────────────────────────────────────────
    # Replace the CNN feature extractor with nn.Identity().
    # The holographic encoder output is already a (batch, encoder_dim)
    # feature vector — no further spatial processing is needed.
    backbone.features = nn.Identity()
    backbone.feature_dim = encoder_dim

    # Rebuild level_zero to accept encoder_dim inputs.
    # Intention: level_zero is the first projection in the graph
    # (feature_dim → node_bank_size). After swapping the feature extractor,
    # feature_dim changes from the CNN output dim to encoder_dim.
    # Failing to rebuild it would leave a mismatched linear layer.
    node_bank_size = graph_cfg.node_bank_size
    new_level_zero = nn.Linear(encoder_dim, node_bank_size)
    nn.init.kaiming_uniform_(new_level_zero.weight, a=5**0.5)
    nn.init.zeros_(new_level_zero.bias)
    backbone.level_zero = new_level_zero

    # ── Decoder head ─────────────────────────────────────────────────────
    # Replace the dummy Linear classifier with DecoderHead.
    # DecoderHead accepts (batch, node_bank_size * max_levels) — the full
    # stacked activations that the PopUpGraph produces when classifier is
    # not an nn.Linear (disabling the index-select optimisation).
    in_features = node_bank_size * graph_cfg.max_levels
    head = DecoderHead(in_features=in_features, config=config.decoder)
    backbone.classifier = head
    backbone.num_classes = _dummy_num_classes  # unused after head swap

    return UHEModel(encoder=encoder, backbone=backbone, config=config)


def rebuild_uhe_model(
    config: UHEConfig,
    snapshot: dict,
    head_state: dict,
) -> "UHEModel":
    """Rebuild UHE model from a growth snapshot (used by adaptive controller).

    Mirrors the rebuild logic in the Holographic Input trainer. Called when
    the adaptive controller requests a model expansion (add_node / push_node).

    Args:
        config:       Current UHEConfig (may have updated graph settings).
        snapshot:     PopUpGraphModel growth snapshot dict.
        head_state:   DecoderHead state_dict for weight transfer.

    Returns:
        New UHEModel with the snapshot state loaded.
    """
    model = build_uhe_model(config)
    encoder_state = snapshot.pop("encoder_state", None)
    snapshot.pop("head_state", None)
    model.backbone.load_growth_state(snapshot)
    model.backbone.classifier.load_state_dict(head_state)
    if encoder_state:
        model.encoder.load_state_dict(encoder_state)
    return model


# ── UHEModel ─────────────────────────────────────────────────────────────────

class UHEModel(nn.Module):
    """Full UHE: encoder → PopUpGraph → three-way decoder head.

    Forward pass:
        raw_binary (batch, N)
          → HolographicEncoder → holo_vec (batch, encoder_dim)
          → PopUpGraph backbone → stacked_features (batch, bank * levels)
          → DecoderHead → (modality_logits, metadata_pred, content_pred)

    Attributes:
        encoder:  HolographicEncoder.
        backbone: PopUpGraphModel with swapped stem and decoder head.
        config:   The UHEConfig used to construct this model.
    """

    supports_compile = False  # backbone has dynamic topology — no compile

    def __init__(
        self,
        encoder: HolographicEncoder,
        backbone: PopUpGraphModel,
        config: UHEConfig,
    ) -> None:
        super().__init__()
        self.encoder = encoder
        self.backbone = backbone
        self.config = config
        # Recurrent-refinement feedback (zero-init → first pass == single-pass).
        self.feedback = ReconFeedback(config.encoder.dim)

    def forward(self, raw_binary: Tensor) -> tuple[Tensor, Tensor, Tensor]:
        """Encode once, then re-fire the graph over refine_passes refinement passes.

        Args:
            raw_binary: FloatTensor (batch, N) — flat binary from BinaryFrame.

        Returns:
            modality_logits: (batch, num_modalities) — from the final pass.
            metadata_pred:   (batch, MAX_METADATA)   — from the final pass.
            content_passes:  (batch, refine_passes, max_content_size) — every
                             pass's reconstruction; the last is the final image,
                             the earlier ones feed deep supervision in the loss.
        """
        return _recurrent_decode(
            self.encoder, self.backbone, self.feedback, raw_binary,
            self.config.decoder.refine_passes,
            self.config.decoder.max_content_size,
        )

    def snapshot_growth_state(self) -> dict:
        """Capture backbone growth state for checkpoint/rebuild."""
        snap = self.backbone.snapshot_growth_state()
        snap["head_state"] = deepcopy(self.backbone.classifier.state_dict())
        snap["encoder_state"] = deepcopy(self.encoder.state_dict())
        return snap

    def load_growth_state(self, snapshot: dict) -> None:
        """Restore backbone growth state from a snapshot."""
        head_state = snapshot.pop("head_state", {})
        encoder_state = snapshot.pop("encoder_state", None)
        self.backbone.load_growth_state(snapshot)
        if head_state:
            self.backbone.classifier.load_state_dict(head_state)
        if encoder_state:
            self.encoder.load_state_dict(encoder_state)


# ── Tori model ────────────────────────────────────────────────────────────────

def _build_backbone(
    decoder_cfg: DecoderConfig,
    encoder_dim: int,
    overseer_cfg=None,
) -> PopUpGraphModel:
    """Shared helper: build a PopUpGraph backbone for the given encoder_dim.

    Intention: identical backbone construction used for both HolographicEncoder
    and ToriEncoder so architectural differences between the two models are
    limited to the encoder alone — the decoder topology is the same for both.
    This is required for a fair head-to-head comparison in the sweep.
    """
    graph_cfg = GraphConfig(
        node_bank_size=decoder_cfg.node_bank_size,
        initial_active_nodes=decoder_cfg.initial_active_nodes,
        max_nodes=decoder_cfg.max_nodes,
        max_levels=decoder_cfg.max_levels,
        push_node_strategy="first_member",
        connectivity_mode="previous_groups_only",
        test_level_limits=[decoder_cfg.max_levels],
    )
    grouping_cfg = GroupingConfig()
    _dummy_num_classes = 2
    backbone = PopUpGraphModel(
        stage_widths=decoder_cfg.stage_widths,
        stage_blocks=[1] * len(decoder_cfg.stage_widths),
        num_classes=_dummy_num_classes,
        dropout=decoder_cfg.dropout,
        graph_config=graph_cfg,
        grouping_config=grouping_cfg,
    )
    attach_overseer_network(backbone, overseer_cfg)
    backbone.features = nn.Identity()
    backbone.feature_dim = encoder_dim
    node_bank_size = graph_cfg.node_bank_size
    new_level_zero = nn.Linear(encoder_dim, node_bank_size)
    nn.init.kaiming_uniform_(new_level_zero.weight, a=5 ** 0.5)
    nn.init.zeros_(new_level_zero.bias)
    backbone.level_zero = new_level_zero
    in_features = node_bank_size * graph_cfg.max_levels
    head = DecoderHead(in_features=in_features, config=decoder_cfg)
    backbone.classifier = head
    backbone.num_classes = _dummy_num_classes
    return backbone


def build_tori_uhe_model(config: UHEConfig, num_tori: int | None = None) -> "ToriUHEModel":
    """Build a ToriUHEModel from config.

    Args:
        config:    Full UHEConfig. Tori-specific settings come from config.tori_encoder.
        num_tori:  Override for num_tori (used by the sweep runner to build
                   multiple models with different tori counts from one config).
                   If None, uses config.tori_encoder.num_tori.

    Returns:
        ToriUHEModel wrapping ToriEncoder + PopUpGraph backbone + DecoderHead.
    """
    from dataclasses import replace as _replace

    # Override num_tori if the sweep supplies a specific value.
    tori_cfg = config.tori_encoder
    if num_tori is not None:
        tori_cfg = _replace(tori_cfg, num_tori=num_tori)

    # The tori encoder's output dim must match the holo encoder's dim so the
    # shared decoder head always sees the same vector shape.
    # Intention: dim is the single coupling point between encoder and decoder.
    # Changing num_tori does not change dim — the projection layer absorbs it.
    tori_cfg = _replace(tori_cfg, dim=config.encoder.dim)

    encoder = ToriEncoder(tori_cfg)
    encoder_dim = encoder.output_dim
    backbone = _build_backbone(config.decoder, encoder_dim, config.overseer)

    return ToriUHEModel(encoder=encoder, backbone=backbone, config=config, tori_cfg=tori_cfg)


class ToriUHEModel(nn.Module):
    """Full UHE model with ToriEncoder: tori encoder → PopUpGraph → three-way head.

    Identical forward interface to UHEModel. The only difference is the encoder
    module — ToriEncoder replaces HolographicEncoder. The backbone and decoder
    head are architecturally identical to those used in UHEModel, enabling
    direct comparison between the two encoding strategies.

    Forward pass:
        raw_binary (batch, N)
          → ToriEncoder → tori_vec (batch, encoder_dim)
          → PopUpGraph backbone → stacked_features (batch, bank * levels)
          → DecoderHead → (modality_logits, metadata_pred, content_pred)

    Attributes:
        encoder:   ToriEncoder (with MetaPatternNetwork).
        backbone:  PopUpGraphModel with swapped stem and decoder head.
        config:    Full UHEConfig.
        tori_cfg:  The ToriEncoderConfig actually used (may differ from
                   config.tori_encoder if num_tori was overridden by the sweep).
    """

    supports_compile = False  # backbone has dynamic topology — no compile

    def __init__(
        self,
        encoder: ToriEncoder,
        backbone: PopUpGraphModel,
        config: UHEConfig,
        tori_cfg: ToriEncoderConfig,
    ) -> None:
        super().__init__()
        self.encoder = encoder
        self.backbone = backbone
        self.config = config
        self.tori_cfg = tori_cfg
        # Recurrent-refinement feedback (zero-init → first pass == single-pass).
        self.feedback = ReconFeedback(config.encoder.dim)

    def forward(self, raw_binary: Tensor) -> tuple[Tensor, Tensor, Tensor]:
        """Encode once, then re-fire the graph over refine_passes refinement passes.

        Returns:
            modality_logits: (batch, num_modalities)        — final pass.
            metadata_pred:   (batch, MAX_METADATA)           — final pass.
            content_passes:  (batch, refine_passes, max_content_size) — all passes
                             (last = final image; earlier feed deep supervision).
        """
        return _recurrent_decode(
            self.encoder, self.backbone, self.feedback, raw_binary,
            self.config.decoder.refine_passes,
            self.config.decoder.max_content_size,
        )

    def snapshot_growth_state(self) -> dict:
        snap = self.backbone.snapshot_growth_state()
        snap["head_state"] = deepcopy(self.backbone.classifier.state_dict())
        snap["encoder_state"] = deepcopy(self.encoder.state_dict())
        snap["num_tori"] = self.tori_cfg.num_tori
        return snap

    def load_growth_state(self, snapshot: dict) -> None:
        head_state = snapshot.pop("head_state", {})
        encoder_state = snapshot.pop("encoder_state", None)
        snapshot.pop("num_tori", None)
        self.backbone.load_growth_state(snapshot)
        if head_state:
            self.backbone.classifier.load_state_dict(head_state)
        if encoder_state:
            self.encoder.load_state_dict(encoder_state)
