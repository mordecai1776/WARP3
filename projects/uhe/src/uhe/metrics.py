# Path: APEX/UHE/src/uhe/metrics.py
#
# Used by: trainer.py
# Uses:    uhe/config.py, data/modalities.py
#
# Description:
#   Evaluation metrics for the UHE reconstruction task. Three components
#   matching the three loss terms:
#     - modality_accuracy:       pass/fail -- did the decoder get the type right?
#     - metadata_field_accuracy: pass/fail per field -- within tolerance?
#     - content_pct:             percentage of content positions reconstructed
#                                within the specified tolerance.
#
# User intention:
#   The metrics are threshold-based for human-readable reporting, even though
#   the loss is smooth. The loss trains the model; the metrics evaluate it.
#   Thresholds are config values -- tightening them raises the bar without
#   changing the training objective.

from __future__ import annotations

import math
from dataclasses import dataclass

import torch
from torch import Tensor

from uhe.config import LossConfig


def _psnr_from_mse(mse: float) -> float:
    """Peak signal-to-noise ratio (dB) for [0, 1] data (MAX=1). Higher is better.

    Intention: content_pct (within ±tolerance) is a blunt threshold; PSNR is the
    standard image-quality measure and moves smoothly with small MSE gains, so
    real progress is visible even when content_pct has not crossed its step.
    Capped at 99 dB as mse → 0 to avoid a divide-by-zero spike.
    """
    if mse <= 1e-12:
        return 99.0
    return float(10.0 * math.log10(1.0 / mse))


@dataclass
class UHEMetrics:
    """Per-batch evaluation metrics for the UHE reconstruction task."""
    modality_accuracy: float    # fraction of samples with correct modality (pass/fail)
    metadata_accuracy: float    # fraction of metadata fields within tolerance (pass/fail)
    content_pct: float          # mean percentage of content positions within tolerance
    content_mse: float          # raw MSE on content (same as content loss, for reference)
    content_l1: float = 0.0     # mean abs pixel error on real positions (finer than pct)
    content_psnr: float = 0.0   # peak signal-to-noise ratio (dB), derived from MSE


@dataclass
class StreamingUHEMetrics:
    modality_correct: float = 0.0
    modality_total: int = 0
    metadata_correct: float = 0.0
    metadata_total: int = 0
    content_pct_sum: float = 0.0
    content_samples: int = 0
    content_sq_sum: float = 0.0
    content_abs_sum: float = 0.0
    content_real_total: float = 0.0

    def add(
        self,
        modality_logits: Tensor,
        metadata_pred: Tensor,
        content_pred: Tensor,
        modality_target: Tensor,
        metadata_target: Tensor,
        content_target: Tensor,
        content_mask: Tensor,
        config: LossConfig,
    ) -> None:
        with torch.inference_mode():
            if content_pred.dim() == 3:
                content_pred = content_pred[:, -1]
            mod_correct = (modality_logits.argmax(dim=-1) == modality_target).float()
            self.modality_correct += float(mod_correct.sum().item())
            self.modality_total += int(mod_correct.numel())

            meta_correct = ((metadata_pred - metadata_target).abs() <= config.metadata_tolerance).float()
            self.metadata_correct += float(meta_correct.sum().item())
            self.metadata_total += int(meta_correct.numel())

            mask_f = content_mask.float()
            within_tol = ((content_pred - content_target).abs() <= config.metadata_tolerance).float()
            real_total = mask_f.sum(dim=-1).clamp(min=1.0)
            per_sample_pct = (within_tol * mask_f).sum(dim=-1) / real_total
            self.content_pct_sum += float(per_sample_pct.sum().item())
            self.content_samples += int(per_sample_pct.numel())

            diff_sq = ((content_pred - content_target) ** 2) * mask_f
            self.content_sq_sum += float(diff_sq.sum().item())
            self.content_abs_sum += float(((content_pred - content_target).abs() * mask_f).sum().item())
            self.content_real_total += float(mask_f.sum().item())

    def compute(self) -> UHEMetrics:
        mse = self.content_sq_sum / max(1.0, self.content_real_total)
        l1 = self.content_abs_sum / max(1.0, self.content_real_total)
        return UHEMetrics(
            modality_accuracy=self.modality_correct / max(1, self.modality_total),
            metadata_accuracy=self.metadata_correct / max(1, self.metadata_total),
            content_pct=self.content_pct_sum / max(1, self.content_samples),
            content_mse=mse,
            content_l1=l1,
            content_psnr=_psnr_from_mse(mse),
        )


