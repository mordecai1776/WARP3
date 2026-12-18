# WARP3/warp2/workers/marks.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/workers/marks.py
#  Used by   : warp2/workers/standing.py; warp2/workers/tests/.
#  Uses      : warp2/workers/entries.py (one Entry); stdlib re.
#  Description:
#    WHAT ONE ENTRY SHOWS, COUNTED. Every mark here is a thing the entry
#    itself says, not an opinion of it:
#      tests_named      - it names its tests (rule 7 of RULES_FOR_EVERY_WORKER)
#      fails_on_the_old - it says the test fails on the old code, which is the
#                         only thing that proves the test is about the change
#      archived         - it archived what it changed before changing it
#      measured         - it gives a measurement, not only a description
#      installed        - it put something in the tree (archive and tests)
#      recorded_only    - it says plainly that nothing was installed
#      corrects         - it corrects an earlier entry
#      open_said        - it says what is NOT done
#      areas            - the parts of the tree its words name
#    A worker that measures, archives, tests and says what is left undone is
#    doing the work the rules ask for; that is what these count. Nothing here
#    reads whether the work was good - only whether it was done the way the
#    tree asks and whether a later entry had to come back to it (standing.py).
#  User intention (Andrew, 2026-12-17 21:58): "see what you are all best at".
#    Best is measured from the record, by the rules every worker already has.
# ============================================================================
"""What one record entry shows about how its work was done - counted, never judged."""
from __future__ import annotations

import re

# Intention: the parts of the tree an entry's words can name.
AN_AREA = re.compile(r"\b(warp2/[a-z_]+|projects/[a-z_]+|design/[a-z]+|docs|bench|state/[a-z_]+)/")

# Intention: how each mark shows itself in the words of an entry.
SAYS = {
    "tests_named": re.compile(r"^\s*tests?\s*:", re.M | re.I),
    "fails_on_the_old": re.compile(r"fail(s|ed)? on the old", re.I),
    "archived": re.compile(r"^\s*archive\s*:", re.M | re.I),
    "measured": re.compile(r"\bmeasured\b", re.I),
    "recorded_only": re.compile(r"not put in|record only|nothing installed|nothing was installed", re.I),
    "corrects": re.compile(r"\bcorrection\b|\bcorrects\b", re.I),
    "open_said": re.compile(r"^\s*open[,:]|what is not done|not done, plainly", re.M | re.I),
}

# Intention: a BUILD_LOG number named inside an entry's words - how a correction says what it corrects.
A_REFERENCE = re.compile(r"BUILD_LOG (\d+)")


class Marks:
    """Intention: the marks of one entry, each read from its own words."""

    def __init__(self, entry) -> None:
        """Intention: the entry these marks are of."""
        self.entry = entry

    def says(self, mark: str) -> bool:
        """Intention: whether the entry says this mark of itself."""
        return bool(SAYS[mark].search(self.entry.body))

    @property
    def installed(self) -> bool:
        """Intention: something was put in the tree - it archived what it changed AND it named its tests.
        An entry that says plainly that nothing was installed is not installed, whatever else it names."""
        if self.says("recorded_only"):
            return False
        return self.says("archived") and self.says("tests_named")

    @property
    def areas(self) -> set:
        """Intention: the parts of the tree this entry's words name."""
        return set(AN_AREA.findall(self.entry.body))

    @property
    def refers_to(self) -> set:
        """Intention: the entry numbers this entry's words name."""
        return {int(one) for one in A_REFERENCE.findall(self.entry.body)}

    def all(self) -> dict:
        """Intention: every mark of this entry, as one row."""
        row = {name: self.says(name) for name in SAYS}
        row.update(installed=self.installed, areas=sorted(self.areas), refers_to=sorted(self.refers_to),
                   number=self.entry.number, date=self.entry.date, worker=self.entry.worker)
        return row
