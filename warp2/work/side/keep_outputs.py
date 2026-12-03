# WARP3/warp2/work/side/keep_outputs.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/keep_outputs.py
#  Used by   : warp2/work/side/turns.py (ORDER).
#  Uses      : warp2/train/outputs_web.py (OutputsWeb — the record into the
#              training web), warp2/train/outputs_backfill.py (Backfill — the
#              journals' judged writes, once), warp2/work/side/step.py,
#              warp2/work/side/shared.py (ingestor, tell).
#  Description:
#    Every answer every model gave since the last turn, and every grade given
#    since, taken into the training web in the KG — and each graded answer
#    into the action web as that action's outcome. The first turn also takes
#    in the judged writes the journals already held.
#  User intention (Andrew, 2026-09-25): "there should be nothing ever just
#    thrown away everything the warp dose should go to the kg in one web or
#    another for training or example or other use."
# ============================================================================
from __future__ import annotations

from warp2.work.side.step import Step


class KeepOutputsStep(Step):
    """The record of everything, into the training web."""

    verb = "keep_outputs"
    target = "state:training_blocks"
    produced = ("state:training_blocks", "store:facts")

    def body(self) -> dict:
        """Intention: the old writes once, then whatever the record gained since the last turn."""
        from warp2.train.outputs_backfill import Backfill
        from warp2.train.outputs_web import OutputsWeb
        said = {}
        backfill = Backfill(self.shared.state)
        if not backfill.done():
            said["backfill"] = backfill.run()
        said.update(OutputsWeb(self.shared.state, self.shared.ingestor,
                               getattr(self.shared.loop, "store", None),
                               getattr(self.shared.loop, "procedural", None)).turn())
        if said.get("lines"):
            self.shared.tell(f"Kept: {said['blocks']} answer(s) into the training web, "
                             f"{said['grade_facts']} grade fact(s) on them.")
        return said
