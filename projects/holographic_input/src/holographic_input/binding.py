# Path: APEX/Holographic Input/src/holographic_input/binding.py
#
# Used by: encoder.py
# Uses:    (none)
#
# Description:
#   Implements bind — the HDC binding operation. Element-wise multiplication of
#   two bipolar (±1) tensors produces a third bipolar tensor that jointly encodes
#   both inputs. For bipolar vectors, multiplication is both invertible (the
#   inverse is the same as the original — multiply again to unbind) and
#   distributive over superposition.
#
# User intention:
#   Binding associates a byte value's base vector with its positional encoding,
#   producing a single vector that encodes "byte value X at position P". Without
#   binding, position and value information would exist independently and superpose
#   incoherently — binding is what makes the holographic representation structured.

from __future__ import annotations

import torch


def bind(a: torch.Tensor, b: torch.Tensor) -> torch.Tensor:
    """Element-wise multiply two bipolar tensors — the HDC binding operation.

    For bipolar (±1) vectors, element-wise multiplication:
    - Produces another bipolar vector (closed under the operation).
    - Encodes the association of a and b: bind(a, b) is nearly orthogonal to
      both a and b independently (with high probability for large dim).
    - Is its own inverse: bind(bind(a, b), b) ≈ a (exact for bipolar).
    - Distributes over superposition.

    Args:
        a: bipolar tensor of any shape (..., dim).
        b: bipolar tensor of the same shape as a.

    Returns:
        Element-wise product, same shape as inputs.

    Intention: binds positional encoding (from cyclic_shift) with the byte value
    encoding (from the codebook lookup) so the output vector simultaneously
    encodes WHAT byte value was seen AND WHERE in the sequence it appeared.
    """
    # Element-wise multiply — for ±1 values this is equivalent to XNOR in the
    # bipolar domain and is the standard HDC binding operator.
    return a * b
