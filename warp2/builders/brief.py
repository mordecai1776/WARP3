# WARP3/warp2/builders/brief.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/builders/brief.py
#  Used by   : warp2/builders/tests/; (next) the turn step that hands each
#              worker its standing brief.
#  Uses      : warp2/builders/owners.py (who answers for which part),
#              warp2/builders/notes.py (header_of - a part's own stated
#              intention), stdlib pathlib.
#  Description:
#    WHAT ONE WORKER IS ANSWERING FOR, IN WORDS IT CAN BE HANDED. An owner is
#    no use as a line in a file: the workers here are given their work as
#    text (design/RULES_FOR_EVERY_WORKER.md has a section headed "Paste into
#    every hourly worker's prompt"). This writes that text for one worker: the
#    parts it answers for, what each part's own package header says it is
#    there for - in the words whoever built it wrote, never reworded - and the
#    two things keeping a part means, from Andrew's own sentence: that its
#    pieces are the best that can be there, and that they still do what their
#    notes say they are there for.
#    A part whose package states no intention is said to state none. That is
#    worth seeing: a part nobody ever said the purpose of cannot be kept to
#    its purpose, and the first job in it is to ask Andrew what it is for.
#  User intention (Andrew, 2026-12-17 21:58): "when we build that model makes
#    sure the parts of that part it is looking into is the best that can be
#    there and follows the intentions of why it is there."
# ============================================================================
"""The standing brief for one worker: the parts it answers for and what each part says it is there for."""
from __future__ import annotations

from pathlib import Path


class Brief:
    """Intention: one worker's parts and what each is there for."""

    def __init__(self, owners) -> None:
        """Intention: the given-out parts this brief is read from."""
        self.owners = owners

    def intention_of(self, area: str) -> str:
        """Intention: what a part says it is there for, from its package header - "User intention" when it has one,
        else "Description"; "" when the part states neither."""
        from warp2.builders.notes import header_of
        home = Path(self.owners.root) / area
        for name in ("__init__.py", ""):
            said = header_of(home / name) if name else {}
            if said.get("User intention"):
                return said["User intention"]
            if said.get("Description"):
                return said["Description"]
        return ""

    def parts_of(self, worker: str) -> list:
        """Intention: one row a part - the part, what it is there for, and what the record says the worker holds
        there."""
        said = self.owners.read()
        rows = []
        for area in self.owners.areas_of(worker):
            row = said.get(area) or {}
            rows.append({"area": area, "intention": self.intention_of(area),
                         "held": int(row.get("held") or 0), "entries": int(row.get("entries") or 0),
                         "since": str(row.get("since") or "")})
        return rows

    def words(self, worker: str) -> str:
        """Intention: the brief as the text a worker is handed. Plain words, and nothing in it that the record or
        the parts' own headers do not say."""
        rows = self.parts_of(worker)
        if not rows:
            return (f"{worker} answers for no part of the tree yet. Work anywhere; a part is given to whoever has "
                    f"held the most work in it.")
        lines = [f"{worker}, you answer for {len(rows)} part(s) of this tree. Everyone may still change any part; "
                 f"answering for one means keeping it: seeing that its pieces are the best that can be there, and "
                 f"that they still do what their notes say they are there for.", ""]
        for row in rows:
            lines.append(f"- {row['area']} (held {row['held']} of {row['entries']} entries here, since "
                         f"{row['since']})")
            unsaid = "NOTHING IS STATED - ask Andrew what this part is for before changing it"
            lines.append(f"    it is there for: {row['intention'] or unsaid}")
        return "\n".join(lines)
