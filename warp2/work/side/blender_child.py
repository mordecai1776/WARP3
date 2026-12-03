# WARP3/warp2/work/side/blender_child.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/blender_child.py
#  Used by   : warp2/work/side/blender.py (BlenderStep.child — the turn the
#              runner hands to a child process).
#  Uses      : warp2/work/side/blender.py (blender_turn — the one body),
#              warp2/work/side/asked_child.py (ChildShared — state and tell,
#              made of plain paths).
#  Description:
#    The Blender random-training turn as a callable that crosses into a child
#    process: only paths and a number go across, and the child runs the very
#    same body the runner would.
#  User intention (Andrew): long waits for a possible failure are not
#    acceptable; split the work so it hands control back. Found 2026-10-09:
#    a Blender render ran inside the runner and held it about 10 hours.
# ============================================================================
"""The Blender turn, run in a child process."""
from __future__ import annotations

from pathlib import Path


class BlenderInChild:
    """The Blender step's body, as a callable that crosses into a child process."""

    def __init__(self, root, state, earned: float) -> None:
        """Intention: only paths and the turn's time, so it can be sent to a spawned child."""
        self.root, self.state, self.earned = str(root), str(state), float(earned)

    def __call__(self) -> dict:
        """Intention: the same body the runner ran inline, told to the thread from here."""
        from warp2.work.side.asked_child import ChildShared
        from warp2.work.side.blender import blender_turn
        shared = ChildShared(Path(self.root), Path(self.state), "")
        return {**blender_turn(shared, self.earned), "in_child": True}
