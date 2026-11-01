# Path: APEX/UHE/src/uhe/primitives/binding.py
#
# Used by: encoder/pipeline.py
# Uses:    (torch only)
#
# Description:
#   HDC binding operation. Binding two HD vectors produces a new HD vector
#   that is dissimilar to both inputs (the "association" property of HDC).
#   Element-wise multiplication is used for real-valued vectors.
#
# User intention:
#   SMOOTH: element-wise multiply is differentiable everywhere, unlike
#     XOR binding used for binary HDC. This keeps gradients flowing through
#     the binding step during attention training.

from __future__ import annotations

import torch
from torch import Tensor


def bind(a: Tensor, b: Tensor) -> Tensor:
    """Bind two HD vectors via element-wise multiplication.

    For real-valued unit-norm vectors, element-wise multiplication produces
    a vector that is approximately orthogonal to both inputs, which is the
    key HDC property that allows superposition to preserve component identity.

    Args:
        a: Tensor of shape (..., dim).
        b: Tensor of shape (..., dim).

    Returns:
        Tensor of shape (..., dim) — the bound vector.
        Re-normalised to unit length to maintain hypersphere geometry.
    """
    # Intention: normalise after binding to keep all vectors on the sphere.
    # Without normalisation, the magnitude grows during binding chains and
    # the superposition dot-products become magnitude-dependent rather than
    # angle-dependent, breaking the similarity structure.
    return torch.nn.functional.normalize(a * b, dim=-1)


def unbind(bound: Tensor, key: Tensor) -> Tensor:
    """Recover a value vector by binding with the same key used to encode it.

    For element-wise multiplication, binding is its own inverse:
        unbind(bind(val, key), key) ≈ val
    The approximation is exact for unit-norm vectors because key * key = key^2
    and after normalisation key^2 / ||key^2|| ≈ 1 elementwise.

    Args:
        bound: Bound vector of shape (..., dim).
        key:   Key vector of shape (..., dim) — the same key used during bind.

    Returns:
        Approximate reconstruction of the original value vector.
    """
    # Intention: same operation as bind — binding is self-inverse for
    # element-wise multiplication on the unit sphere.
    return torch.nn.functional.normalize(bound * key, dim=-1)
