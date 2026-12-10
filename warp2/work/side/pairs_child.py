# WARP3/warp2/work/side/pairs_child.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/pairs_child.py
#  Used by   : warp2/work/side/pairs.py (PairsStep.child).
#  Uses      : warp2/train/block_pairs.py (BlockPairs.teach); projects/behemoth_eye/eye/keeping.py (ROOM; BUILD_LOG 2860).
#  Description:
#    The Eye's block teaching (train_pairs) as a callable a child process
#    runs: the rows chosen in the runner, as plain values, taught to the Eye
#    in the child, the Eye saved there, and how each part does on what it
#    held back handed back. The Eye's memory ends with the child.
#  User intention (Andrew, 2026-11-08 15:39): "We can't have the program
#    taking up the entire RAM of the device." Measured that day: train_pairs
#    ran inside the runner for five hours, the runner grew to 10 GB private
#    and the machine paged 8 GB; a pair let go does not give its memory back
#    to the machine (60 pairs read and let go: 166 MB still held), so only a
#    process ending gives it back.
# ============================================================================
"""The Eye's block teaching, run in a child process."""
from __future__ import annotations


class BlocksInChild:
    """Intention: the chosen rows and the state folder only - plain values, so it crosses into a spawned child."""

    def __init__(self, state, by_domain: dict) -> None:
        """Intention: the state folder as text and each domain's rows as plain lists, nothing that holds the Eye."""
        self.state = str(state)
        self.by_domain = {str(d): (list(r[0]), list(r[1]), list(r[2])) for d, r in by_domain.items()}

    def __call__(self) -> dict:
        """Intention: the rows taught, the Eye saved; each part's held-back check handed back."""
        from warp2.train.block_pairs import BlockPairs
        checked = BlockPairs(self.state, None).teach(self.by_domain)
        return {"checked": checked, "in_child": True, "room": eye_room()}


def eye_room() -> dict:
    """Intention (BUILD_LOG 2860): the Eye's own counts of pairs let go, read back and collector runs in this child,
    on the step's record - the child's counts ended with it before, so its time in room-making could not be read.
    Read from the keeping module the teaching loaded, under whichever name it was loaded (as picture_device.py
    does); empty when none was."""
    import sys
    for name, module in list(sys.modules.items()):
        room = getattr(module, "ROOM", None) if name.endswith("eye.keeping") else None
        if isinstance(room, dict):
            return {k: int(v) for k, v in room.items() if isinstance(v, (int, float))}
    return {}
