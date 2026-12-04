# WARP3/projects/behemoth_eye/eye/made_of/layers.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/made_of/layers.py
#  Used by   : eye/made_of/layer_tags.py; eye/made_of/web_tags.py; eye/made_of/tests/test_any_array_is_read_in_layers_whose_coarse_shape_comes_back.py;
#              bench/layers_of_kept_media_bench.py; the layered lessons of docs/MADE_OF_PLAN.md (to follow).
#  Uses      : warp2/corpus/grammar.py (lift - the warp's own repeats lifted into tags, the one run on text); numpy.
#  Description:
#    THE STRUCTURE TEXT HAS, MADE FOR ARRAYS: LAYERS. Text is usable dehydrated because its pieces come back and
#    lift into tags. Measured 2026-12-03 (BUILD_LOG 2582): a sound read as its samples has none of that (nothing
#    lifts) and a picture nearly none - but split into a coarse part and the fine rest, the coarse part has it,
#    well beyond chance, and the fine rest is close to noise. So an array is read here as LAYERS: every value is
#    the sum of a coarse part and finer parts, each layer a run of the value's bits; in each layer the repeats
#    are lifted into tags as they are for text; and the layers add back to the array EXACTLY.
#    WHERE THE LAYERS ARE CUT IS FOUND FROM THE DATA, NOT SET: every place a run of bits could be cut in two is
#    priced (what the two halves cost to say after lifting, against the run said whole), the cheapest cut is
#    taken only when it is cheaper than the whole, and each half is cut again the same way until no cut pays.
#    Noise is never cut (no cut pays); a value with a coarse shape under fine noise is cut between them.
#    A number that is not whole (a float) is read by its own bits as a whole number of the same width, so it too
#    comes back exactly.
#  User intention (Andrew, 2026-12-03 17:29): "for text it is easy it does have that structure. We need to make
#    structures like that for the other modalities." (17:36): "then continue". (2026-11-25 00:18): "Zipf's law
#    plus a difference for everything". (2026-11-25 00:06): "My system is for repeats. If any two digits repeat,
#    they become a type of tag".
# ============================================================================
"""An array as layers found from the data: the coarse shape lifts into tags like words; the layers add back exactly."""
from __future__ import annotations

import math

import numpy as np

from warp2.corpus import grammar


class Whole:
    """Intention: any array as whole numbers not below nothing, and the way back to the array exactly."""

    def __init__(self, data, kind_floor: bool = False) -> None:
        """Intention: the array's kind and shape kept, its values made whole numbers from nothing up, and how wide they are."""
        data = np.asarray(data)
        self.dtype = data.dtype.str
        self.shape = tuple(int(side) for side in data.shape)
        flat = np.ascontiguousarray(data).ravel()
        if flat.dtype.kind not in "iub":
            flat = flat.view(f"<u{flat.dtype.itemsize}")   # Intention: a float by its own bits - nothing rounded.
        # Intention: the lowest value is taken off so the numbers start at nothing; said in the widest lane with
        # no sign, where taking off and putting back wrap the same way, so every width of number comes back.
        # Intention (web_tags.py): with `kind_floor` the floor is the lowest number the KIND can hold, not this
        # array's own lowest - so a value has the same place in every array of its kind, and a piece in one array
        # is the same numbers as that piece in another.
        if kind_floor:
            self.floor = self.floor_of_kind(flat.dtype)
        else:
            floor = flat.min() if flat.size else flat.dtype.type(0)
            self.floor = self._wide(np.asarray([floor], dtype=flat.dtype))[0]
        self.values = self._wide(flat) - self.floor
        self.bits = int(self.values.max()).bit_length() if flat.size else 0

    @classmethod
    def floor_of_kind(cls, dtype) -> np.uint64:
        """Intention: the lowest number a kind of whole number can hold, in the widest lane with no sign."""
        dtype = np.dtype(dtype)
        lowest = np.iinfo(dtype).min if dtype.kind == "i" else 0
        return cls._wide(np.asarray([lowest], dtype=dtype if dtype.kind in "iu" else np.uint64))[0]

    @classmethod
    def said(cls, dtype: str, shape, floor: int) -> "Whole":
        """Intention: the way back alone, from what a kept form says of the array (its kind, shape and floor)."""
        made = cls(np.zeros((0,), dtype=np.dtype(dtype)))
        made.shape = tuple(int(side) for side in shape)
        made.floor = np.uint64(int(floor))
        return made

    @staticmethod
    def _wide(flat: np.ndarray) -> np.ndarray:
        """Intention: numbers of any whole kind in the widest lane with no sign (a signed one by its own bits)."""
        if flat.dtype.kind == "u":
            return flat.astype(np.uint64)
        return flat.astype(np.int64).view(np.uint64)

    def back(self, values: np.ndarray) -> np.ndarray:
        """Intention: the array these whole numbers came from, kind and shape as given."""
        dtype = np.dtype(self.dtype)
        flat = values.astype(np.uint64) + self.floor
        if dtype.kind == "u":
            return flat.astype(dtype).reshape(self.shape)
        if dtype.kind in "ib":
            return flat.view(np.int64).astype(dtype).reshape(self.shape)
        return flat.astype(f"<u{dtype.itemsize}").view(dtype).reshape(self.shape)


