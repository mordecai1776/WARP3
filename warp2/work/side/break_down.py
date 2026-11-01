# WARP2/warp2/work/side/break_down.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/break_down.py
#  Used by   : warp2/work/side/turns.py (ORDER).
#  Uses      : warp2/parts/patterns.py (Patterns — the tree broken into its
#              smallest parts, and the shapes they share, kept in the KG),
#              warp2/parts/blame.py (how each shape has fared, into the KG),
#              warp2/work/side/step.py.
#  Description:
#    Keeps the whole tree broken down into its smallest parts: each turn reads
#    only the files whose bytes changed since the last, states every
#    definition's size and shape and every recurring shape's count in the KG.
#    The sizes are what `parts_to_split` makes split work from; the shapes are
#    the common set a part's web shows.
#  User intention (Andrew, 2026-09-23): "we need to break down things into as
#    small of parts as we can in order to automate the smallest and divide the
#    work and data to that form ... we have to start with the smallest parts
#    of everything."
# ============================================================================
from __future__ import annotations

from warp2.work.side.step import Step


class BreakDownStep(Step):
    """One turn of keeping the tree broken down; nothing when no file changed."""

    verb = "break_down_parts"
    target = "tree:parts"
    produced = ("state:parts",)

    def body(self) -> dict:
        """Intention: the loop's own store, so the parts are in the KG like everything else."""
        from warp2.parts.patterns import Patterns
        store = getattr(self.shared.loop, "store", None)
        said = Patterns(self.shared.root, self.shared.state, store=store).refresh()
        # Intention: AND HOW EACH SHAPE HAS FARED (warp2/parts/blame.py), into
        # the KG — only when the record moved since it was last stated.
        said["shapes_stated"] = 0
        if store is not None:
            from warp2.parts.blame import BLAME, HOME, PartBlame
            record = self.shared.state / HOME / BLAME
            moved = record.stat().st_mtime if record.is_file() else 0.0
            if moved and moved != getattr(self.shared, "_blame_stated", 0.0):
                said["shapes_stated"] = PartBlame(self.shared.state).state_into(store)
                self.shared._blame_stated = moved
        return dict(said, did="read" if said["read"] or said["gone"] or said["shapes_stated"] else "nothing")
