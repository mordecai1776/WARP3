# Path: APEX/UHE/src/uhe/loss.py
#
# Used by: trainer.py
# Uses:    uhe/config.py, data/modalities.py
#
# Description:
#   Composite UHE loss combining three components:
#     - Content MSE   (primary signal -- % accuracy on the actual data values)
#     - Modality CE   (pass/fail -- did the decoder identify the data type?)
#     - Metadata MSE  (continuous regression -- how close are the format fields?)
#
#   Each component is weighted by the corresponding config weight.
#   Content is masked so padded positions (beyond real content length) do
#   not contribute to the gradient.
#
# User intention:
#   SMOOTH: all three loss terms are continuous differentiable functions.
#     No hard thresholds in the loss itself -- thresholds are applied only
#     in the metrics module for evaluation reporting.
#   CLEAN: the three components are computed and logged separately so the
#     trainer can track how each head is learning independently.
#   ADAPTIVE: the weights (content_weight, modality_weight, metadata_weight)
#     are config values. Changing them shifts the emphasis without code changes.

from __future__ import annotations

from dataclasses import dataclass

import torch
import torch.nn.functional as F
from torch import Tensor

from uhe.config import LossConfig


@dataclass
class LossComponents:
    """Breakdown of the UHE composite loss for per-component logging."""
    total: float
    content: float      # MSE on real content positions (primary signal)
    modality: float     # Cross-entropy on modality classification
    metadata: float     # MSE averaged over metadata fields


class UHELoss(torch.nn.Module):
    """Composite UHE reconstruction loss.

    Three components, each independently weighted:
      - content_loss:  MSE between predicted and true content values,
                       masked to real (non-padded) positions.
      - modality_loss: Cross-entropy between predicted modality logits
                       and true modality class indices.
      - metadata_loss: MSE between predicted metadata values (sigmoid
                       outputs in [0, 1]) and true normalised metadata fields.

    The total loss is the weighted sum:
        L = w_c * content + w_m * modality + w_meta * metadata

    Args:
        config: LossConfig with per-component weights and metadata tolerance.
    """

    def __init__(self, config: LossConfig) -> None:
        super().__init__()
        self._cfg = config

    def forward(
        self,
        modality_logits: Tensor,   # (batch, num_modalities)
        metadata_pred: Tensor,     # (batch, MAX_METADATA) -- sigmoid outputs in [0, 1]
        content_pred: Tensor,      # (batch, N) OR (batch, passes, N) for refinement
        modality_target: Tensor,   # (batch,) LongTensor
        metadata_target: Tensor,   # (batch, MAX_METADATA)
        content_target: Tensor,    # (batch, max_content_size)
        content_mask: Tensor,      # (batch, max_content_size) BoolTensor
    ) -> tuple[Tensor, LossComponents]:
        """Compute composite loss and return both the scalar and the breakdown.

        Args:
            modality_logits: Raw logits from the modality head.
            metadata_pred:   Sigmoid outputs from the metadata head in [0, 1].
            content_pred:    Sigmoid outputs from the content head in [0, 1].
            modality_target: Ground-truth modality class indices.
            metadata_target: Ground-truth normalised metadata values in [0, 1].
            content_target:  Ground-truth content values in [0, 1] (may be padded).
            content_mask:    True for real positions, False for padding.

        Returns:
            (total_loss, LossComponents) -- total_loss is the differentiable
            scalar; LossComponents holds detached floats for logging.
        """
        # ── Content reconstruction (MSE + L1) ──────────────────────────────
        # Mask out padded positions first (padding is 0.5 fill -- arbitrary), so
        # only real content positions contribute to the gradient.
        # Intention: MSE gives overall fidelity but mean-seeks and blurs; adding
        # an L1 term (penalises error linearly, doesn't over-reward the mean)
        # pulls reconstructions sharper. content_loss = MSE + w_l1 * L1, both
        # masked. SMOOTH: both terms are continuous; w_l1=0 recovers pure MSE.
        mask = content_mask.float()  # (batch, N)
        n_real = mask.sum().clamp(min=1.0)
        w_l1 = self._cfg.content_l1_weight
        if content_pred.dim() == 3:
            # Recurrent refinement: content_pred is (batch, passes, N). Deep
            # supervision — train EVERY pass against the target, later passes
            # weighted more (they should be the sharpest). This is "train it on
            # what it gets wrong as it makes the passes": each pass carries its
            # own gradient. SMOOTH: weights ramp linearly, no hard pass cutoff.
            passes = content_pred.shape[1]
            ramp = torch.arange(
                1, passes + 1, device=content_pred.device, dtype=content_pred.dtype
            )
            ramp = ramp / ramp.sum()  # increasing weights summing to 1
            content_loss = content_pred.new_zeros(())
            for k in range(passes):
                dk = content_pred[:, k] - content_target
                mse_k = ((dk ** 2) * mask).sum() / n_real
                l1_k = (dk.abs() * mask).sum() / n_real
                content_loss = content_loss + ramp[k] * (mse_k + w_l1 * l1_k)
        else:
            diff = content_pred - content_target
            content_mse = ((diff ** 2) * mask).sum() / n_real
            content_l1 = (diff.abs() * mask).sum() / n_real
            content_loss = content_mse + w_l1 * content_l1

        # ── Modality cross-entropy (pass/fail) ────────────────────────────
        # Intention: the decoder must identify the data type correctly before
        # it can meaningfully interpret the metadata or content. Modality
        # identification is a prerequisite for everything else -- hence the
        # separate pass/fail signal rather than folding it into content MSE.
        modality_loss = F.cross_entropy(modality_logits, modality_target)

        # ── Metadata MSE (continuous regression per field) ────────────────
        # MSE between sigmoid metadata predictions and true normalised values.
        # Intention: metadata fields (width, height, channels, etc.) are
        # continuous quantities normalised to [0, 1]. MSE treats each field
        # as a regression target -- gradient is proportional to the error,
        # so large deviations get stronger signal. MSE is AMP-safe and makes
        # no binary assumption about the targets (unlike BCE).
        metadata_loss = F.mse_loss(metadata_pred, metadata_target)

        # ── Weighted total ────────────────────────────────────────────────
        # Content is now the decoded IMAGE (pixels); masked MSE on it already
        # measures "did we reproduce a real, viewable image", so no separate
        # safe-image/header term is needed (removed 2026-05-31).
        total = (
            self._cfg.content_weight * content_loss
            + self._cfg.modality_weight * modality_loss
            + self._cfg.metadata_weight * metadata_loss
        )

        components = LossComponents(
            total=float(total.detach()),
            content=float(content_loss.detach()),
            modality=float(modality_loss.detach()),
            metadata=float(metadata_loss.detach()),
        )
        return total, components
