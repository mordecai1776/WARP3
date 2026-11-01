# Path: APEX/Holographic Input/src/holographic_input/model.py
#
# Used by: trainer.py, analysis.py
# Uses:    pipeline.py, baseline.py, config.py
#
# Description:
#   Builds the complete model for either holographic or baseline mode by assembling
#   the chosen input pipeline with PopUpGraphModel (or FullCoreBlockModel) from the
#   adaptive-layers-attention package. The stem swap — replacing model.features with
#   the chosen pipeline and rebuilding model.level_zero to match — is the core
#   operation that connects the two projects.
#
# User intention:
#   Lets Andrew run holographic vs baseline experiments by changing one TOML flag
#   (holographic.enabled) while keeping the entire downstream adaptive graph model,
#   training loop, and analysis system identical. The stem-swap pattern ensures
#   PopUpGraphModel's internal architecture is not altered — only its input source.

from __future__ import annotations

import torch
from torch import nn

from adaptive_layers.model import (
    FullCoreBlockModel,
    PopUpGraphModel,
    ResidualFeatureExtractor,
    build_model,
    build_multi_head_model,
)

from holographic_input.baseline import BaselinePipeline
from holographic_input.config import ExperimentConfig
from holographic_input.pipeline import HolographicPipeline

# Re-export for co-training support — the trainer imports MultiHeadWrapper from here.
# MultiHeadWrapper is the same object as in the sibling project.
try:
    from adaptive_layers.model import MultiHeadWrapper
except ImportError:
    # Provide a minimal stand-in so imports don't crash if the class doesn't exist
    # in the installed version of adaptive-layers-attention. build_multi_head_model
    # is the preferred co-training entry point; MultiHeadWrapper is optional.
    MultiHeadWrapper = None  # type: ignore[assignment,misc]


def build_holographic_model(
    config: ExperimentConfig,
    num_classes: int,
) -> nn.Module:
    """Construct the full model with either holographic or baseline input stem.

    Builds a PopUpGraphModel (or FullCoreBlockModel for the static baseline) via
    the sibling project's build_model factory, then replaces its internal
    self.features (ResidualFeatureExtractor) with the chosen pipeline and rebuilds
    self.level_zero with the correct input dimension.

    The stem-swap approach means:
    - All PopUpGraphModel internals (node bank, masks, gates, classifier) are
      initialized by the standard factory — no duplication.
    - Only the input stem and the first projection layer change between modes.
    - The adaptive controller, grouping, and signal code are completely unaffected.

    Args:
        config:      full experiment config — holographic.enabled selects the mode.
        num_classes: number of output classes for the classifier head.

    Returns:
        nn.Module ready for training — PopUpGraphModel with swapped input stem.

    Intention: the single function Andrew calls to get a model for either condition.
    Everything downstream (trainer, adaptive controller, analysis) is identical.
    """
    # Step 1: build the base model via the sibling project's standard factory.
    # This initialises all internal buffers, masks, gates, and the classifier
    # with the correct node_bank_size and max_levels from config.graph.
    base_model = build_model(
        config.model,
        num_classes,
        graph_config=config.graph,
        grouping_config=config.grouping,
    )

    # Step 2: build the chosen input pipeline and determine its output dimension.
    if config.holographic.enabled:
        # Holographic mode: HDC pipeline — no conv stem, attention-weighted HDC.
        pipeline: nn.Module = HolographicPipeline(config.holographic)
        feature_dim: int = config.holographic.dim
    else:
        # Baseline mode: standard ResNet stem — mirrors the sibling project exactly.
        pipeline = BaselinePipeline(
            stage_widths=config.model.stage_widths,
            stage_blocks=config.model.stage_blocks,
            dropout=config.model.dropout,
        )
        feature_dim = pipeline.output_dim  # type: ignore[union-attr]

    # Step 3: swap the input stem.
    # PopUpGraphModel stores its feature extractor as self.features. Replacing it
    # with our pipeline gives the holographic or baseline representation to the
    # rest of the graph model without touching any other internals.
    base_model.features = pipeline
    base_model.feature_dim = feature_dim

    # Step 4: rebuild level_zero to match the new feature_dim.
    # level_zero is the first projection: (feature_dim → node_bank_size).
    # After the stem swap, feature_dim may differ from the original extractor's
    # output_dim (e.g. holographic dim=2048 vs ResNet output=128), so we must
    # replace level_zero or the matrix shapes will be wrong.
    node_bank_size = base_model.node_bank_size
    new_level_zero = nn.Linear(feature_dim, node_bank_size)
    # Initialize with kaiming_uniform to match PopUpGraphModel's convention for
    # its other weight matrices (level_weights).
    nn.init.kaiming_uniform_(new_level_zero.weight, a=5**0.5)
    nn.init.zeros_(new_level_zero.bias)
    base_model.level_zero = new_level_zero

    return base_model


def build_holographic_multi_head_model(
    config: ExperimentConfig,
    class_counts: list[int],
) -> nn.Module:
    """Build a multi-head (co-training) model with the chosen input pipeline.

    Analogous to build_holographic_model but uses build_multi_head_model from
    the sibling project. The stem swap and level_zero rebuild are identical.

    Args:
        config:       full experiment config.
        class_counts: number of classes per dataset in the co-training set.

    Returns:
        MultiHeadWrapper with swapped input stem.

    Intention: supports co-training experiments (multiple datasets simultaneously)
    with the holographic or baseline encoder. The wrapper's per-dataset heads are
    built by the sibling factory; only the stem differs.
    """
    base_model = build_multi_head_model(
        config.model,
        class_counts,
        graph_config=config.graph,
        grouping_config=config.grouping,
    )

    if config.holographic.enabled:
        pipeline = HolographicPipeline(config.holographic)
        feature_dim = config.holographic.dim
    else:
        pipeline = BaselinePipeline(
            stage_widths=config.model.stage_widths,
            stage_blocks=config.model.stage_blocks,
            dropout=config.model.dropout,
        )
        feature_dim = pipeline.output_dim  # type: ignore[union-attr]

    # Swap stem on the backbone inside the multi-head wrapper.
    backbone = getattr(base_model, "backbone", base_model)
    backbone.features = pipeline
    backbone.feature_dim = feature_dim

    node_bank_size = backbone.node_bank_size
    new_level_zero = nn.Linear(feature_dim, node_bank_size)
    nn.init.kaiming_uniform_(new_level_zero.weight, a=5**0.5)
    nn.init.zeros_(new_level_zero.bias)
    backbone.level_zero = new_level_zero

    return base_model
