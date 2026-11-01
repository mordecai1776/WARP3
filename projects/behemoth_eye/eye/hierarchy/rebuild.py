# WARP2/projects/behemoth_eye/eye/hierarchy/rebuild.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/hierarchy/rebuild.py
#  Used by   : eye/hierarchy/hierarchy.py (whether to build the tree again
#              now), eye/tests/test_hierarchy.py.
#  Uses      : nothing.
#  Description:
#    WHEN THE TREE IS BUILT AGAIN — by need, not by a clock or a count. The
#    tree is built from the relations; when the relations have taken in
#    enough new sets of looks that the tree could have changed, it is built
#    again. How much is enough is what the last build showed: if half the
#    names moved last time, the tree is still settling and is built again
#    after half as many new sets as it was built on; if nothing moved, it
#    waits until the evidence has doubled. So a settling tree is rebuilt
#    often and a steady one seldom, on a gradient, with nothing set.
#  User intention (Andrew, 2026-09-25): "This should be bound by a growing
#    need vs a set computation limit. That should be a general practice in
#    the code."
# ============================================================================
"""Whether the tree is due to be built again: new evidence against how much the last build moved."""
from __future__ import annotations


class Rebuild:
    """What the last build rested on and how much it moved."""

    def __init__(self, built_on: int = 0, moved: float = 1.0, builds: int = 0) -> None:
        """Intention: nothing built yet — the first set of looks is due at once."""
        self.built_on = int(built_on)
        self.moved = float(moved)
        self.builds = int(builds)

    def due(self, sets: int) -> bool:
        """Intention: the new sets since the last build are at least the evidence it rested on times how steady it was."""
        new = int(sets) - self.built_on
        if new <= 0:
            return False
        if self.builds == 0:
            return True
        return new >= self.built_on * (1.0 - self.moved)

    def done(self, sets: int, moved: float) -> None:
        """Intention: a build happened on this much evidence, and this share of the names moved."""
        self.built_on, self.moved, self.builds = int(sets), float(moved), self.builds + 1

    def kept(self) -> dict:
        """Intention: as plain data."""
        return {"built_on": self.built_on, "moved": self.moved, "builds": self.builds}

    @classmethod
    def restore(cls, kept: dict) -> "Rebuild":
        """Intention: back as kept."""
        kept = kept or {}
        return cls(kept.get("built_on", 0), kept.get("moved", 1.0), kept.get("builds", 0))
