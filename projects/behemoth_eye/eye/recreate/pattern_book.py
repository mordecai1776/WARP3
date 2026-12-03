# WARP3/projects/behemoth_eye/eye/recreate/pattern_book.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/recreate/pattern_book.py
#  Used by   : recreate/recreation.py, recreate/curriculum.py, recreate/sheet.py, eye/tools/recreate_pictures.py.
#  Uses      : numpy; warp2/record/kept_file.py (read_kept, write_kept - the marks of each restore).
#  Description:
#    The concepts found by recreating pictures. Each is one look's worth of values (a pattern), with no size and
#    no colour of its own: the same pattern is used at any level of the ladder and on any channel, laid stronger,
#    weaker or turned over (a strength below nought). Each keeps where it was found, so a person can look at it
#    and name it. The book starts with the one concept that needs no finding and is already named: "even" - every
#    point of the look alike (how light or dark the look is). It holds the even part of any look exactly.
#    (BUILD_LOG 2281) A NEW CONCEPT IS ONLY WHAT NO HELD CONCEPT HOLDS: what the held concepts already hold of a
#    found pattern is taken off it first, and only if something that can be seen remains is that remainder made a
#    concept. So every concept is new in its own way, no two say the same thing, and the book can never hold more
#    concepts than a look has points - the design is the limit, not a number (the first try made 260 for a look of
#    64 points: they fitted anything by number, not by meaning).
#    (BUILD_LOG 2287) What is left after taking off the held concepts counts as seen only if it is more than
#    rounding: larger than a billionth of the pattern's own size. Before, a pattern the book already held fully
#    left a dust of about 1e-16 that passed a bar of nought and became a false concept (every time, tested).
#    (BUILD_LOG 2314) A KEPT BOOK IS STAMPED, AND EVERY RESTORE LEAVES A MARK. A book kept now carries STAMP (it
#    was made under the 2287 rule). A book without it may hold the old dust concepts, so restoring one is refused
#    unless a person's name is given as asking for it. Every restore - taken or refused - first writes one line
#    (when, the book's path and file date, stamped or not, who asked, taken or refused) to a kept file of marks
#    beside the book, through the kept-file writer, so it outlives anything said on the screen (Grok 811, Muse 2528).
#  User intention (Andrew, 2026-11-26 15:31): "a way to get all of the smaller concepts in the image that we have
#    not labeled yet".
# ============================================================================
"""The patterns found in what recreating a picture left over."""
from __future__ import annotations

import time
from pathlib import Path

import numpy as np

ROUNDING = 1e-9  # Intention: below this share of a pattern's own size, what is left is rounding, not something seen.


STAMP = "BUILD_LOG 2287: only what is more than rounding is a concept"  # Intention: what a book made under 2287 carries.


class UnstampedBook(RuntimeError):
    """Intention: a kept book without the stamp was to be restored and nobody was named as asking for it."""


def _mark(marks, line: dict) -> None:
    """Intention: one more line in the kept file of marks (read whole, added to, written whole, never torn)."""
    if marks is None:
        return
    from warp2.record.kept_file import read_kept, write_kept
    lines = read_kept(marks, list)
    if not isinstance(lines, list):
        raise UnstampedBook(f"{marks} holds {type(lines).__name__}, not a list of marks; left as it is")
    write_kept(marks, lines + [line], indent=1)


