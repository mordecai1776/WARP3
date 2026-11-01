# Path: APEX/UHE/src/uhe/primitives/noise.py
#
# Used by: trainer.py
# Uses:    (torch only)
#
# Description:
#   Adaptive noise schedule for denoising encoder training. Applies Gaussian
#   noise to any input tensor with an amplitude that scales continuously with
#   the per-sample data differentiation (standard deviation across positions).
#   Low-differentiation samples receive near-floor noise; high-differentiation
#   samples receive up to the ceiling fraction.
#
# User intention:
#   SMOOTH: noise amplitude is a continuous linear function of the data's own
#     standard deviation. No discrete noise tiers, no mode switches. The
#     relationship is: noise_std = floor + (ceiling - floor) * (sample_std / ref_std).
#     Every sample gets exactly the noise its differentiation warrants.
#   ADAPTIVE: the schedule responds to the data itself — no per-modality tuning
#     required. Uniform byte sequences silently receive less noise; highly varied
#     inputs receive more, up to the ceiling. The design is the limitation.
#   CLEAN: the module carries no state between samples. Each forward call is
#     fully self-contained. Noise is never applied outside of training — the
#     caller (trainer) is responsible for only calling this module when training.

from __future__ import annotations

import math

import torch
from torch import Tensor


# Reference std for a uniform U[0, 1] distribution — 1/sqrt(12).
# Intention: this is the "maximally spread" baseline for values in [0, 1].
# A sample whose std equals this gets exactly ceiling noise. Samples with
# less differentiation are interpolated smoothly down toward floor.
_UNIFORM_STD: float = 1.0 / math.sqrt(12.0)  # ≈ 0.2887


class AdaptiveNoiseSchedule(torch.nn.Module):
    """Per-sample adaptive Gaussian noise for denoising encoder training.

    Noise amplitude scales linearly with the per-sample standard deviation
    of the input sequence, from a minimum floor to a maximum ceiling:

        noise_std = floor + (ceiling - floor) * clamp(sample_std / ref_std, 0, 1)

    - floor: applied to perfectly uniform inputs (std = 0). Keeps the task
      non-trivial even on flat data so the encoder cannot trivially pass
      zero-noise samples through without learning anything.
    - ceiling: applied when sample_std >= ref_std. Set to 0.20 so that a
      maximally differentiated input has ~20% of its range corrupted.
    - ref_std: denominator for the linear scale. Defaults to the std of
      U[0, 1] ≈ 0.2887 so that real-valued data in [0, 1] maps naturally.

    Args:
        ceiling:  Max noise std as a fraction of [0, 1] range. Default 0.20.
        floor:    Min noise std applied even to uniform inputs. Default 0.05.
        ref_std:  Reference differentiation level. Samples at or above this
                  std receive ceiling noise. Default = 1/sqrt(12).
    """

    def __init__(
        self,
        ceiling: float = 0.20,
        floor: float = 0.05,
        ref_std: float = _UNIFORM_STD,
    ) -> None:
        super().__init__()
        # Intention: plain floats, not nn.Parameters. The noise schedule is a
        # deterministic rule, not a learned component. Config drives the values.
        if ceiling < floor:
            raise ValueError(
                f"noise ceiling ({ceiling}) must be >= floor ({floor})."
            )
        if ref_std <= 0.0:
            raise ValueError(f"ref_std must be positive, got {ref_std}.")
        self._ceiling = ceiling
        self._floor = floor
        self._ref_std = ref_std

    # ── Read-only properties ───────────────────────────────────────────────

    @property
    def ceiling(self) -> float:
        """Maximum noise std fraction (applied at ref_std differentiation)."""
        return self._ceiling

    @property
    def floor(self) -> float:
        """Minimum noise std fraction (applied to uniform inputs)."""
        return self._floor

    @property
    def ref_std(self) -> float:
        """Reference std; samples at this differentiation get ceiling noise."""
        return self._ref_std

    # ── Forward ────────────────────────────────────────────────────────────

    def forward(self, x: Tensor) -> Tensor:
        """Apply per-sample adaptive Gaussian noise to an input batch.

        Args:
            x: Tensor of shape (batch, ...) with values in [0, 1].
               Any shape beyond the batch dimension is handled — the module
               flattens internally for std computation then restores shape.

        Returns:
            Tensor of the same shape as x — noisy values clamped to [0, 1].

        Intention (SMOOTH): no branching on differentiation level. The noise
        std is a purely continuous function of sample_std. The clamp(0, 1) on
        scale prevents extremely high-std inputs from exceeding the ceiling —
        it does not introduce a hard boundary on the noise magnitude for most
        inputs, only a cap at the ceiling for outliers.

        Intention (ADAPTIVE): each sample in the batch gets its own noise std
        independently. A batch containing both uniform and varied samples will
        corrupt each at the appropriate level simultaneously.
        """
        batch = x.shape[0]
        flat = x.reshape(batch, -1)  # (batch, N) — for per-sample statistics

        # Per-sample std across all N positions.
        # Intention: dim=1 so we measure differentiation within each sample,
        # not across the batch. A sample that happens to be in a batch with
        # varied data is still evaluated against its own content.
        sample_std = flat.std(dim=1)  # (batch,)

        # Linear scale: 0 at std=0, 1 at std=ref_std, capped at 1.
        # Intention: smoothly maps the data's own spread onto [0, 1] so
        # that the noise amplitude tracks differentiation without a hard jump.
        scale = (sample_std / self._ref_std).clamp(0.0, 1.0)  # (batch,)

        # Per-sample noise std in [floor, ceiling].
        noise_std = self._floor + (self._ceiling - self._floor) * scale  # (batch,)

        # Reshape to broadcast against x: (batch, 1, 1, ...) matching x.dim().
        # Intention: unsqueeze once per trailing dimension so the same per-sample
        # scalar multiplies every position in that sample regardless of input shape.
        extra_dims = x.dim() - 1
        noise_std = noise_std.reshape(batch, *([1] * extra_dims))

        # Additive Gaussian noise, clamped back into the valid scalar range.
        # Intention: clamp rather than modular wrap — values pushed outside
        # [0, 1] by noise are pinned at the boundary, which is the natural
        # behaviour for a reconstruction task where the target is in [0, 1].
        noise = torch.randn_like(x) * noise_std
        return (x + noise).clamp(0.0, 1.0)
