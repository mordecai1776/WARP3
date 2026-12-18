# WARP3/warp2/builders/owners.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/builders/owners.py
#  Used by   : warp2/builders/tests/; (next) the turn step that keeps the
#              owners current and hands each worker its brief.
#  Uses      : warp2/builders/by_area.py (who has held what, part by part),
#              warp2/builders/notes.py (header_of - a part's own stated
#              intention), warp2/record/kept_file.py (the kept owners file),
#              stdlib pathlib.
#  Description:
#    WHO ANSWERS FOR WHICH PART, GIVEN OUT BY THE RECORD. Nine workers build
#    this tree under one set of rules and none of them has a part of its own,
#    so the same part gets rebuilt by three hands and nobody answers for it.
#    An owner here is not a right and not a fence: everyone may still change
#    any part (that is Andrew's standing rule - "the models must be able to
#    improve ALL parts of the warp itself"). The owner is the one that has to
#    KEEP the part - to see that its pieces are the best that can be there and
#    still do what their own notes say they are there for.
#    Given out by HELD work: installed work in that part that no later entry
#    had to come back to, which by_area reads from the same entries and marks
#    the whole-tree score is read from. A part nobody has held work in has NO
#    owner, and says so; none is guessed.
#    Re-measured every time it is given out. An owner that another worker has
#    passed in that part hands it over, and the file keeps both counts and the
#    day it changed, so nobody has to take it on trust.
#    The brief for one worker is its parts, each with the intention that
#    part's own package header states, in the words whoever built it wrote.
#  User intention (Andrew, 2026-12-17 21:58): "segregate models to continuous
#    task such as one for the gui one for model research and one for another
#    part and so on where when we build that model makes sure the parts of
#    that part it is looking into is the best that can be there and follows
#    the intentions of why it is there."
# ============================================================================
"""Who answers for which part of the tree, given out by held work and re-measured each time."""
from __future__ import annotations

from pathlib import Path

# Intention: where the given-out parts are kept, beside the scores they are given out by.
KEPT = Path("builders") / "owners.json"

# Intention: what by_area calls the entries that name no file of the tree - not a part, and given to nobody.
NO_PART = "(no part named)"


class Owners:
    """Intention: the parts of the tree and who answers for each."""

    def __init__(self, root, state, by_area=None) -> None:
        """Intention: the tree, its state folder, and the part-by-part reading (a test gives its own)."""
        self.root, self.state = Path(root), Path(state)
        self._by_area = by_area

    @property
    def path(self) -> Path:
        """Intention: the kept file this writes."""
        return self.state / KEPT

    def by_area(self):
        """Intention: who has held what, part by part."""
        if self._by_area is None:
            from warp2.builders.by_area import ByArea
            self._by_area = ByArea(self.root, self.state)
        return self._by_area

    def read(self) -> dict:
        """Intention: the parts as they were last given out; nothing when none have been."""
        from warp2.record.kept_file import UnreadableKept, read_kept
        try:
            said = read_kept(self.path, {})
        except UnreadableKept:  # fault: ok - an unreadable file is left as it is; nothing is given out from a guess
            return {}
        return said if isinstance(said, dict) else {}

    def give_out(self, day: str) -> dict:
        """Intention: every part the record names given to whoever has held the most work in it, with what it held
        and what the one before it held. `day` is the date this was decided, from the caller's clock.
        A part nobody has held work in is given to nobody and says why."""
        reading = self.by_area()
        was = self.read()
        out: dict = {}
        for area in reading.areas():
            # Intention: entries that name no file of the tree are not a part of it and are given to nobody
            # (found 2026-12-18: "(no part named)" was handed an owner like any folder).
            if area == NO_PART:
                continue
            best = reading.best_at(area)
            top = next((row for row in best if row["held"]), None)
            before = (was.get(area) or {}).get("worker", "")
            if top is None:
                out[area] = {"worker": "", "why": "nobody has held work in this part yet",
                             "held": 0, "entries": sum(row["entries"] for row in best), "since": day}
                continue
            changed = before and before != top["worker"]
            out[area] = {"worker": top["worker"], "held": top["held"], "entries": top["entries"],
                         "score": top["score"], "since": (was.get(area) or {}).get("since", day) if not changed
                         and before == top["worker"] else day,
                         "why": (f"held the most work here ({top['held']} of {top['entries']} entries)"
                                 + (f"; taken over from {before}" if changed else ""))}
            if changed:
                out[area]["was"] = {"worker": before, "held": (was.get(area) or {}).get("held", 0)}
        self._write(out)
        return out

    def _write(self, out: dict) -> None:
        """Intention: the parts kept whole, through the one door kept files go through."""
        from warp2.record.kept_file import write_kept
        self.path.parent.mkdir(parents=True, exist_ok=True)
        write_kept(self.path, out, indent=1)

    def owner_of(self, area: str) -> str:
        """Intention: who answers for one part now; "" when nobody does."""
        return str((self.read().get(area) or {}).get("worker") or "")

    def areas_of(self, worker: str) -> list:
        """Intention: the parts one worker answers for, in the order the record works them most."""
        said = self.read()
        return [area for area in said if str((said[area] or {}).get("worker")) == str(worker)]
