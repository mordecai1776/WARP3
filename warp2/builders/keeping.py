# WARP3/warp2/builders/keeping.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/builders/keeping.py
#  Used by   : warp2/builders/tests/; (next) the turn step that hands each
#              owner the state of its own part.
#  Uses      : warp2/integrity/discipline.py (uses_problems - the one copy of
#              the per-file rules), warp2/builders/by_area.py (area_of - what
#              part a file belongs to); stdlib pathlib.
#  Description:
#    WHAT KEEPING A PART MEANS, PART ONE: THE HEADERS STILL TELL THE TRUTH.
#    Andrew's standing rule for every file: "Each file will also have a header
#    that will have all files that are using said file and what files it
#    uses." warp2/integrity/discipline.py has always checked that the header
#    FIELDS are there; nothing checked whether what they say is still true. A
#    header that no longer matches the code is worse than a missing one,
#    because it is read and believed.
#    This reads one part of the tree and says which of its files import
#    something their own header does not name, so the worker that answers for
#    that part can see its own work (warp2/builders/owners.py). Only the
#    imports at the TOP of a file are counted - what it needs before it can be
#    loaded - because the warp imports inside functions on purpose to keep its
#    load small, and no header has ever listed those.
#    Measured over the tree's own source on 2026-12-18, before anything was
#    built on it: 3,547 files, 1,987 of them name less than they import, 5,102
#    unsaid imports in all. warp2/work/loop.py alone has 52 imports at its top
#    and names a handful. So this is a reading an owner works through, not a
#    rule the tree is failed by - failing it today would fail more than half
#    the tree at once.
#  User intention (Andrew, 2026-12-17 21:58): "when we build that model makes
#    sure the parts of that part it is looking into is the best that can be
#    there and follows the intentions of why it is there." (Project standard):
#    "Each file will also have a header that will have all files that are
#    using said file and what files it uses."
# ============================================================================
"""What one part of the tree looks like against its own headers: which files say less than they use."""
from __future__ import annotations

from pathlib import Path

# Intention: folders that hold copies, not the tree's own source - the state's kept candidates and last-good
# copies, the vault, the archive and the bytecode cache. Measured: reading them made the drift look four times
# worse than it is (6,674 files of 9,407, against 1,987 of 3,547 source files).
NOT_SOURCE = frozenset({"archive", "__pycache__", ".git", "state", "vault"})


class Keeping:
    """Intention: one part of the tree, read against what its own headers say."""

    def __init__(self, root, problems=None) -> None:
        """Intention: the tree, and how a file is checked (a test gives its own)."""
        self.root = Path(root)
        if problems is None:
            from warp2.integrity.discipline import uses_problems
            problems = uses_problems
        self.problems = problems

    def files_in(self, area: str) -> list:
        """Intention: the tree's own source files in one part - no copies, no cache."""
        from warp2.builders.by_area import area_of
        home = self.root / area
        if not home.exists():
            return []
        found = []
        for path in sorted(home.rglob("*.py")):
            rel = path.relative_to(self.root).as_posix()
            if NOT_SOURCE & set(path.relative_to(self.root).parts):
                continue
            if area_of(rel) == area:
                found.append(path)
        return found

    def of(self, area: str) -> dict:
        """Intention: {file: [what its header does not say]} for the files of one part that say less than they
        import. A file whose header is true is not in the answer."""
        out = {}
        for path in self.files_in(area):
            found = self.problems(path, self.root)
            if found:
                out[path.relative_to(self.root).as_posix()] = found
        return out

    def said(self, area: str) -> dict:
        """Intention: the one line an owner is handed about its part - how many files it holds, how many of them
        say less than they use, and how many things go unsaid in all."""
        drifted = self.of(area)
        return {"area": area, "files": len(self.files_in(area)), "drifted": len(drifted),
                "unsaid": sum(len(rows) for rows in drifted.values())}
