# WARP3/projects/behemoth_eye/eye/held_apart.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_apart.py
#  Used by   : eye/keeping.py (_apart: the held-back pieces kept in their own
#              small form beside the Eye's own file; load: the baseline).
#  Uses      : nothing (reads eye.held only).
#  Description:
#    THE HELD-BACK PIECES ARE KEPT APART FROM THE EYE'S OWN FILE (BUILD_LOG
#    2743). Measured 2026-12-06: of the Eye's 93 MB own file, 70 MB was
#    eye.held (520 names, 1,775 pieces, mostly the pictures' web-tag
#    records), and every save rewrote and read back all 93 MB (60 s + 53 s)
#    even when no pair was written. Held apart like the master and the
#    activation layers (#128), the pieces are written only when they
#    changed. HeldMark says when they did: which names, how many pieces
#    each, and which piece objects stand there - a piece added, dropped or
#    replaced changes it. Not an identity proof; like the pairs'
#    fingerprint it is this process's own record, and a held file another
#    process wrote is still written again (keeping.py's stamp check).
#  User intention (Andrew, 2026-10-16): fix what is slow; (2026-11-22)
#    nothing is thrown away - every piece is still kept, only apart.
#    Muse 3262: "the parts that change each save should live apart from the
#    big parts that do not, so an ordinary save writes only what changed."
# ============================================================================
"""What the Eye's held-back pieces are now, so a save writes them only when they changed."""
from __future__ import annotations


class HeldMark:
    """Intention: the Eye's held-back pieces, seen as a part that has a fingerprint (keeping._fingerprint asks it)."""

    def __init__(self, eye) -> None:
        """Intention: the Eye whose held pieces are watched; nothing is copied."""
        self.eye = eye

    def fingerprint(self) -> tuple:
        """Intention: every name, its piece count, and each piece's object and data object and whether it was
        inside - changes when a piece is added, dropped, replaced, or a name comes or goes."""
        return tuple((str(name), len(pieces),
                      tuple((id(taken), id(getattr(taken, "data", None)), bool(inside)) for taken, inside in pieces))
                     for name, pieces in self.eye.held.items())