class PatternBook:
    """Intention: every found concept - its pattern (unit length), its name, how often it was laid, and where it
    was found."""

    def __init__(self) -> None:
        """Intention: none yet."""
        self.names: list = []
        self.patterns = np.zeros((0, 0))
        self.found: dict = {}
        self.laid: dict = {}
        self.made = 0

    def __len__(self) -> int:
        """Intention: how many concepts."""
        return len(self.names)

    def new_part(self, pattern: np.ndarray) -> np.ndarray:
        """Intention: what of a pattern no held concept holds (taken off twice, so rounding leaves nothing behind)."""
        pattern = np.asarray(pattern, dtype=np.float64).reshape(-1).copy()
        for _ in range(2):
            if len(self.names):
                pattern -= (self.patterns @ pattern) @ self.patterns
        return pattern

    def add(self, pattern: np.ndarray, found: list, seen_from: float = 0.0) -> str:
        """Intention: a new concept from a group of leftovers that came back - only the part of it no held concept
        holds, and only if that part can be seen (larger than `seen_from` at some point); "" when the held concepts
        hold it already. Named by number until a person names it."""
        size = float(np.linalg.norm(np.asarray(pattern, dtype=np.float64)))
        pattern = self.new_part(pattern)
        if float(np.abs(pattern).max()) <= max(float(seen_from), ROUNDING * size):
            return ""
        pattern = pattern / max(float(np.linalg.norm(pattern)), 1e-12)
        self.made += 1
        name = f"found {self.made}"
        self.patterns = pattern.reshape(1, -1) if not len(self.names) else np.vstack([self.patterns, pattern])
        self.names.append(name)
        self.found[name], self.laid[name] = list(found), 0
        return name

    def given(self, name: str, pattern: np.ndarray) -> str:
        """Intention: a concept that is already named, put in the book as it is (nothing if it is there)."""
        if name in self.names:
            return name
        made = self.add(pattern, [])
        self.made -= 1
        self.rename(made, name)
        return name

    def rename(self, old: str, new: str) -> None:
        """Intention: a person names a found concept; it keeps its pattern and where it was found."""
        if new in self.names:
            raise ValueError(f"there is already a concept named {new!r}")
        self.names[self.names.index(old)] = new
        self.found[new], self.laid[new] = self.found.pop(old), self.laid.pop(old)

    def fits(self, rows: np.ndarray, used: np.ndarray | None = None) -> tuple:
        """Intention: for each leftover row, the concept most like it (either way up), how strongly it is there,
        and how alike they are (0..1). `used` (rows by concepts) marks concepts a row has had laid already - a
        concept is laid once on a look. With no concepts: nothing fits."""
        rows = np.asarray(rows, dtype=np.float64)
        if not len(self.names) or rows.shape[0] == 0:
            return np.full(rows.shape[0], -1), np.zeros(rows.shape[0]), np.zeros(rows.shape[0])
        strength = rows @ self.patterns.T
        if used is not None:
            strength = np.where(used, 0.0, strength)
        which = np.abs(strength).argmax(axis=1)
        strongest = strength[np.arange(rows.shape[0]), which]
        size = np.maximum(np.linalg.norm(rows, axis=1), 1e-12)
        return which, strongest, np.abs(strongest) / size

    def kept(self) -> dict:
        """Intention: plain data and one array to keep."""
        return {"names": list(self.names), "patterns": self.patterns.copy(), "found": dict(self.found),
                "laid": dict(self.laid), "made": self.made, "stamp": STAMP}

    @classmethod
    def restore(cls, kept: dict, source="", asked_by: str = "", marks=None) -> "PatternBook":
        """Intention: back as kept. A book without the stamp comes back only when `asked_by` names who asked; the
        line in `marks` (the kept file of marks, when given) is written before the book is taken or refused."""
        stamped = kept.get("stamp") == STAMP
        taken = stamped or bool(str(asked_by).strip())
        where = Path(source) if source else None
        dated = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(where.stat().st_mtime)) \
            if where is not None and where.is_file() else ""
        _mark(marks, {"at": time.strftime("%Y-%m-%d %H:%M:%S"), "book": str(source), "book_date": dated,
                      "stamped": stamped, "asked_by": str(asked_by), "outcome": "taken" if taken else "refused"})
        if not taken:
            raise UnstampedBook(f"the book {source or '(given)'} (file date {dated or 'unknown'}) has no stamp; it may "
                                f"hold the dust concepts from before BUILD_LOG 2287. Name who asks for it to take it.")
        book = cls()
        book.names, book.patterns = list(kept["names"]), np.asarray(kept["patterns"], dtype=np.float64)
        book.found, book.laid, book.made = dict(kept["found"]), dict(kept["laid"]), int(kept["made"])
        return book
