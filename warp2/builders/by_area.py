# WARP3/warp2/builders/by_area.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/builders/by_area.py
#  Used by   : warp2/builders/tests/; (next) whoever gives an area to a worker.
#  Uses      : warp2/builders/entries.py (LogEntries, worker_of),
#              warp2/builders/marks.py (Marks), warp2/builders/scores.py
#              (Score.of - the same score, so one part is read the same way
#              as the whole tree); stdlib collections, pathlib.
#  Description:
#    THE SAME SCORE, PART BY PART. warp2/builders already scores each builder
#    over the WHOLE tree (scores.py) and turns that into what it is allowed to
#    do (ability.py). This reads the very same entries and the very same marks
#    and keeps them by the PART of the tree each entry names, so a question
#    like "who should answer for the GUI" has an answer from the record
#    instead of from reputation. A part is the first two steps of a path
#    (warp2/house, projects/behemoth_eye, design/tests) - the shape the tree
#    itself has.
#    An entry that names files in three parts counts once in each of the
#    three: it did work in all of them. `whole()` therefore does not add up to
#    scores.py's own count, and says so.
#  User intention (Andrew, 2026-12-17 21:58): "we need to have all of you work
#    on everything and see what you are all best at and segregate models to
#    continuous task such as one for the gui one for model research and one
#    for another part and so on."
# ============================================================================
"""Each builder's score kept part by part, from the same entries and marks the whole-tree score is read from."""
from __future__ import annotations

import collections
from pathlib import Path

from warp2.builders.entries import LogEntries
from warp2.builders.marks import Marks
from warp2.builders.scores import Score

# Intention: what is counted for a worker in a part.
COUNTED = ("entries", "held", "marked")


def area_of(path: str) -> str:
    """Intention: the part of the tree a file belongs to - the first two steps of its path, which is how the tree
    is already divided. A path with one step only is its own part, and a path whose SECOND step is a file rather
    than a folder belongs to the first step alone (design/ANDREW_DESIGN.md is work in design, not a part of its
    own; found 2026-12-18 when it was given an owner)."""
    steps = str(path).strip("/").split("/")
    if len(steps) < 2:
        return steps[0]
    return steps[0] if "." in steps[1] else "/".join(steps[:2])


class ByArea:
    """Intention: the record read once, as each worker's standing in each part of the tree."""

    def __init__(self, root, state, entries=None, marks=None) -> None:
        """Intention: the tree and its state; a test may hand in its own entries and marks."""
        self.root, self.state = Path(root), Path(state)
        self._entries = entries
        self._marks = marks

    def entries(self) -> list:
        """Intention: every entry of the record, as the builders' own reader gives them."""
        if self._entries is None:
            self._entries = LogEntries(self.root).all()
        return self._entries

    def marks(self) -> dict:
        """Intention: {entry number: [(mark, why)]} - the same marks the whole-tree score is read from."""
        if self._marks is None:
            self._marks = Marks(self.root, self.state).of(self.entries())
        return self._marks

    def counts(self) -> dict:
        """Intention: {worker: {part: {entries, held, marked}}}. An entry naming files in three parts counts in
        each of them, because it did work in each of them."""
        marked = self.marks()
        out: dict = collections.defaultdict(lambda: collections.defaultdict(lambda: dict.fromkeys(COUNTED, 0)))
        for entry in self.entries():
            was_marked = bool(marked.get(entry.number))
            parts = {area_of(name) for name in entry.files()} or {"(no part named)"}
            for part in parts:
                row = out[entry.worker][part]
                row["entries"] += 1
                row["marked"] += int(was_marked)
                row["held"] += int(not was_marked)
        return {who: dict(parts) for who, parts in out.items()}

    def score_in(self, worker: str, area: str, counts=None) -> float:
        """Intention: the worker's score in one part, by the same sum the whole-tree score uses - so a part is
        read the same way as the tree, and one entry in a part stays a whisper beside a hundred. `counts` lets a
        caller that already has the reading hand it in rather than making it again."""
        row = (counts if counts is not None else self.counts()).get(worker, {}).get(area)
        if not row:
            return 0.0
        return Score.of(row["entries"], row["marked"])

    def best_at(self, area: str) -> list:
        """Intention: who should answer for one part, most first - by held work, then by score. Counts only, no
        cutoff: nobody is refused for being under a number, and a worker with nothing there is not in the list."""
        found = []
        counts = self.counts()
        for who, parts in counts.items():
            row = parts.get(area)
            if row and row["entries"]:
                # Intention: one place scores a part - score_in, so best_at and anyone asking a single worker's
                # standing in a part get the same number by the same sum.
                found.append({"worker": who, **row, "score": self.score_in(who, area, counts)})
        return sorted(found, key=lambda one: (one["held"], one["score"]), reverse=True)

    def areas(self) -> list:
        """Intention: every part the record names, the most worked first."""
        seen: collections.Counter = collections.Counter()
        for parts in self.counts().values():
            for part, row in parts.items():
                seen[part] += row["entries"]
        return [part for part, _ in seen.most_common()]

    def whole(self, worker: str) -> dict:
        """Intention: a worker's parts added up, with a plain warning on the count: an entry that named three
        parts is in all three, so this is bigger than the number of entries that worker wrote."""
        parts = self.counts().get(worker, {})
        added = {name: sum(row[name] for row in parts.values()) for name in COUNTED}
        added["counts_an_entry_once_per_part"] = True
        return added
