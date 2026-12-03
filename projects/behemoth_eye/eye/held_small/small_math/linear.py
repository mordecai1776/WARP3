# WARP3/projects/behemoth_eye/eye/held_small/small_math/linear.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/small_math/linear.py
#  Used by   : eye/held_small/small_math/layers.py; eye/held_small/tests/.
#  Uses      : eye/held_small/small_math/rows.py (SmallRows); torch.
#  Description:
#    THE WORKING, ON THE SMALL FORM.
#      linear(inputs, small, bias)  - a layer's multiply. Each DISTINCT row is
#        multiplied with the inputs once; its answer is then put in every
#        place that row stands. The same numbers as multiplying the whole
#        weight, to within the rounding of the last digit (the adding is done
#        in another order); the multiplying done is the distinct rows' share
#        of the whole.
#      embedding(ids, small)        - a table's look-up: the kept row for each
#        id. Exact.
#    TALLY counts, for this process, how many rows were asked for and how many
#    were worked - the number that says what the small form saved.
#  User intention (Andrew, 2026-11-11 17:59, on arithmetic on the dehydrated
#    form): "a repeated part worked out once" is what this is. 2026-11-13
#    10:06: "something in place". BUILD_LOG 1600c.
# ============================================================================
"""A layer's multiply and a table's look-up, worked on distinct rows; and the tally of what that saved."""
from __future__ import annotations

import torch

from .rows import SmallRows


class Tally:
    """Intention: how much the small form was asked for and how much it worked, in this process."""

    def __init__(self) -> None:
        """Intention: nothing worked yet."""
        self.calls = 0
        self.rows_asked = 0
        self.rows_worked = 0
        self.made_whole = 0

    def worked(self, asked: int, done: int) -> None:
        """Intention: one working - the rows the whole weight has, and the distinct rows that were multiplied."""
        self.calls += 1
        self.rows_asked += int(asked)
        self.rows_worked += int(done)

    def said(self) -> dict:
        """Intention: the counts as plain numbers."""
        return {"calls": self.calls, "rows_asked": self.rows_asked, "rows_worked": self.rows_worked,
                "made_whole": self.made_whole}


TALLY = Tally()


def linear(inputs: torch.Tensor, small: SmallRows, bias=None) -> torch.Tensor:
    """Intention: inputs times the weight, with each distinct row worked once and its answer put where it stands."""
    once = torch.nn.functional.linear(inputs, small.kept.reshape(small.distinct, -1))
    out = once.index_select(-1, small.where)
    TALLY.worked(small.rows, small.distinct)
    return out if bias is None else out + bias


def embedding(ids: torch.Tensor, small: SmallRows) -> torch.Tensor:
    """Intention: the row for each id, taken from the kept rows - the same vectors the whole table gives."""
    flat = small.where.index_select(0, ids.reshape(-1))
    return small.kept.index_select(0, flat).reshape(tuple(ids.shape) + tuple(small.shape[1:]))
