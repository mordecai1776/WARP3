# Path: APEX/Holographic Input/src/holographic_input/codebook.py
#
# Used by: encoder.py
# Uses:    (none)
#
# Description:
#   Implements the Codebook class — the atom of the holographic encoding system.
#   At construction, generates 256 fixed bipolar (±1) vectors of dimension `dim`
#   using a seeded RNG. Provides two lookup modes: lookup() for integer indices
#   (kept for compatibility) and lookup_continuous() for smooth interpolated access
#   over continuous float values in [0, 1] — the preferred smooth-mode path.
#
# User intention:
#   The smooth lookup is the core of the "no hard buckets" principle. A pixel value
#   of 0.503 does not snap to bin 128; it returns a vector that is 53% codebook[128]
#   and 47% codebook[129], giving a continuously-varying representation that
#   changes as a smooth gradient with pixel intensity.

from __future__ import annotations

import torch


class Codebook:
    """Fixed bipolar basis — 256 vectors of dimension `dim`, one per byte value.

    The codebook is generated once at construction from a seeded RNG and never
    updated during training. All 256 vectors are bipolar: each element is
    exactly +1 or -1.

    Intention: provides a reproducible, high-dimensional basis where distinct
    values map to nearly orthogonal vectors. The seed is fixed so that two runs
    with the same codebook_seed produce identical encodings, enabling fair
    cross-run comparisons.
    """

    NUM_SYMBOLS: int = 256

    def __init__(self, dim: int, seed: int = 42) -> None:
        generator = torch.Generator()
        generator.manual_seed(seed)
        raw = torch.rand(self.NUM_SYMBOLS, dim, generator=generator)
        self._vectors: torch.Tensor = torch.where(
            raw >= 0.5, torch.ones_like(raw), -torch.ones_like(raw)
        ).float()
        self._dim = dim

    @property
    def dim(self) -> int:
        return self._dim

    def lookup(self, byte_tensor: torch.Tensor) -> torch.Tensor:
        """Map integer byte indices [0, 255] to bipolar base vectors.

        Kept for backward compatibility. For new code prefer lookup_continuous().

        Args:
            byte_tensor: integer tensor with values in [0, 255], any shape (...).

        Returns:
            Float32 tensor of shape (..., dim).
        """
        vectors = self._vectors.to(byte_tensor.device)
        flat_indices = byte_tensor.reshape(-1).long()
        flat_result = vectors[flat_indices]
        return flat_result.reshape(*byte_tensor.shape, self._dim)

    def lookup_continuous(self, float_values: torch.Tensor) -> torch.Tensor:
        """Smooth interpolated codebook lookup for continuous float values in [0, 1].

        Instead of quantizing to an integer bin (hard bucket), linearly interpolates
        between the two adjacent codebook entries. A pixel value of 0.503 returns
        0.47 * codebook[128] + 0.53 * codebook[129].

        No quantization boundary exists anywhere in this function: the output varies
        as a smooth, continuous gradient with the input. Moving a pixel value by any
        infinitesimal amount produces a proportionally small change in the vector.

        Args:
            float_values: float32 tensor with values in [0, 1], any shape (...).
                Values outside [0, 1] are clamped before scaling.

        Returns:
            Float32 tensor of shape (..., dim) — one smoothly interpolated vector
            per input value.

        Intention: this is the APEX smooth principle applied to codebook access.
        Replacing the integer cast with interpolation removes the only hard
        discretization in the holographic pipeline, making the entire encoding
        a differentiable function of the input pixel values.
        """
        vectors = self._vectors.to(float_values.device)
        # Scale [0, 1] → [0, 255] as a continuous float — no rounding.
        scaled = float_values.clamp(0.0, 1.0).mul(255.0)
        # Floor and ceil indices for the two bounding entries.
        lo = scaled.long().clamp(0, 254)        # shape (...)
        hi = (lo + 1).clamp(0, 255)            # shape (...)
        # Fractional weight: how far we are between lo and hi. Shape (..., 1).
        alpha = (scaled - lo.float()).unsqueeze(-1)

        flat_lo = lo.reshape(-1)
        flat_hi = hi.reshape(-1)
        lo_vecs = vectors[flat_lo].reshape(*float_values.shape, self._dim)
        hi_vecs = vectors[flat_hi].reshape(*float_values.shape, self._dim)

        # Smooth linear blend — gradient flows continuously through alpha.
        return lo_vecs.mul(1.0 - alpha).add(hi_vecs.mul(alpha))

    def to(self, device: torch.device) -> "Codebook":
        self._vectors = self._vectors.to(device)
        return self
