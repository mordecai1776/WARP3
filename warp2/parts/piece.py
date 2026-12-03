# WARP3/warp2/parts/piece.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/parts/piece.py
#  Used by   : warp2/parts/builder.py.
#  Uses      : stdlib dataclasses.
#  Description:
#    The record of one part of a task: what it was, who did it (code or which
#    model), how many tries it took, and why it was turned down if it was.
#  User intention (Andrew, 2026-09-18):
#    "do every part of a task with smaller or simpler parts." The record is
#    what shows which parts code already does and which still need a model.
# ============================================================================
from __future__ import annotations

from dataclasses import asdict, dataclass

CODE = "code"


@dataclass
class Piece:
    """One part: its name, its role, who did it, tries, and the last complaint.

    Intention: journalled with the attempt, so the record says part by part
    where the work went — the evidence for pushing the next part down to code.
    """

    name: str
    role: str
    by: str = ""
    tries: int = 0
    issue: str = ""

    def says(self) -> dict:
        """Intention: a plain dict, the shape the journal keeps."""
        return asdict(self)
