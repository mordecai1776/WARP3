# WARP3/projects/behemoth_eye/eye/recreate/recreation.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/recreate/recreation.py
#  Used by   : recreate/curriculum.py, eye/tools/recreate_pictures.py; recreate/tests.
#  Uses      : recreate/leftover.py, recreate/pattern_book.py, eye/painter.py (looks_by_level),
#              eye/hidden_finder.py (HiddenFinder - which leftovers that came back are a concept); numpy, torch.
#  Description:
#    One picture recreated. The canvas starts empty (grey). Level by level, coarse to fine, each look's leftover
#    (what the picture shows there less what the canvas shows there) is read, one row for each channel. Its even
#    part (the named concept "even") is laid first. Then, while a concept fits what remains of the row - more alike
#    than leftovers usually are to each other, the hidden finder's own measure - that concept is laid at the
#    strength it is there and taken off the row. What remains that can still be seen is unexplained: something no
#    concept holds. After the last level the unexplained rows of every level go to the hidden finder; the groups that
#    have come back in more than one picture become concepts. What is still left is kept as the picture's own
#    difference, in whole grey steps, so the picture comes back exactly.
#  User intention (Andrew, 2026-11-26 15:31): "we need to do training where it recreates a exact image but we need
#    a way to get all of the smaller concepts in the image that we have not labeled yet".
# ============================================================================
"""One picture recreated from the concepts held, and what it left over."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import torch

from ..hidden_finder import HiddenFinder
from ..painter import looks_by_level
from . import leftover
from .pattern_book import PatternBook


@dataclass
class Drawn:
    """Intention: what recreating one picture gave - the drawing, the difference that makes it exact, the concepts
    laid in the order they were laid (`order`: for each round of laying at a level, which concepts - by their place
    in the book - on which looks and channels, how strongly), and how much of the picture the concepts held."""

    name: str
    canvas: np.ndarray
    difference: np.ndarray
    order: list = field(default_factory=list)
    rows: int = 0
    nothing_there: int = 0
    explained: int = 0
    unexplained: int = 0
    made: list = field(default_factory=list)
    # Intention (BUILD_LOG 2283): for each level, its looks and what was laid on each (the channels added) - what
    # the grouping reads to find which one-look concepts go together (recreate/grouping.py).
    levels: list = field(default_factory=list)
    laid: list = field(default_factory=list)

    def picture(self) -> np.ndarray:
        """Intention: the picture again, exactly - the drawing and its difference."""
        return leftover.put_back(self.canvas, self.difference)

    def laid_names(self, book: PatternBook) -> list:
        """Intention: the names of the concepts laid, in order, each once for each round it was laid in."""
        return [book.names[int(c)] for step in self.order for c in np.unique(step["concept"])]

    def left(self) -> float:
        """Intention: how far the drawing alone is from the picture - the mean difference, in grey steps."""
        return float(np.abs(self.difference).mean())

    def share_explained(self) -> float:
        """Intention: of the places where there was something to explain, the share a concept held."""
        asked = self.explained + self.unexplained
        return self.explained / asked if asked else 1.0


class Recreation:
    """Intention: recreates pictures from one book of concepts, and grows the book from what is left over."""

    def __init__(self, book: PatternBook | None = None, finder: HiddenFinder | None = None) -> None:
        """Intention: a book to draw from (empty at first) and the finder that decides what came back."""
        self.book = book if book is not None else PatternBook()
        self.finder = finder if finder is not None else HiddenFinder()

    def _alike_enough(self) -> float:
        """Intention: how alike a leftover and a concept must be for the concept to hold it - the finder's own
        measure (the usual likeness of leftovers, and how much that varies); nothing fits before it is known."""
        return self.finder._beyond_usual() if self.finder.usual is not None else float("inf")

    def _lay_part(self, drawn: Drawn, level: int, channels: int, even: int, need: float, rows: np.ndarray,
                  laying: np.ndarray, asked: np.ndarray, start: int, end: int) -> None:
        """Intention: rows start..end of one level - the even part first ("even" holds it exactly, so it needs no
        likeness test), then every concept that fits what remains, each once on a row; what is laid is added to
        `laying` and taken off `rows`, and the order is written down."""
        part = rows[start:end]
        used = np.zeros((part.shape[0], len(self.book)), dtype=bool)
        which = np.full(part.shape[0], even)
        strength = part @ self.book.patterns[even]
        held = asked[start:end].copy()
        while held.any():
            taken = strength[held, None] * self.book.patterns[which[held]]
            laying[start:end][held] += taken
            part[held] -= taken
            at = np.flatnonzero(held)
            used[at, which[at]] = True
            for concept, times in zip(*np.unique(which[at], return_counts=True)):
                self.book.laid[self.book.names[int(concept)]] += int(times)
            # Intention: the order kept as arrays, one entry for each round of laying (a whole picture lays
            # hundreds of thousands of times - one small record for each ran the machine out of memory, measured
            # 2026-11-26).
            drawn.order.append({"level": level, "concept": which[at].astype(np.int32),
                                "look": ((at + start) // channels).astype(np.int32),
                                "channel": ((at + start) % channels).astype(np.int8),
                                "strength": strength[at].astype(np.float32)})
            there = np.abs(part).max(axis=1) > leftover.UNSEEN
            which, strength, alike = self.book.fits(part, used)
            held = there & (alike > need) & (np.abs(strength) > 0.0)

    def draw(self, name: str, picture: np.ndarray, learn: bool = True) -> Drawn:
        """Intention: the picture recreated, coarse to fine; with `learn`, its unexplained leftovers offered to the
        finder and the concepts that came of it added to the book (they are drawn with from the next picture)."""
        picture = np.asarray(picture, dtype=np.uint8)
        wanted = leftover.values_of(picture)
        canvas = np.zeros_like(wanted)
        drawn = Drawn(str(name), canvas, leftover.difference(picture, canvas))
        need = self._alike_enough()
        unexplained, notes = [], []
        for level, looks in enumerate(looks_by_level(tuple(picture.shape[1:]))):
            shows = leftover.read(canvas, looks)
            left = leftover.read(wanted, looks) - shows
            channels = left.shape[1]
            rows = left.reshape(-1, left.shape[-1]).copy()
            even = self.book.names.index(self.book.given("even", np.ones(rows.shape[1])))
            asked = np.abs(rows).max(axis=1) > leftover.UNSEEN
            laying = np.zeros_like(rows)
            # Intention: the rows are gone through a part at a time, each part small enough that the table of every
            # row against every concept is no larger than the rows themselves (worked out from their sizes - a whole
            # level against every concept at once took more memory than the machine had, measured 2026-11-26).
            part_rows = max(1, (rows.shape[0] * rows.shape[1]) // max(len(self.book), rows.shape[1]))
            for start in range(0, rows.shape[0], part_rows):
                self._lay_part(drawn, level, channels, even, need, rows, laying, asked, start,
                               min(rows.shape[0], start + part_rows))
            there = np.abs(rows).max(axis=1) > leftover.UNSEEN
            drawn.rows += len(rows)
            drawn.nothing_there += int((~asked).sum())
            drawn.explained += int((asked & ~there).sum())
            drawn.unexplained += int(there.sum())
            for at in np.flatnonzero(there):
                unexplained.append(rows[at].copy())
                look = looks[int(at) // channels]
                notes.append({"picture": str(name), "level": level, "channel": int(at) % channels,
                              "center": [float(v) for v in look.center], "step": [float(v) for v in look.step]})
            drawn.levels.append(looks)
            drawn.laid.append(laying.reshape(left.shape).sum(axis=1).astype(np.float32))
            touched = sorted({int(at) // channels for at in np.flatnonzero(np.abs(laying).max(axis=1) > 0.0)})
            if touched:
                values = shows + laying.reshape(left.shape)
                canvas = leftover.lay(canvas, [looks[i] for i in touched], values[touched])
        drawn.canvas, drawn.difference = canvas, leftover.difference(picture, canvas)
        if learn:
            given = torch.from_numpy(np.stack(unexplained)).float() if unexplained else torch.zeros(0, 1)
            for group in self.finder.offer(str(name), given, notes):
                found = [n for per_piece in group.notes.values() for n in per_piece if n is not None]
                # Intention (BUILD_LOG 2281): only what no held concept holds of it, and only if that can be seen in
                # a picture file (leftover.UNSEEN - half a grey step).
                made = self.book.add(group.mean.numpy(), found, leftover.UNSEEN)
                if made:
                    drawn.made.append(made)
        return drawn
