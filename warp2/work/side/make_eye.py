# WARP3/warp2/work/side/make_eye.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/make_eye.py
#  Used by   : warp2/work/side/turns.py.
#  Uses      : warp2/make/eye_lessons.py (teach), warp2/work/side/step.py.
#  Description:
#    The Eye taught what the make cycle just did: every stage that passed
#    since the last turn becomes a lesson for the Eye's part for that level
#    and for its master, so the Eye's two makers can answer next time.
#  User intention (Andrew, 2026-09-24): "after every time it should train on
#    what it has done no matter what".
# ============================================================================
from __future__ import annotations

from warp2.work.side.step import Step


class MakeEyeStep(Step):
    """The Eye's lessons from the make cycle."""

    verb = "teach_eye_what_was_made"
    target = "component:eye"
    produced = ("state:models",)
    learning = True

    def body(self) -> dict:
        """Intention: every unread lesson taught; what was taught said."""
        from warp2.make.eye_lessons import teach
        said = teach(self.shared.state)
        if said["taught"]:
            self.shared.tell("The Eye learned from the make cycle: " + ", ".join(
                f"{n} {level}" for level, n in sorted(said["taught"].items())), taught=said["taught"])
        return said
