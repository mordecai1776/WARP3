# WARP2/projects/behemoth_eye/eye/held_small/pair_form.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/held_small/pair_form.py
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

import torch


class _Out(pickle.Pickler):
    """Intention: a tensor leaves the structure for the book; its tag stays behind."""

    def __init__(self, into, book) -> None:
        """Intention: where the structure is written, and the book the tensors go to."""
        super().__init__(into, protocol=pickle.HIGHEST_PROTOCOL)
        self.book = book

    def persistent_id(self, thing):
        """Intention: a dense tensor is kept in the book; everything else stays in the structure."""
        if not torch.is_tensor(thing) or thing.layout != torch.strided or thing.is_quantized:
            return None
        values = thing.detach().cpu().numpy()
        kind = "parameter" if isinstance(thing, torch.nn.Parameter) else "tensor"
        return (kind, self.book.place(values), bool(thing.requires_grad))  # the whole place, so reading asks no index


class _Back(pickle.Unpickler):
    """Intention: each tag is read from the book and put back where it stood."""

    def __init__(self, source, book) -> None:
        """Intention: the kept structure, and the book its tags point into."""
        super().__init__(source)
        self.book = book

    def persistent_load(self, kept):
        """Intention: the same tensor - kind, whether it learns, and values."""
        kind, place, learns = kept
        tensor = torch.from_numpy(self.book.at(place))
        if kind == "parameter":
            return torch.nn.Parameter(tensor, requires_grad=learns)
        return tensor.requires_grad_(learns) if learns else tensor


class PairForm:
    """Intention: a pair's saved content, held small against a tensor book, and read back."""

    def __init__(self, book) -> None:
        """Intention: the book every tensor is kept in."""
        self.book = book

    def small(self, saved) -> bytes:
        """Intention: the pair's structure with tags for its tensors - all of one pair written as one piece."""
        into = io.BytesIO()
        with self.book.writing():
            _Out(into, self.book).dump(saved)
        return into.getvalue()

    def back(self, kept: bytes):
        """Intention: the pair's saved content again, every tensor back in its place."""
        return _Back(io.BytesIO(kept), self.book).load()
