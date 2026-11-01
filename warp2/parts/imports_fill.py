# WARP2/warp2/parts/imports_fill.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/parts/imports_fill.py
#  Used by   : warp2/parts/builder.py (after the parts are joined).
#  Uses      : warp2/gate/checks.py (which names have no source),
#              warp2/gate/mend.py (the one import each can only mean).
#  Description:
#    The imports of a joined file, done by code: every name used and never
#    bound gets the one import it can only mean — typing, the standard
#    library, the one place in the project that defines it, or the one way
#    accepted files have always imported it. A name with no single answer is
#    left for the gate to name.
#  User intention (Andrew, 2026-09-18):
#    "make everything automations." Imports are a part code can do.
# ============================================================================
from __future__ import annotations

from pathlib import Path

from warp2.gate import checks as c
from warp2.gate.mend import ImportMend


class ImportsFill:
    """Add every import that has exactly one answer; leave the rest."""

    def __init__(self, root, table=None) -> None:
        """Intention: the same mend the loop uses on a refused write."""
        self.root = Path(root)
        self.mend = ImportMend(root, table)

    def __call__(self, path: str, code: str) -> tuple:
        """(the code with imports added, how many lines were added).

        Intention: the gate names at most a few missing names at a time, so
        this repeats until nothing more is found or nothing more can be
        added — it ends because each round either adds a line or stops.
        """
        added = 0
        while True:
            said = c.NAMES_COME_FROM_SOMEWHERE.check(code, {})
            if not said:
                return code, added
            got = self.mend.known_only(self.root / path, code, said)
            if got == code:
                return code, added
            added += len(got.splitlines()) - len(code.splitlines())
            code = got