class Said:
    """Intention: what one run of values costs to say, in bits, once its repeats are lifted into tags."""

    def __init__(self, values: np.ndarray, width: int) -> None:
        """Intention: the run's kinds of value, its repeats lifted into tags, and the bits it costs said that way."""
        kinds, symbols = np.unique(values, return_inverse=True)
        base = int(kinds.size)
        self.left, self.parts = grammar.lift(symbols.astype(np.int64), base)
        self.kinds = kinds
        names = base + int(self.parts.shape[0])
        each = math.log2(names) if names > 1 else 0.0
        # Intention: what is left, each new tag's two parts, and each kind of value said once at its own width.
        self.bits = (self.left.size + 2 * int(self.parts.shape[0])) * each + base * width


class Layer:
    """Intention: one run of the values' bits - where it starts, how wide it is, its values, and what it costs."""

    def __init__(self, values: np.ndarray, shift: int, width: int) -> None:
        """Intention: the run's values, where its bits start, how wide it is, and what it costs to say."""
        self.values = values
        self.shift = shift
        self.width = width
        self.said = Said(values, width)

    def halves(self, at: int) -> tuple:
        """Intention: this run cut in two `at` bits up - the coarse half above, the fine half below."""
        coarse = self.values >> np.uint64(at)
        fine = self.values - (coarse << np.uint64(at))
        return Layer(coarse, self.shift + at, self.width - at), Layer(fine, self.shift, at)

    def cut(self) -> list:
        """Intention: this run as the layers the data pays for - cut where it is cheapest, again and again, and
        left whole when no cut is cheaper than the whole."""
        tried = [self.halves(at) for at in range(1, self.width)]
        if not tried:
            return [self]
        coarse, fine = min(tried, key=lambda pair: pair[0].said.bits + pair[1].said.bits)
        if coarse.said.bits + fine.said.bits >= self.said.bits:
            return [self]
        return coarse.cut() + fine.cut()


class Layered:
    """Intention: an array as its layers, coarsest first, and the array back from them."""

    def __init__(self, data, kind_floor: bool = False) -> None:
        """Intention: the array made whole, then its bits cut into the layers that cost least."""
        self.whole = Whole(data, kind_floor)
        self.layers = Layer(self.whole.values, 0, self.whole.bits).cut() if self.whole.bits else []

    def back(self) -> np.ndarray:
        """Intention: the layers added, each at its own place - the array as it was given."""
        total = np.zeros(self.whole.values.shape, dtype=np.uint64)
        for layer in self.layers:
            total += layer.values << np.uint64(layer.shift)
        return self.whole.back(total)

    def told(self) -> list:
        """Intention: each layer in plain numbers - its place, its width, how many kinds of value it has, how
        many tags its repeats made, and how much of it is left after lifting."""
        return [{"shift": layer.shift, "width": layer.width, "kinds": int(layer.said.kinds.size),
                 "tags": int(layer.said.parts.shape[0]),
                 "left_share": layer.said.left.size / layer.values.size if layer.values.size else 0.0,
                 "bits": layer.said.bits} for layer in self.layers]


def layered(data, kind_floor: bool = False) -> Layered:
    """Intention: the one way in - any array the heads read, as its layers (from the kind's own floor when the
    array is to be read beside others of its kind)."""
    return Layered(data, kind_floor)
