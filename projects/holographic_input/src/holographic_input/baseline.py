# Path: APEX/Holographic Input/src/holographic_input/baseline.py
#
# Used by: model.py
# Uses:    (none — imports from adaptive_layers.model)
#
# Description:
#   Implements BaselinePipeline — a thin wrapper around ResidualFeatureExtractor
#   from the adaptive-layers-attention package. Provides the standard torchvision
#   preprocessing baseline: conv stages → global avg pool → flat feature vector.
#   Exposes the same interface as HolographicPipeline so model.py can swap between
#   them without any other changes.
#
# User intention:
#   The baseline pipeline is the control condition in Andrew's experiment. It uses
#   the same feature extractor that the adaptive layers project uses, so any
#   accuracy difference between holographic and baseline modes is attributable
#   solely to the input encoding, not to the downstream model or training loop.

from __future__ import annotations

import torch
from torch import nn

from adaptive_layers.model import ResidualFeatureExtractor


class BaselinePipeline(nn.Module):
    """Standard preprocessing baseline: images → flat feature vector via ResNet stem.

    Wraps ResidualFeatureExtractor from the adaptive-layers-attention package.
    The output is a (batch, stage_widths[-1]) tensor — the standard feature
    representation used by PopUpGraphModel in the sibling project.

    This pipeline has no holographic encoding; it is the control condition.
    The downstream PopUpGraphModel is identical in both modes. Only the input
    stem (this class vs HolographicPipeline) changes between conditions.

    Intention: provides a fair comparison baseline. If holographic encoding
    outperforms BaselinePipeline on the same adaptive graph model, the encoding
    method is the cause — not differences in architecture, data, or training.
    """

    def __init__(
        self,
        stage_widths: list[int],
        stage_blocks: list[int],
        dropout: float,
    ) -> None:
        super().__init__()
        # ResidualFeatureExtractor: conv stem → residual stages → global avg pool.
        # output_dim = stage_widths[-1]; flat feature vector per image.
        self.features = ResidualFeatureExtractor(
            stage_widths=stage_widths,
            stage_blocks=stage_blocks,
            dropout=dropout,
        )

    @property
    def output_dim(self) -> int:
        # Downstream model reads this to set level_zero's input dimension.
        return self.features.output_dim

    def forward(self, images: torch.Tensor) -> torch.Tensor:
        """Extract features from a batch of images via the residual backbone.

        Args:
            images: float32 tensor of shape (batch, C, H, W), values in [0, 1]
                after torchvision normalization. Identical format to the holographic
                pipeline input — the byte conversion in HolographicPipeline is absent.

        Returns:
            Float32 tensor of shape (batch, stage_widths[-1]) — one feature per image.

        Intention: provides the flat feature vector that PopUpGraphModel.level_zero
        expects. The format is identical to HolographicPipeline.forward's output,
        allowing model.py to switch between pipelines by replacing self.features
        without modifying any other code path.
        """
        return self.features(images)
