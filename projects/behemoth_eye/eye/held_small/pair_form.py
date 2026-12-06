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
#    BUILD_LOG 2739: back_checked reads a pair back for its save's check one
#    tensor at a time against what was saved, never a whole second copy.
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

    def __init__(self, into, book, placed=None) -> None:
        """Intention: where the structure is written, and the book the tensors go to. `placed` (BUILD_LOG 2739), when
        given, gets each thing put in the book, in the order its tag is written - for the read-back check."""
        super().__init__(into, protocol=pickle.HIGHEST_PROTOCOL)
        self.book = book
        self.tags: list = []
        self.placed = placed

    def persistent_id(self, thing):
        """Intention: a dense tensor or numeric array is kept in the book; everything else stays in the structure."""
        if isinstance(thing, np.ndarray) and thing.dtype.kind in "fcbiu" and thing.nbytes > 0:
            place = self.book.place(thing)
            self.tags.append(place[0])
            self._note(thing)
            return (ARRAY, place, False)
        if not torch.is_tensor(thing) or thing.layout != torch.strided or thing.is_quantized:
            return None
        values = thing.detach().cpu().numpy()
        kind = "parameter" if isinstance(thing, torch.nn.Parameter) else "tensor"
        place = self.book.place(values)
        self.tags.append(place[0])   # BUILD_LOG 1568: every tensor this structure points at, for the book's counting
        self._note(thing)
        return (kind, place, bool(thing.requires_grad))  # the whole place, so reading asks no index

    def _note(self, thing) -> None:
        """Intention (BUILD_LOG 2739): the thing just put in the book, noted in order when the read-back asks."""
        if self.placed is not None:
            self.placed.append(thing)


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


class _Checked(_Back):
    """Intention (BUILD_LOG 2739; the 2026-12-06 14:59Z learn_sounds child died of memory in this read-back): each
    tensor is read from the book and compared with the one that was saved, ONE AT A TIME, and let go. When it is the
    same bit for bit, the saved one stands in the read-back structure (no second copy is held); when it is not, the
    one read from the book stands there, so the field-by-field check names it as different. The read-back holds at
    most one tensor of its own at a time, not a whole second copy of the pair."""

    def __init__(self, source, book, placed) -> None:
        """Intention: the kept structure, its book, and the things that were saved, in the order their tags were."""
        super().__init__(source, book)
        self.placed = iter(placed)

    def persistent_load(self, kept):
        """Intention: the saved thing itself when the book holds it exactly; otherwise what the book holds."""
        kind, place, learns = kept
        saved = next(self.placed, None)
        if saved is not None and _same_kind(kind, learns, saved) and _same_values(self.book.at(place), saved):
            return saved
        return super().persistent_load(kept)


def _same_kind(kind: str, learns: bool, saved) -> bool:
    """Intention: the saved thing is of the kind the tag says - an array, a tensor or a parameter, learning or not."""
    if kind == ARRAY:
        return isinstance(saved, np.ndarray)
    if not torch.is_tensor(saved):
        return False
    return (kind == "parameter") == isinstance(saved, torch.nn.Parameter) and bool(saved.requires_grad) == bool(learns)


CHUNK = 1 << 22   # bytes compared at a time: a slice of the two, never a whole copy of either


def _same_values(back: np.ndarray, saved) -> bool:
    """Intention: the same kind, shape and bytes, compared a slice at a time (so -0.0 is not 0.0 and NaN is NaN)."""
    mine = saved if isinstance(saved, np.ndarray) else saved.detach().cpu().numpy()
    if mine.dtype != back.dtype or mine.shape != back.shape:
        return False
    left = np.ascontiguousarray(mine).reshape(-1).view(np.uint8)
    right = np.ascontiguousarray(back).reshape(-1).view(np.uint8)
    if left.size != right.size:
        return False
    for at in range(0, left.size, CHUNK):
        if left[at:at + CHUNK].tobytes() != right[at:at + CHUNK].tobytes():
            return False
    return True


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

    def small_into(self, saved, into, placed=None) -> list:
        """Intention: the pair's structure streamed to `into`, with tags for its tensors; returns the tags held.
        `placed` (BUILD_LOG 2739), when given, gets the things put in the book, in order, for back_checked."""
        with self.book.writing():
            out = _Out(into, self.book, placed)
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

    def back_checked(self, kept, placed):
        """Intention (BUILD_LOG 2739): the pair read back for its exact check, one tensor at a time against `placed`
        (what small_into noted): a tensor the book holds exactly is the saved one itself, so no second copy of the
        pair is made; one it does not is what the book holds, and the check names it."""
        source = io.BytesIO(kept) if isinstance(kept, (bytes, bytearray, memoryview)) else kept
        return _Checked(source, self.book, placed).load()
