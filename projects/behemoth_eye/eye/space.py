# WARP2/projects/behemoth_eye/eye/space.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/space.py
#  Used by   : eye/space_pair.py, eye/tags.py, eye/prime_space.py,
#              eye/concepts.py, eye/actions.py, eye/activation.py,
#              eye/hidden_finder.py, eye/eye.py.
#  Uses      : pairs/fronts.py (named_vector); torch, numpy;
#              hashlib, math, functools (bounded immutable name-location cache).
#  Description:
#    The shared concept space every head reads into and every pair reads
#    from, and the one way a name becomes a place in it. A name always lands
#    on the same place with the same sign, on every machine, so a concept is
#    the same concept whichever head it came in by.
#  User intention (Andrew, 2026-09-19):
#    "All concepts will be shared across modalities."
# ============================================================================
"""The shared concept space and names in it."""
from __future__ import annotations

import hashlib
import math
from functools import lru_cache

import numpy as np
import torch

from ..pairs.fronts import named_vector

# Intention: how many numbers wide the shared space is. Names are spread over
# it by hashing, so any number of concepts fits; a wider space only makes two
# names less likely to share a place.
SPACE_WIDTH = 256


def identity(name: str, device: str | torch.device = "") -> torch.Tensor:
    """Intention: a name's own place in the shared space — one ±1 at a place its name decides."""
    return named_vector({str(name): 1.0}, SPACE_WIDTH, device=device)


def names_vector(weights: dict, device: str | torch.device = "") -> torch.Tensor:
    """Intention: several names at once, each weighted, added into one vector of the shared space."""
    values = {str(k): float(v) for k, v in weights.items()}
    out = torch.zeros(SPACE_WIDTH, device=torch.device(device) if device else None)
    if out.device.type != "cpu" or out.dtype not in (torch.float32, torch.float64):
        return named_vector(values, SPACE_WIDTH, device=device)
    limit = torch.finfo(out.dtype).max
    if any(not math.isfinite(v) or abs(v) > limit for v in values.values()):
        return named_vector(values, SPACE_WIDTH, device=device)
    positions, signed = [], []
    for name, value in values.items():
        place, sign = _name_place(name)
        positions.append(place)
        signed.append(sign * value)
    array = out.numpy()
    # Unbuffered addition preserves collision order and per-addition dtype rounding.
    with np.errstate(over="ignore", invalid="ignore"):
        np.add.at(array, np.asarray(positions, dtype=np.intp), np.asarray(signed, dtype=array.dtype))
    return out


@lru_cache(maxsize=4096)
def _name_place(name: str) -> tuple:
    """Cache immutable name locations only; observations and their weights remain per call."""
    digest = hashlib.blake2b(name.encode("utf-8"), digest_size=8).digest()
    return int.from_bytes(digest[:4], "little") % SPACE_WIDTH, 1.0 if digest[4] & 1 else -1.0
