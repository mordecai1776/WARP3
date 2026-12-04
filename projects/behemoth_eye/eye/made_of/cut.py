# WARP3/projects/behemoth_eye/eye/made_of/cut.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/made_of/cut.py
#  Used by   : eye/made_of/tests/test_any_array_is_cut_into_its_smaller_things.py; the later stages of
#              docs/MADE_OF_PLAN.md (the kinds that come back, the lessons).
#  Uses      : eye/heads/shapes.py (Shape - a head's shape and its retina: the points one glimpse reads along
#              each axis); numpy; (stdlib) dataclasses, itertools.
#  Description:
#    ANY ARRAY A HEAD READS, CUT INTO ITS SMALLER THINGS. Data is (channels, *axes) in one of the seven shapes.
#    A piece is cut in two along every axis that is still at least two glimpses long, so each half is still a
#    whole glimpse; an axis shorter than that is left whole. A piece no axis of which can be cut is as small as
#    the head reads - one glimpse. Levels come one under another until every piece is that small, so a longer
#    sound or a bigger picture simply has more levels: nothing sets how many, and nothing sets a piece's size
#    but the head's own retina. It is the cut the ladder's looks already make ("the same region looked at twice
#    as closely, in halves"), made on the data so that a piece can be taught as a thing of its own.
#    The pieces of a level are the whole, exactly: every point is in one piece and only one, and put back
#    together they are the array that was cut. Pieces are views - cutting copies nothing.
#  User intention (Andrew, 2026-12-03 16:30): "get that system set up for every modality". Project rule:
#    "the design of the program itself is the limitation needed".
# ============================================================================
"""Cut an array into its smaller things, level by level, in halves, down to one glimpse."""
from __future__ import annotations

import itertools
from dataclasses import dataclass

import numpy as np

from ..heads.shapes import Shape


@dataclass(frozen=True, eq=False)
class Piece:
    """One smaller thing: its data, how many cuts under the whole it is, and where in the whole it sits.

    Intention: `where` is (start, stop) along each axis after the channel axis, in the whole's own points, so a
    piece can always be found again in what it was cut from and a level can be put back together exactly."""

    data: np.ndarray
    level: int
    where: tuple

    def name(self) -> str:
        """Intention: the place as words - "level 2 at 0:8,8:16" - the same for the same cut of any input."""
        return f"level {self.level} at " + ",".join(f"{start}:{stop}" for start, stop in self.where)


def whole(data: np.ndarray, shape: Shape) -> Piece:
    """Intention: the input itself as the first piece. Its axes must be the shape's (after the channel axis)."""
    array = np.asarray(data)
    if array.ndim != shape.axes + 1:
        raise ValueError(f"{shape.name()} data is (channels, {shape.axes} axes); got an array of {array.ndim} axes")
    return Piece(array, 0, tuple((0, int(length)) for length in array.shape[1:]))


def _spans(piece: Piece, shape: Shape) -> list:
    """Intention: for each axis, the spans its halves cover - two where both halves are still a whole glimpse
    long, else the one span it already has."""
    out = []
    for (start, stop), glimpse in zip(piece.where, shape.retina):
        middle = start + (stop - start) // 2
        cut = middle - start >= glimpse
        out.append([(start, middle), (middle, stop)] if cut else [(start, stop)])
    return out


def halves(piece: Piece, shape: Shape) -> list:
    """Intention: the pieces one cut under this one - none when it is already one glimpse along every axis."""
    spans = _spans(piece, shape)
    if all(len(axis) == 1 for axis in spans):
        return []
    out = []
    for where in itertools.product(*spans):
        take = (slice(None),) + tuple(slice(start - own[0], stop - own[0]) for (start, stop), own in zip(where, piece.where))
        out.append(Piece(piece.data[take], piece.level + 1, tuple(where)))
    return out


def levels(data: np.ndarray, shape: Shape) -> list:
    """Intention: every level of the input, the whole first: each level is every piece of the one above cut in
    halves, and a piece that cannot be cut again is carried down as it is, so every level is the whole input."""
    out = [[whole(data, shape)]]
    while True:
        under, cut_any = [], False
        for piece in out[-1]:
            smaller = halves(piece, shape)
            cut_any = cut_any or bool(smaller)
            under.extend(smaller or [piece])
        if not cut_any:
            return out
        out.append(under)


def smallest_first(data: np.ndarray, shape: Shape) -> list:
    """Intention: BOTTOM UP - the smallest things first, then what they make, the whole last; each piece once
    (a piece carried down uncut is given at the level it was first made)."""
    seen, out = set(), []
    for level in reversed(levels(data, shape)):
        for piece in level:
            if piece.where not in seen:
                seen.add(piece.where)
                out.append(piece)
    return out


def put_back(level: list, like: np.ndarray) -> np.ndarray:
    """Intention: a level's pieces set back where they came from - the array that was cut, when the level is
    whole. This is the check that a cut loses nothing and doubles nothing."""
    out = np.empty_like(np.asarray(like))
    filled = np.zeros(out.shape[1:], dtype=np.int64)
    for piece in level:
        take = tuple(slice(start, stop) for start, stop in piece.where)
        out[(slice(None),) + take] = piece.data
        filled[take] += 1
    if not (filled == 1).all():
        raise ValueError("these pieces are not the whole: a point is missing or held twice")
    return out
