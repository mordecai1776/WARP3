# WARP3/warp2/workers/standing.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/workers/standing.py
#  Used by   : warp2/workers/tests/; (next) the turn step that keeps it current.
#  Uses      : warp2/workers/{entries,marks}.py; stdlib collections.
#  Description:
#    WHERE EACH WORKER'S WORK HAS HELD, PART BY PART. Reads the whole record
#    once and gathers, for each worker and each part of the tree:
#      entries      - how many of its entries name that part
#      installed    - how many of those put something in (archived + tested)
#      held         - installed, less the ones a later entry had to correct
#      corrected    - how many a later entry came back to
#      tested       - how many named tests that fail on the old code
#      measured     - how many gave a measurement
#      open_said    - how many said what was left undone
#    "held" is the one that matters: work that went in and nobody had to come
#    back to. `best_at` ranks workers in a part by held work, then by tested
#    work - both counts, never a cutoff, so a worker with one held change is
#    behind one with ten and nothing is refused for being under a number.
#    A correction is read from the record itself: an entry that says it is a
#    correction and names an earlier entry's number marks that entry corrected.
#  User intention (Andrew, 2026-12-17 21:58): "see what you are all best at and
#    segregate models to continuous task such as one for the gui one for model
#    research and one for another part".
# ============================================================================
"""Where each worker's work has held, part by part - the reading that an area is given out by."""
from __future__ import annotations

import collections

from warp2.workers.entries import BuildLog
from warp2.workers.marks import Marks

# Intention: the marks counted for each worker in each part.
COUNTED = ("entries", "installed", "held", "corrected", "tested", "measured", "open_said")


class Standing:
    """Intention: the whole record read once, as how each worker has done in each part."""

    def __init__(self, log) -> None:
        """Intention: the record to read (a BuildLog, so a test can give its own text)."""
        self.log = log if isinstance(log, BuildLog) else BuildLog(str(log))
        self.rows = None

    @classmethod
    def at(cls, root) -> "Standing":
        """Intention: the standing of a WARP tree's own record."""
        return cls(BuildLog.at(root))

    def _read(self) -> dict:
        """Intention: read the record once - the marks of every entry, and which entries were corrected later."""
        if self.rows is not None:
            return self.rows
        marks = [Marks(entry).all() for entry in self.log.entries()]
        corrected = set()
        for row in marks:
            if row["corrects"]:
                corrected |= set(row["refers_to"])
        self.rows = {"marks": marks, "corrected": corrected}
        return self.rows

    def by_worker_and_area(self) -> dict:
        """Intention: {worker: {area: {counts}}} - every count that the record can say."""
        read = self._read()
        out: dict = collections.defaultdict(lambda: collections.defaultdict(lambda: dict.fromkeys(COUNTED, 0)))
        for row in read["marks"]:
            who = row["worker"]
            if not who:
                continue
            was_corrected = row["number"] in read["corrected"]
            for area in row["areas"] or ["(no part named)"]:
                counts = out[who][area]
                counts["entries"] += 1
                counts["installed"] += int(row["installed"])
                counts["held"] += int(row["installed"] and not was_corrected)
                counts["corrected"] += int(was_corrected)
                counts["tested"] += int(row["fails_on_the_old"])
                counts["measured"] += int(row["measured"])
                counts["open_said"] += int(row["open_said"])
        return {who: dict(areas) for who, areas in out.items()}

    def totals(self) -> dict:
        """Intention: {worker: {counts}} with each ENTRY counted ONCE. by_worker_and_area counts an entry in
        every part it names, so adding those up counts an entry that named five parts five times - a total read
        that way says 2,874 entries where the record holds 1,400."""
        read = self._read()
        out: dict = collections.defaultdict(lambda: dict.fromkeys(COUNTED, 0))
        for row in read["marks"]:
            who = row["worker"]
            if not who:
                continue
            was_corrected = row["number"] in read["corrected"]
            counts = out[who]
            counts["entries"] += 1
            counts["installed"] += int(row["installed"])
            counts["held"] += int(row["installed"] and not was_corrected)
            counts["corrected"] += int(was_corrected)
            counts["tested"] += int(row["fails_on_the_old"])
            counts["measured"] += int(row["measured"])
            counts["open_said"] += int(row["open_said"])
        return dict(out)

    def best_at(self, area: str) -> list:
        """Intention: the workers who have held the most work in one part, most first. Counts only: held work,
        then work whose tests failed on the old code. A worker with none in that part is not in the list."""
        found = []
        for who, areas in self.by_worker_and_area().items():
            counts = areas.get(area)
            if counts and counts["entries"]:
                found.append({"worker": who, **counts})
        return sorted(found, key=lambda row: (row["held"], row["tested"], row["entries"]), reverse=True)

    def areas(self) -> list:
        """Intention: every part the record names, the most worked first."""
        seen: collections.Counter = collections.Counter()
        for areas in self.by_worker_and_area().values():
            for area, counts in areas.items():
                seen[area] += counts["entries"]
        return [area for area, _ in seen.most_common()]
