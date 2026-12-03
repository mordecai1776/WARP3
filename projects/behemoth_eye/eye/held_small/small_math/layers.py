# WARP3/projects/behemoth_eye/eye/held_small/small_math/layers.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/small_math/layers.py
#  Used by   : warp2/house/held_small/small_fill.py (put into a house model
#              while it is filled from the book); eye/held_small/tests/.
#  Uses      : eye/held_small/small_math/rows.py (SmallRows), linear.py
#              (linear, embedding, TALLY); torch.
#  Description:
#    A LAYER AND A TABLE THAT HOLD THEIR WEIGHT IN THE SMALL FORM. Each takes
#    the place of the ordinary one (torch.nn.Linear, torch.nn.Embedding) and
#    gives the same answers; its weight is the distinct rows and where each
#    goes, and is never made whole to be run. FOR USE, NOT YET FOR TEACHING:
#    the kept rows do not learn (Andrew, 2026-11-11: "for use first"). A part
#    of a model that asks one of these for its `weight` is given it made
#    whole, and that is counted (TALLY.made_whole) - so nothing breaks, and
#    the count says where the form was gone around.
#  User intention (Andrew, 2026-11-13 10:06): "something greater that allowed
#    the models to be used in a dehydrated form ... build something for that
#    just to have something in place". BUILD_LOG 1600c.
# ============================================================================
"""A layer and a table run from their distinct rows, in place of the ordinary ones."""
from __future__ import annotations

import torch

from .linear import TALLY, embedding, linear
from .rows import SmallRows


class SmallLinear(torch.nn.Linear):
    """Intention: a layer whose weight is kept and worked as its distinct rows."""

    def __init__(self, small: SmallRows, bias=None) -> None:
        """Intention: the weight in the small form, and the layer's own bias (as the ordinary layer held it)."""
        # Intention (Andrew, 2026-11-19): PEFT recognizes the linear contract without allocating a dense weight.
        torch.nn.Module.__init__(self)
        self.register_buffer("kept", small.kept)
        self.register_buffer("where", small.where)
        self.shape = small.shape
        self.out_features, self.in_features = int(small.shape[0]), int(small.kept[0].numel())
        self.bias = bias if bias is not None else None

    def small(self) -> SmallRows:
        """Intention: the weight as it is held now (wherever the layer was moved to)."""
        return SmallRows(self.kept, self.where, self.shape)

    @property
    def weight(self) -> torch.Tensor:
        """Intention: for a part that asks for the whole weight - made whole for it, and counted."""
        TALLY.made_whole += 1
        return self.small().whole()

    def forward(self, inputs: torch.Tensor) -> torch.Tensor:
        """Intention: the layer's answer, each distinct row worked once."""
        return linear(inputs, self.small(), self.bias)


class SmallEmbedding(torch.nn.Module):
    """Intention: a table whose rows are kept once each."""

    def __init__(self, small: SmallRows, padding_idx=None) -> None:
        """Intention: the table in the small form."""
        super().__init__()
        self.register_buffer("kept", small.kept)
        self.register_buffer("where", small.where)
        self.shape = small.shape
        self.num_embeddings, self.embedding_dim = int(small.shape[0]), int(small.kept[0].numel())
        self.padding_idx = padding_idx

    def small(self) -> SmallRows:
        """Intention: the table as it is held now."""
        return SmallRows(self.kept, self.where, self.shape)

    @property
    def weight(self) -> torch.Tensor:
        """Intention: for a part that asks for the whole table - made whole for it, and counted."""
        TALLY.made_whole += 1
        return self.small().whole()

    def forward(self, ids: torch.Tensor) -> torch.Tensor:
        """Intention: the vector for each id."""
        return embedding(ids, self.small())
