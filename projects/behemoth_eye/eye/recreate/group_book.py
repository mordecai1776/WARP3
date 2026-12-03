# WARP3/projects/behemoth_eye/eye/recreate/group_book.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/recreate/group_book.py
#  Used by   : recreate/grouping.py, recreate/sheet.py, eye/tools/recreate_pictures.py.
#  Uses      : numpy.
#  Description:
#    The bigger concepts: each is what a look and the looks one step closer inside it show together (an
#    arrangement), found because it came back in more than one picture. Each keeps where it was found, so a person
#    can look at it and name it. A new one is only made when no held one is already as alike to it as the finder
#    asks - so two of them never say the same thing.
#  User intention (Andrew, 2026-11-26 15:31): "a way to get all of the smaller concepts in the image that we have
#    not labeled yet"; 15:56: "get it done" (the grouping across neighbouring looks and levels).
# ============================================================================
"""The bigger concepts: arrangements of looks that came back."""
from __future__ import annotations

import numpy as np


class GroupBook:
    """Intention: every bigger concept - its arrangement (unit length), its name, how often it held a place, and
    where it was found."""

    def __init__(self) -> None:
        """Intention: none yet."""
        self.names: list = []
        self.patterns = np.zeros((0, 0))
        self.found: dict = {}
        self.held: dict = {}
        self.made = 0

    def __len__(self) -> int:
        """Intention: how many bigger concepts."""
        return len(self.names)

    def fits(self, rows: np.ndarray) -> tuple:
        """Intention: for each arrangement, the bigger concept most like it and how alike (-1..1); none held: -1."""
        rows = np.asarray(rows, dtype=np.float64)
        if not len(self.names) or rows.shape[0] == 0:
            return np.full(rows.shape[0], -1), np.full(rows.shape[0], -1.0)
        alike = (rows @ self.patterns.T) / np.maximum(np.linalg.norm(rows, axis=1, keepdims=True), 1e-12)
        which = alike.argmax(axis=1)
        return which, alike[np.arange(rows.shape[0]), which]

    def add(self, pattern: np.ndarray, found: list, need: float) -> str:
        """Intention: a new bigger concept - unless a held one is already alike it beyond `need`; then "" (the held
        one is what came back). Named by number until a person names it."""
        pattern = np.asarray(pattern, dtype=np.float64).reshape(1, -1)
        if float(np.linalg.norm(pattern)) <= 0.0 or float(self.fits(pattern)[1][0]) > float(need):
            return ""
        pattern = pattern / np.linalg.norm(pattern)
        self.made += 1
        name = f"group {self.made}"
        self.patterns = pattern if not len(self.names) else np.vstack([self.patterns, pattern])
        self.names.append(name)
        self.found[name], self.held[name] = list(found), 0
        return name

    def rename(self, old: str, new: str) -> None:
        """Intention: a person names a bigger concept; it keeps its arrangement and where it was found."""
        if new in self.names:
            raise ValueError(f"there is already a bigger concept named {new!r}")
        self.names[self.names.index(old)] = new
        self.found[new], self.held[new] = self.found.pop(old), self.held.pop(old)

    def kept(self) -> dict:
        """Intention: plain data and one array to keep."""
        return {"names": list(self.names), "patterns": self.patterns.copy(), "found": dict(self.found),
                "held": dict(self.held), "made": self.made}

    @classmethod
    def restore(cls, kept: dict) -> "GroupBook":
        """Intention: back as kept."""
        book = cls()
        book.names, book.patterns = list(kept["names"]), np.asarray(kept["patterns"], dtype=np.float64)
        book.found, book.held, book.made = dict(kept["found"]), dict(kept["held"]), int(kept["made"])
        return book