def compute_metrics(
    modality_logits: Tensor,   # (batch, num_modalities)
    metadata_pred: Tensor,     # (batch, MAX_METADATA) -- sigmoid outputs in [0, 1]
    content_pred: Tensor,      # (batch, max_content_size)
    modality_target: Tensor,   # (batch,) LongTensor
    metadata_target: Tensor,   # (batch, MAX_METADATA)
    content_target: Tensor,    # (batch, max_content_size)
    content_mask: Tensor,      # (batch, max_content_size) BoolTensor
    config: LossConfig,
) -> UHEMetrics:
    """Compute threshold-based evaluation metrics.

    All computations are in torch (no numpy) and done without gradient.

    Args:
        modality_logits: Raw logits from the modality head.
        metadata_pred:   Sigmoid outputs from the metadata head in [0, 1].
                         Values are already probabilities -- no sigmoid needed here.
        content_pred:    Sigmoid outputs from content head in [0, 1].
        modality_target: Ground-truth modality class indices.
        metadata_target: Ground-truth normalised metadata in [0, 1].
        content_target:  Ground-truth content values in [0, 1].
        content_mask:    True for real content positions, False for padding.
        config:          LossConfig (metadata_tolerance threshold).

    Returns:
        UHEMetrics with four scalar floats.
    """
    with torch.inference_mode():
        if content_pred.dim() == 3:
            content_pred = content_pred[:, -1]
        # ── Modality accuracy (pass/fail) ──────────────────────────────────
        predicted_modality = modality_logits.argmax(dim=-1)   # (batch,)
        modality_correct = (predicted_modality == modality_target).float()
        modality_accuracy = float(modality_correct.mean().item())

        # ── Metadata field accuracy (pass/fail per field) ──────────────────
        # metadata_pred is already in [0, 1] (sigmoid applied in the head).
        # Intention: tolerance check in probability space -- a field is
        # "correct" if |pred - true| <= tolerance. tolerance=0.05 means
        # within +-5% of the normalised range.
        meta_diff = (metadata_pred - metadata_target).abs()  # (batch, MAX_METADATA)
        meta_correct = (meta_diff <= config.metadata_tolerance).float()
        metadata_accuracy = float(meta_correct.mean().item())

        # ── Content percentage accuracy ─────────────────────────────────────
        # For each sample, compute the fraction of REAL positions (not padding)
        # where |pred - true| <= tolerance, then average over the batch.
        # Intention: a sample with perfect reconstruction of 90% of its pixels
        # scores 0.90, regardless of how many padding positions it has.
        content_diff = (content_pred - content_target).abs()  # (batch, max_content)
        within_tol = (content_diff <= config.metadata_tolerance).float()  # (batch, max_content)
        mask_f = content_mask.float()  # (batch, max_content)

        # Per-sample: correct positions among real positions.
        real_correct = (within_tol * mask_f).sum(dim=-1)   # (batch,)
        real_total = mask_f.sum(dim=-1).clamp(min=1.0)     # (batch,)
        per_sample_pct = real_correct / real_total          # (batch,)
        content_pct = float(per_sample_pct.mean().item())

        # Raw content MSE + L1 (masked) for reference.
        diff_sq = ((content_pred - content_target) ** 2) * mask_f
        n_real = mask_f.sum().clamp(min=1.0)
        content_mse = float((diff_sq.sum() / n_real).item())
        content_l1 = float((((content_pred - content_target).abs() * mask_f).sum() / n_real).item())

    return UHEMetrics(
        modality_accuracy=modality_accuracy,
        metadata_accuracy=metadata_accuracy,
        content_pct=content_pct,
        content_mse=content_mse,
        content_l1=content_l1,
        content_psnr=_psnr_from_mse(content_mse),
    )
