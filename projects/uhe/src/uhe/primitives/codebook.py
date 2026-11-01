# Path: APEX/UHE/src/uhe/primitives/codebook.py
#
# Used by: primitives/superposition.py, encoder/pipeline.py
# Uses:    (torch only)
#
# Description:
#   HDC codebook mapping scalar float values to high-dimensional vectors.
#   Any scalar in [0, 1] is looked up as a weighted interpolation between
#   two adjacent basis vectors in the codebook, giving a smooth continuous
#   mapping from value space to HD space.
#
# User intention:
#   SMOOTH: no discrete buckets. The lookup is a linear interpolation
#     between floor and ceil entries so the gradient flows smoothly through
#     the codebook boundary. A value of 0.5 is exactly halfway between
#     entry 0 and entry 1 — no discontinuity anywhere in [0, 1].
#   CLEAN: the codebook is deterministic given codebook_seed. Changing
#     the seed changes the codebook but not the lookup logic.
#   ADAPTIVE: the num_entries parameter controls resolution of the value
#     mapping. More entries = finer gradient in value space. The design
#     does not hardcode a specific number.

from __future__ import annotations

import torch
from torch import Tensor


class HDCCodebook(torch.nn.Module):
    """Random bipolar codebook with smooth continuous value lookup.

    The codebook contains `num_entries` random ±1 hypervectors of dimension
    `dim`. A scalar value v ∈ [0, 1] is mapped to a dense vector by
    interpolating between adjacent codebook entries, giving a continuous
    and differentiable mapping from scalar space to HD space.

    Args:
        dim:         Hypervector dimension.
        num_entries: Number of discrete anchor points in the codebook.
                     More entries = higher value resolution.
        seed:        RNG seed for reproducibility across runs.
    """

    def __init__(self, dim: int, num_entries: int = 256, seed: int = 42) -> None:
        super().__init__()
        # Intention: register as buffer so the codebook moves with the model
        # to the correct device automatically and is included in state_dict.
        rng = torch.Generator()
        rng.manual_seed(seed)
        raw = torch.randn(num_entries, dim, generator=rng)
        # Normalise each row to unit length so lookup output is unit-norm
        # before superposition. This keeps all hypervectors on the sphere.
        raw = torch.nn.functional.normalize(raw, dim=-1)
        self.register_buffer("_table", raw)
        self._dim = dim
        self._num_entries = num_entries

    @property
    def dim(self) -> int:
        return self._dim

    @property
    def num_entries(self) -> int:
        return self._num_entries

    def lookup(self, values: Tensor) -> Tensor:
        """Map float values in [0, 1] to HD vectors via smooth interpolation.

        Args:
            values: Tensor of shape (...) with values clamped to [0, 1].

        Returns:
            Tensor of shape (..., dim) — one unit-norm HD vector per input value.

        Intention (SMOOTH): the interpolation between adjacent codebook
        entries means the output changes continuously as the input value
        moves through [0, 1]. There are no discrete jumps at codebook
        boundaries — only a smooth linear blend.
        """
        # Map [0, 1] → [0, num_entries - 1] index space.
        idx_float = values.clamp(0.0, 1.0) * (self._num_entries - 1)
        idx_lo = idx_float.long().clamp(0, self._num_entries - 2)
        idx_hi = (idx_lo + 1).clamp(0, self._num_entries - 1)
        frac = (idx_float - idx_lo.float()).unsqueeze(-1)  # (..., 1)

        # Linear interpolation between floor and ceil codebook entries.
        # Intention: frac=0 → pure lo entry, frac=1 → pure hi entry.
        # At the interpolation boundary the two entries are adjacent
        # codebook rows, giving a smooth traversal of the codebook.
        table: Tensor = self._table  # type: ignore[assignment]
        vec_lo = table[idx_lo]   # (..., dim)
        vec_hi = table[idx_hi]   # (..., dim)
        blended = vec_lo + frac * (vec_hi - vec_lo)

        # Re-normalise to keep vectors on the unit sphere after blending.
        return torch.nn.functional.normalize(blended, dim=-1)
