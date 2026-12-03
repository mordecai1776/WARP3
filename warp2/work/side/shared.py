# WARP3/warp2/work/side/shared.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/shared.py
#  Used by   : every step in warp2/work/side/.
#  Uses      : warp2/train/training_blocks.py (TrainingBlockIngestor),
#              warp2/train/block_pairs.py (BlockPairs),
#              warp2/ask/thread.py (Thread, WARP).
#  Description:
#    What the side steps share: one training-block store, one pairs trainer, and
#    one way to tell Andrew what happened in the Action Centre thread.
#  User intention (Andrew, 2026-09-18):
#    "make sure all of the parts are hooked up inside of it" — one of each,
#    so every step writes into the same training blocks.
# ============================================================================
from __future__ import annotations

from pathlib import Path
from warp2.record.swallowed import noted


class Shared:
    """The one ingestor, pairs trainer and thread the side steps write to.

    Intention: built lazily. A sitting where no side step runs never loads the
    pairs trainer, and a step that fails to build one does not stop the others.
    """

    def __init__(self, loop) -> None:
        """Intention: hold the loop, so every step reads the same root, state and store."""
        self.loop = loop
        self.root = Path(loop.root)
        self.state = Path(loop.state)
        self._ingestor = None
        self._pairs = None
        # Intention: the last image subject, so a game can be themed on it.
        self.last_subject = ""

    @property
    def ingestor(self):
        """Intention: one training-block store for the whole sitting."""
        if self._ingestor is None:
            from warp2.train.training_blocks import TrainingBlockIngestor
            # Intention: WITH THE LOOP'S STORE, so every block a side step
            # makes is also in the KG, not only in the blocks file.
            self._ingestor = TrainingBlockIngestor(self.state, store=getattr(self.loop, "store", None))
        return self._ingestor

    @property
    def pairs(self):
        """Intention: one block teacher for the pairs, reading the same blocks the steps write."""
        if self._pairs is None:
            from warp2.train.block_pairs import BlockPairs
            self._pairs = BlockPairs(self.state, self.ingestor)
        return self._pairs

    def tell(self, said: str, **fields) -> None:
        """Put one line in the Action Centre thread.

        Intention: this is how Andrew sees what the machine learned. A failed
        write here must never undo the step it is reporting, so it is caught.
        """
        try:
            from warp2.ask.thread import Thread, WARP
            system = fields.pop("system", True)
            Thread(self.state).add(WARP, said, system=system, **fields)
        except Exception as exc:
            noted("warp2/work/side/shared.py:Shared.tell", exc)
