# WARP3/projects/behemoth_eye/eye/recreate/grouping.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/recreate/grouping.py
#  Used by   : recreate/curriculum.py, eye/tools/recreate_pictures.py; recreate/tests.
#  Uses      : recreate/group_book.py, recreate/recreation.py (Drawn), eye/ladder/looks.py (children - the
#              ladder's own way from a look to the looks inside it), eye/painter.py (PICTURE),
#              eye/hidden_finder.py (HiddenFinder); numpy, torch.
#  Description:
#    THE SECOND LAYER OF FINDING. One look holds only 64 things (BUILD_LOG 2281), so what a person would name is
#    not one look: it is which one-look concepts go together - a look and the looks one step closer inside it. For
#    every look that has looks inside it, what was laid on it and on each of them is put side by side: an
#    arrangement. An arrangement a bigger concept is alike enough to (the hidden finder's own measure) is held by
#    it. The rest go to the finder; those that come back in more than one picture become bigger concepts.
#  User intention (Andrew, 2026-11-26 15:31): "a way to get all of the smaller concepts in the image that we have
#    not labeled yet"; 15:56: "get it done".
# ============================================================================
"""Which one-look concepts go together: a look and the looks inside it."""
from __future__ import annotations

import numpy as np
import torch

from ..hidden_finder import HiddenFinder
from ..ladder.looks import children
from ..painter import PICTURE
from .group_book import GroupBook
from .recreation import Drawn


def inside(looks: list) -> list:
    """Intention: for each look of a level, how many looks are one step closer inside it (none when it is as close
    as looking goes) - in the order the next level holds them."""
    return [len(children(look, PICTURE, 0)) if max(look.step) > 1.0 else 0 for look in looks]


def arrangements(drawn: Drawn) -> tuple:
    """Intention: every arrangement of one recreated picture - (rows, notes): a row is what was laid on a look and
    then on each look inside it, each with its even part taken off; the note says where. Only looks with the usual
    number inside them make a row (the rows must be one width), and only where something besides the even part was
    laid. (The even part is how light a look is: left in, it was most of every row, and five bigger concepts held
    every arrangement of every photo by lightness alone - measured 2026-11-26.)"""
    rows, notes = [], []
    shapes = [laid - laid.mean(axis=1, keepdims=True) for laid in drawn.laid]
    for level in range(len(drawn.levels) - 1):
        counts = inside(drawn.levels[level])
        if not any(counts):
            continue
        usual = max(set(c for c in counts if c), key=[c for c in counts if c].count)
        start = 0
        for at, count in enumerate(counts):
            if count == usual and start + count <= len(shapes[level + 1]):
                row = np.concatenate([shapes[level][at]] + [shapes[level + 1][start + k] for k in range(count)])
                if float(np.abs(row).max()) > 0.0:
                    look = drawn.levels[level][at]
                    rows.append(row)
                    notes.append({"picture": drawn.name, "level": level, "inside": count,
                                  "center": [float(v) for v in look.center], "step": [float(v) for v in look.step]})
            start += count
    widths = {len(r) for r in rows}
    if len(widths) > 1:
        keep = max(widths, key=[len(r) for r in rows].count)
        rows, notes = [r for r in rows if len(r) == keep], [n for r, n in zip(rows, notes) if len(r) == keep]
    return (np.stack(rows) if rows else np.zeros((0, 1))), notes


class Grouping:
    """Intention: finds and holds the bigger concepts of recreated pictures."""

    def __init__(self, book: GroupBook | None = None, finder: HiddenFinder | None = None) -> None:
        """Intention: a book of bigger concepts (empty at first) and the finder that decides what came back."""
        self.book = book if book is not None else GroupBook()
        self.finder = finder if finder is not None else HiddenFinder()

    def _alike_enough(self) -> float:
        """Intention: how alike an arrangement and a bigger concept must be - the finder's own measure; nothing is
        held before it is known."""
        return self.finder._beyond_usual() if self.finder.usual is not None else float("inf")

    def learn(self, drawn: Drawn, learn: bool = True) -> dict:
        """Intention: one recreated picture's arrangements - how many, how many a bigger concept held, how much of
        what they show the bigger concepts give back, and the bigger concepts made of the ones that came back."""
        rows, notes = arrangements(drawn)
        if len(self.book) and rows.shape[1] != self.book.patterns.shape[1]:
            return {"arrangements": 0, "held": 0, "made": [], "accounted": 0.0, "size": 0.0}
        need = self._alike_enough()
        which, alike = self.book.fits(rows)
        held = alike > need
        for concept, times in zip(*np.unique(which[held], return_counts=True)):
            self.book.held[self.book.names[int(concept)]] += int(times)
        made = []
        if learn and rows.shape[0]:
            left = np.flatnonzero(~held)
            given = torch.from_numpy(rows[left]).float() if len(left) else torch.zeros(0, rows.shape[1])
            for group in self.finder.offer(drawn.name, given, [notes[int(i)] for i in left]):
                found = [n for per_piece in group.notes.values() for n in per_piece if n is not None]
                name = self.book.add(group.mean.numpy(), found, self._alike_enough())
                if name:
                    made.append(name)
        # Intention: "held" only says alike enough; `accounted` says how much - of all that the arrangements show,
        # the share their bigger concepts give back (each arrangement's likeness squared, weighed by its size).
        size = (rows ** 2).sum(axis=1)
        accounted = float((np.clip(alike, 0.0, 1.0) ** 2 * size).sum() / size.sum()) if size.sum() > 0 else 0.0
        return {"arrangements": int(rows.shape[0]), "held": int(held.sum()), "made": made,
                "accounted": accounted * float(size.sum()), "size": float(size.sum())}
