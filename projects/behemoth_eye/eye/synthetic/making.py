# WARP3/projects/behemoth_eye/eye/synthetic/making.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/synthetic/making.py
#  Used by   : synthetic/__init__.py, eye/eye.py.
#  Uses      : heads/shapes.py; numpy; (stdlib) hashlib.
#  Description:
#    Three kinds of made data, all in the example's own shape and value type:
#      * variation — the same thing moved, turned and recoloured: a shift
#        along every space and time axis (up to an eighth of its length,
#        edges filled from the nearest point), a flip along a random set of
#        space axes, and its values scaled and moved within its own range.
#        Text, actions, records and webs are never varied: moving their
#        values changes what they say.
#      * void — random values across the example's own range. From SPOT:
#        "Random cannot be memorized ... It is the COMPLETE negative."
#      * near miss — the example's own values in a different arrangement:
#        each axis cut in quarters and the pieces shuffled. The same
#        statistics, a different thing.
#    Everything is drawn from a generator seeded from the example's own
#    bytes, so the same example always gives the same made data.
#  User intention (Andrew, 2026-09-19): "One raw example + synthetic".
# ============================================================================
"""Variations, void and near misses."""
from __future__ import annotations

import hashlib

import numpy as np

# Intention: modalities whose bytes are meaning — varying them would make
# a different thing, not the same thing seen differently.
NOT_VARIED = ("text", "previous actions", "warp record", "web")


def seeded(array: np.ndarray, salt: int = 0) -> np.random.Generator:
    """Intention: a generator from the example's own bytes, so made data is the same every time."""
    digest = hashlib.blake2b(np.ascontiguousarray(array).tobytes(), digest_size=8,
                             salt=int(salt).to_bytes(8, "little")).digest()
    return np.random.default_rng(int.from_bytes(digest, "little"))


def _range(array: np.ndarray) -> tuple:
    """Intention: the example's own lowest and highest value, as floats."""
    flat = array.astype(np.float64)
    return float(flat.min()), float(flat.max())


def _cast(values: np.ndarray, like: np.ndarray) -> np.ndarray:
    """Intention: made values back into the example's type, rounded and kept inside its type's range."""
    kind = like.dtype
    if kind.kind in "iu":
        info = np.iinfo(kind)
        return np.clip(np.rint(values), info.min, info.max).astype(kind)
    if kind == bool:
        return values > 0.5
    return values.astype(kind)


def variation(array: np.ndarray, space: int, rng: np.random.Generator) -> np.ndarray:
    """Intention: the same thing, shifted, maybe flipped, and recoloured within its own range."""
    out = array.astype(np.float64)
    for axis in range(1, out.ndim):
        n = out.shape[axis]
        most = max(n // 8, 0)
        shift = int(rng.integers(-most, most + 1)) if most else 0
        if shift:
            out = np.roll(out, shift, axis=axis)
            edge = [slice(None)] * out.ndim
            fill = [slice(None)] * out.ndim
            if shift > 0:
                edge[axis], fill[axis] = slice(0, shift), slice(shift, shift + 1)
            else:
                edge[axis], fill[axis] = slice(n + shift, n), slice(n + shift - 1, n + shift)
            out[tuple(edge)] = out[tuple(fill)]
    for axis in range(1, 1 + space):
        if rng.random() < 0.5:
            out = np.flip(out, axis=axis)
    low, high = _range(array)
    middle, reach = (low + high) / 2.0, (high - low) / 2.0
    scale = rng.uniform(0.75, 1.0)
    move = rng.uniform(-1.0, 1.0) * reach * (1.0 - scale)
    out = middle + (out - middle) * scale + move
    return _cast(out, array)


def void(array: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Intention: random values across the example's own range, in its shape and type."""
    low, high = _range(array)
    return _cast(rng.uniform(low, high, size=array.shape), array)


def near_miss(array: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Intention: the example's own values, each axis cut in quarters and the pieces shuffled."""
    out = array.copy()
    for axis in range(1, out.ndim):
        n = out.shape[axis]
        if n < 2:
            continue
        pieces = np.array_split(np.arange(n), min(4, n))
        order = rng.permutation(len(pieces))
        index = np.concatenate([pieces[i] for i in order])
        out = np.take(out, index, axis=axis)
    return out


def synthetic_set(array: np.ndarray, modality: str, space: int, count: int) -> list:
    """Made data for one raw example: (array, is it, how it was made).

    Intention: `count` variations (what it is, unless the modality is never
    varied), and `count` of each negative kind (void, near miss).
    """
    rng = seeded(array)
    made = []
    if modality not in NOT_VARIED:
        made += [(variation(array, space, rng), True, "variation") for _ in range(int(count))]
    made += [(void(array, rng), False, "void") for _ in range(int(count))]
    made += [(near_miss(array, rng), False, "near miss") for _ in range(int(count))]
    return made
