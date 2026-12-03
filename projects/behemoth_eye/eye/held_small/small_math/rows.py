# WARP3/projects/behemoth_eye/eye/held_small/small_math/rows.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/small_math/rows.py
#  Used by   : eye/held_small/small_math/linear.py, layers.py;
#              warp2/house/held_small/weights_form.py (rows_of - a kept
#              tensor handed on in this form); eye/held_small/tests/.
#  Uses      : eye/held_small/forms.py (distinct_rows - the same rule the
#              book's form 4 keeps by); numpy, torch.
#  Description:
#    A WEIGHT AS ITS DISTINCT ROWS, EACH KEPT ONCE, AND WHERE EACH GOES.
#    `kept` holds each different row once; `where` says, for every row of the
#    weight, which kept row it is. A row is everything under one place of the
#    first dimension: a node's weights in a layer, a token's vector in a
#    table, a filter. Made from the book's kept parts (`from_parts` - nothing
#    is made whole) or from a whole tensor (`of`). `whole()` gives the tensor
#    back, bit for bit.
#  User intention (Andrew, 2026-11-13 10:06): "build something for that just
#    to have something in place and then we will alter or refine from there."
#    BUILD_LOG 1600c.
# ============================================================================
"""A weight as its distinct rows, each kept once, and where each goes."""
from __future__ import annotations

import numpy as np
import torch

from ..forms import distinct_rows


class SmallRows:
    """Intention: one weight in the form the small arithmetic works on - distinct rows and the place of each."""

    def __init__(self, kept: torch.Tensor, where: torch.Tensor, shape) -> None:
        """Intention: the distinct rows, which of them each row is, and the shape the whole weight has."""
        self.kept = kept
        self.where = where.long()
        self.shape = tuple(int(n) for n in shape)

    @classmethod
    def of(cls, whole: torch.Tensor) -> "SmallRows":
        """Intention: a whole weight of two or more dimensions as its distinct rows (told apart by their bytes)."""
        if whole.dim() < 2 or whole.numel() == 0:
            raise ValueError("a weight of two or more dimensions with something in it has rows; this one has none")
        held = whole.detach().cpu().contiguous()
        as_bytes = held.reshape(int(held.shape[0]), -1).view(torch.uint8).numpy()
        met, where = distinct_rows(as_bytes)
        first = torch.from_numpy(met).to(whole.device)
        return cls(whole.detach().index_select(0, first), torch.from_numpy(where).to(whole.device), whole.shape)

    @classmethod
    def from_parts(cls, distinct: np.ndarray, where: np.ndarray, shape, kind=None) -> "SmallRows":
        """Intention: the form straight from what the book keeps (forms.py Rows.parts) - as `kind` when the book
        keeps the values as whole numbers of the same width (half-precision kinds numpy cannot name)."""
        kept = torch.from_numpy(distinct)
        if kind is not None and kept.dtype != kind:
            kept = kept.view(kind)
        return cls(kept, torch.from_numpy(where.astype(np.int64)), shape)

    @property
    def rows(self) -> int:
        """Intention: how many rows the whole weight has."""
        return int(self.where.shape[0])

    @property
    def distinct(self) -> int:
        """Intention: how many different rows there are - what is worked."""
        return int(self.kept.shape[0])

    def to(self, device=None, dtype=None) -> "SmallRows":
        """Intention: the same form on another device, or with its values in another kind."""
        kept = self.kept.to(device=device, dtype=dtype) if dtype is not None else self.kept.to(device=device)
        return SmallRows(kept, self.where.to(device=device), self.shape)

    def whole(self) -> torch.Tensor:
        """Intention: the weight made whole - every row back in its place, bit for bit."""
        return self.kept.index_select(0, self.where).reshape(self.shape)
