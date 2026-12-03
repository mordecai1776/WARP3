# WARP3/projects/behemoth_eye/eye/held_small/pair_form.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/pair_form.py
#  Used by   : eye/held_small/whole.py, eye/held_small/tests/.
#  Uses      : eye/held_small/book.py (TensorBook); torch; (stdlib) io,
#              pickle.
#  Description:
#    A SAVED PAIR AS ITS STRUCTURE WITH TAGS FOR ITS TENSORS. Whatever a pair
#    file holds (dicts, lists, its own objects) is kept as it is; each dense
#    tensor in it is put in the tensor book and a tag stands where it was.
#    Reading it back puts each tensor where its tag stands - the same kind
#    (a parameter stays a parameter, whether it learns stays as it was), the
#    same values bit for bit. Made only from this machine's own pair files
#    and read only by this code (a pair file is already a pickle of the
#    Eye's own; nothing from another machine is read).
#  User intention (Andrew, 2026-11-11): the models "As dehydrated tokens ...
#    In the same way and function". BUILD_LOG 1535; BUILD_LOG 1547 (each tag
#    carries its tensor's whole place, so a pair is read without the index).
# ============================================================================
"""A saved pair as its structure with a tag in place of each tensor, and back again."""
from __future__ import annotations

import io
import pickle

import numpy as np
import torch

ARRAY = "ndarray"


class _Out(pickle.Pickler):
    """Intention: a tensor leaves the structure for the book; its tag stays behind."""

    def __init__(self, into, book) -> None:
        """Intention: where the structure is written, and the book the tensors go to."""
        super().__init__(into, protocol=pickle.HIGHEST_PROTOCOL)
        self.book = book
        self.tags: list = []

    def persistent_id(self, thing):
        """Intention: a dense tensor or numeric array is kept in the book; everything else stays in the structure."""
        if isinstance(thing, np.ndarray) and thing.dtype.kind in "fcbiu" and thing.nbytes > 0:
            place = self.book.place(thing)
            self.tags.append(place[0])
            return (ARRAY, place, False)
        if not torch.is_tensor(thing) or thing.layout != torch.strided or thing.is_quantized:
            return None
        values = thing.detach().cpu().numpy()
        kind = "parameter" if isinstance(thing, torch.nn.Parameter) else "tensor"
        place = self.book.place(values)
        self.tags.append(place[0])   # BUILD_LOG 1568: every tensor this structure points at, for the book's counting
        return (kind, place, bool(thing.requires_grad))  # the whole place, so reading asks no index


class _Back(pickle.Unpickler):
    """Intention: each tag is read from the book and put back where it stood."""

    def __init__(self, source, book) -> None:
        """Intention: the kept structure, and the book its tags point into."""
        super().__init__(source)
        self.book = book

    def persistent_load(self, kept):
        """Intention: the same tensor - kind, whether it learns, and values."""
        kind, place, learns = kept
        if kind == "ndarray":
            return self.book.at(place).copy()
        tensor = torch.from_numpy(self.book.at(place))
        if kind == "parameter":
            return torch.nn.Parameter(tensor, requires_grad=learns)
        return tensor.requires_grad_(learns) if learns else tensor


class _Named(pickle.Unpickler):
    """Intention (BUILD_LOG 1568): the tags a kept structure points at, with no tensor read."""

    def __init__(self, source) -> None:
        """Intention: the kept structure."""
        super().__init__(source)
        self.tags: list = []

    def persistent_load(self, kept):
        """Intention: the tag is noted; nothing stands in its place."""
        place = kept[1]
        self.tags.append(bytes(place) if isinstance(place, (bytes, bytearray)) else bytes(place[0]))
        return None


class PairForm:
    """Intention: a pair's saved content, held small against a tensor book, and read back."""

    def __init__(self, book) -> None:
        """Intention: the book every tensor is kept in."""
        self.book = book

    def small_into(self, saved, into) -> list:
        """Intention: the pair's structure streamed to `into`, with tags for its tensors; returns the tags held."""
        with self.book.writing():
            out = _Out(into, self.book)
            out.dump(saved)
            self.book.hold(out.tags)   # BUILD_LOG 1568: this structure now points at them
            return out.tags

    def small(self, saved) -> bytes:
        """Intention: the pair's structure with tags for its tensors - all of one pair written as one piece."""
        into = io.BytesIO()
        self.small_into(saved, into)
        return into.getvalue()

    @staticmethod
    def tags_from(source) -> list:
        """Intention: every tag a kept structure stream points at, once for each time it does, with no tensor read."""
        named = _Named(source)
        named.load()
        return named.tags

    @staticmethod
    def tags(kept: bytes) -> list:
        """Intention (BUILD_LOG 1568): every tag a kept structure points at, once for each time it does."""
        return PairForm.tags_from(io.BytesIO(kept))

    def let_go(self, kept: bytes) -> int:
        """Intention (BUILD_LOG 1568): a structure that is no longer kept stops pointing at its tensors; how many
        tensors were left with nothing pointing at them."""
        return self.book.let_go(self.tags(kept))

    def back(self, kept):
        """Intention: the pair's saved content again, every tensor back in its place (from bytes or an open stream)."""
        source = io.BytesIO(kept) if isinstance(kept, (bytes, bytearray, memoryview)) else kept
        return _Back(source, self.book).load()
