# WARP2/projects/behemoth_eye/eye/held_small/same.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/held_small/same.py
#  Used by   : eye/held_small/whole.py, eye/held_small/tests/.
#  Uses      : torch.
#  Description:
#    WHETHER TWO SAVED PAIRS ARE THE SAME, BIT FOR BIT. Walks both together:
#    the same kinds of thing in the same places, every tensor the same kind,
#    shape, whether it learns, and bytes (so a NaN equals the same NaN and
#    -0.0 is not 0.0). The first place they part is said.
#  User intention (Andrew, 2026-11-10 20:03): "It should not change what it
#    sees just make it all in dehydrated tag forms." BUILD_LOG 1535.
# ============================================================================
"""Whether two saved pairs are the same, bit for bit; where they first part."""
from __future__ import annotations

import torch


def parts(a, b, where: str = "") -> str:
    """Intention: "" when the two are the same; otherwise the first place they part and how."""
    if type(a) is not type(b):
        return f"{where}: {type(a).__name__} against {type(b).__name__}"
    if torch.is_tensor(a):
        if a.dtype != b.dtype or a.shape != b.shape or a.requires_grad != b.requires_grad:
            return f"{where}: a tensor's kind, shape or whether it learns"
        if a.layout != torch.strided or a.is_quantized:
            return "" if torch.equal(a, b) else f"{where}: values"
        left, right = a.detach().cpu().numpy().tobytes(), b.detach().cpu().numpy().tobytes()
        return "" if left == right else f"{where}: a tensor's values"
    if isinstance(a, dict):
        if list(a) != list(b):
            return f"{where}: the names in a dict, or their order"
        for key in a:
            said = parts(a[key], b[key], f"{where}/{key}")
            if said:
                return said
        return ""
    if isinstance(a, (list, tuple)):
        if len(a) != len(b):
            return f"{where}: {len(a)} things against {len(b)}"
        for at, (x, y) in enumerate(zip(a, b)):
            said = parts(x, y, f"{where}/{at}")
            if said:
                return said
        return ""
    if hasattr(a, "__dict__") and not isinstance(a, type):
        return parts(vars(a), vars(b), where)
    if hasattr(a, "__slots__") and not isinstance(a, type):
        return parts({n: getattr(a, n, None) for n in a.__slots__}, {n: getattr(b, n, None) for n in b.__slots__}, where)
    if isinstance(a, float) and a != a:
        return "" if b != b else f"{where}: not-a-number against a number"
    return "" if a == b else f"{where}: {a!r} against {b!r}"
