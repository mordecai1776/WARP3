# WARP3/warp2/work/side/triage.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/triage.py
#  Used by   : warp2/work/side/turns.py.
#  Uses      : warp2/ask/image_triage.py (ImageTriageHandler),
#              warp2/work/side/step.py.
#  Description:
#    Look at a few images Andrew marked "I don't know" and stage a guess for
#    each.
#  User intention (Andrew, 2026-09-17):
#    "there needs to be something to handel the I dont know images"
# ============================================================================
from __future__ import annotations

from warp2.work.side.step import Step


class TriageStep(Step):
    """Stage concept guesses for images nobody could name.

    Intention: it never trains at the moment of the click. Andrew asked for
    the button to only add to a pile; this step is what reads the pile later.
    """

    verb = "triage_unknown_images"
    target = "state:images"
    produced = ("state:images",)

    def body(self) -> dict:
        """Intention: two at a time, so one step stays small."""
        from warp2.ask.image_triage import ImageTriageHandler
        done = ImageTriageHandler(self.shared.state).auto_triage_pending(
            limit=2, root_dir=self.shared.root) or []
        if done:
            self.shared.tell(f"Triage: staged {len(done)} unknown image(s) with concept guesses.")
        return {"triaged": len(done)}
