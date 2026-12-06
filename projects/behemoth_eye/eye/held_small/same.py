# WARP3/projects/behemoth_eye/eye/held_small/same.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/same.py
#  Used by   : eye/held_small/whole.py, eye/held_small/door.py (keep_only's
#              read-back proof), eye/held_small/tests/.
#  Uses      : torch, numpy; (stdlib) collections.deque.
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

from collections import deque

import numpy as np
import torch


def parts(a, b, where: str = "") -> str:
    """Intention: "" when the two are the same; otherwise the first place they part and how."""
    if a is b and (torch.is_tensor(a) or isinstance(a, np.ndarray)):
        # Intention (BUILD_LOG 2739): one and the same tensor is the same bit for bit - its bytes are not copied twice.
        return ""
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
    if isinstance(a, np.ndarray):
        # Intention (2026-11-22: the Eye's saves are now proven against their small form, and some hold arrays):
        # an array is the same when its kind, shape and bytes are.
        if a.dtype != b.dtype or a.shape != b.shape:
            return f"{where}: an array's kind or shape"
        if a.dtype.hasobject:
            return parts(a.tolist(), b.tolist(), where)
        return "" if a.tobytes() == b.tobytes() else f"{where}: an array's values"
    if isinstance(a, (list, tuple, deque)):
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
    if isinstance(a, np.generic):
        # Intention (2026-11-22, muse-2146: exact, no scalar truth coercion): a numpy scalar is the
        # same when its kind and bytes are, so a float32 NaN equals the same NaN and -0.0 is not 0.0.
        if a.dtype != b.dtype:
            return f"{where}: a number's kind"
        if a.dtype.hasobject:
            return parts(a.item(), b.item(), where)
        return "" if a.tobytes() == b.tobytes() else f"{where}: {a!r} against {b!r}"
    if isinstance(a, float) and a != a:
        return "" if b != b else f"{where}: not-a-number against a number"
    said = a == b
    if not isinstance(said, (bool, np.bool_)):
        # Intention: a thing whose == gives back many answers, not one, is refused and said,
        # never forced to one yes/no (the 2026-11-22 07:05 train_chat save died here).
        return f"{where}: a {type(a).__name__} gives no single yes or no on sameness"
    return "" if said else f"{where}: {a!r} against {b!r}"
