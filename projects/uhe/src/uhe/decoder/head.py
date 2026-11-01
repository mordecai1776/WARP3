# Path: APEX/UHE/src/uhe/decoder/head.py
#
# Used by: uhe/model.py
# Uses:    uhe/config.py, data/modalities.py
#
# Description:
#   Decoder output head. Takes the PopUpGraph feature vector and projects it
#   to three separate prediction targets:
#     - Modality logits  (for cross-entropy loss -- pass/fail)
#     - Metadata values  (for MSE loss -- continuous [0, 1] probabilities)
#     - Content values   (for MSE loss -- pixel reconstruction accuracy)
#
# User intention:
#   CLEAN: three separate heads from the backbone feature vector.
#     Each head owns exactly one output type. No entanglement.
#   SMOOTH: both metadata and content outputs use sigmoid to stay in [0, 1]
#     without hard clipping. MSE loss over sigmoid outputs is AMP-safe and
#     treats all fields as continuous values -- no binary assumption.
#   ADAPTIVE: head sizes and structure come entirely from config.
#     num_modalities, max_metadata_size, max_content_size control capacity.
#     stage_widths controls how the content head expands from the graph
#     bottleneck to pixel space -- the graph stays compact, the MLP fans out.
#
#   CONTENT HEAD DESIGN:
#     The PopUpGraph output (node_bank_size * max_levels, e.g. 256*4 = 1024)
#     is a compact representational bottleneck. A single Linear from 1024 to
#     27648 is a 56M-parameter wall that dwarfs the graph entirely (95% of
#     total params). Instead, stage_widths are used as a graduated expansion
#     ladder: graph_out → stage_widths[0] → stage_widths[1] → … → max_content_size.
#     This keeps the graph as the bottleneck (matching the tested config ratio
#     of ~102:1) and distributes learning capacity through multiple layers
#     rather than concentrating it in one enormous projection.

from __future__ import annotations

from torch import Tensor, nn

from uhe.config import DecoderConfig


class DecoderHead(nn.Module):
    """Three-way output head for the UHE decoder.

    Projects a backbone feature vector to:
      - Modality logits    (num_modalities,)   -- raw logits for cross-entropy.
      - Metadata values    (max_metadata_size,) -- sigmoid outputs in [0, 1] for MSE.
      - Content values     (max_content_size,)  -- sigmoid outputs in [0, 1] for MSE.

    The content head expands through stage_widths as an intermediate ladder
    so the graph output remains the representational bottleneck.

    Args:
        in_features:  Size of the backbone output vector (node_bank_size * max_levels).
        config:       DecoderConfig (num_modalities, max_metadata_size, max_content_size,
                      stage_widths).
    """

    def __init__(self, in_features: int, config: DecoderConfig) -> None:
        super().__init__()

        # Modality classification head.
        # Intention: raw logits -- cross-entropy loss applies its own softmax.
        # Single linear because classification does not need expansion capacity.
        self.modality_head = nn.Linear(in_features, config.num_modalities)

        # Metadata regression head.
        # Intention: sigmoid output to keep predictions in [0, 1], matching
        # the normalised metadata targets (width, height, channels, format, etc.).
        # MSE is AMP-safe and correct for continuous targets -- no binary assumption,
        # no numerically fragile log operations.
        # Single linear because metadata is a small, dense feature space (32 values).
        self.metadata_head = nn.Sequential(
            nn.Linear(in_features, config.max_metadata_size),
            nn.Sigmoid(),
        )

        # Content reconstruction head (multi-layer expansion ladder).
        # Intention: the graph bottleneck is compact (e.g. 1024-dim). A single
        # Linear to 27648 (pixel space) would hold 56M params -- 95% of all model
        # parameters, completely overshadowing the graph. Instead, stage_widths
        # defines a graduated fan-out:
        #   in_features → stage_widths[0] → stage_widths[1] → … → max_content_size
        # Each stage is a Linear + ReLU (interior) or Linear + Sigmoid (final).
        # This distributes capacity across layers and keeps the graph as the
        # actual representational bottleneck, matching the tested-config ratio
        # of graph_out/output ≈ 102:1.
        content_layers: list[nn.Module] = []
        current = in_features
        for width in config.stage_widths:
            # Intention: each interior stage is a Linear projection followed by
            # ReLU activation. ReLU keeps gradients flowing without saturation
            # between stages. SMOOTH: no hard gating -- each neuron contributes
            # proportionally to its activation magnitude.
            content_layers.append(nn.Linear(current, width))
            content_layers.append(nn.ReLU())
            current = width
        # Final projection to pixel space with sigmoid to clamp outputs in [0, 1].
        content_layers.append(nn.Linear(current, config.max_content_size))
        content_layers.append(nn.Sigmoid())
        self.content_head = nn.Sequential(*content_layers)

    def forward(
        self, features: Tensor
    ) -> tuple[Tensor, Tensor, Tensor]:
        """Project backbone features to all three output targets.

        Args:
            features: Tensor of shape (batch, in_features).

        Returns:
            modality_logits:  (batch, num_modalities)    -- raw logits for cross-entropy.
            metadata_pred:    (batch, max_metadata_size) -- sigmoid outputs in [0, 1].
            content_pred:     (batch, max_content_size)  -- sigmoid outputs in [0, 1].
        """
        modality_logits = self.modality_head(features)
        metadata_pred = self.metadata_head(features)
        content_pred = self.content_head(features)
        return modality_logits, metadata_pred, content_pred
