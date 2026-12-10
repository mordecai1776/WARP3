# WARP3/warp2/work/side/make_eye.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/make_eye.py
#  Used by   : warp2/work/side/turns.py.
#  Uses      : warp2/make/eye_lessons.py (teach), warp2/work/side/step.py,
#              warp2/work/side/asked_child.py (put_down_picture_work).
#  Description:
#    The Eye taught what the make cycle just did: every stage that passed
#    since the last turn becomes a lesson for the Eye's part for that level
#    and for its master, so the Eye's two makers can answer next time.
#    BUILD_LOG 2858: the teaching runs in a child process (TeachEyeInChild),
#    so the Eye's memory ends with the child. Measured 2026-12-10 12:42 UTC,
#    run inside the runner it grew the runner by 19,753 MB and the runner
#    kept about 16 GB of it. WARP3_TEACH_EYE_INLINE=1 runs it here.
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
        self._tell(said)
        return said

    def child(self):
        """The teaching as a child process runs it, or None to teach here.

        Intention (BUILD_LOG 2858; Andrew, 2026-11-08 15:39: "We can't have the program taking up the entire RAM of
        the device"): this step loaded the Eye inside the runner and grew it by 19.7 GB (journal seq 25686). In a
        child that memory ends with the child, as practice's and train_pairs' do. A stand-in with no state, or
        WARP3_TEACH_EYE_INLINE=1, teaches here.
        """
        import os
        if os.environ.get("WARP3_TEACH_EYE_INLINE") == "1" or getattr(self.shared, "state", None) is None:
            return None
        return TeachEyeInChild(self.shared.state)

    def before_child(self) -> None:
        """Intention: the runner's Eye saved and let go, so the child's Eye reads the latest work."""
        from warp2.work.side.asked_child import put_down_picture_work
        put_down_picture_work()

    def after_child(self, value) -> None:
        """Intention: the runner's copies dropped (the child's save is newer); what was taught said in the thread."""
        from warp2.work.side.asked_child import put_down_picture_work
        put_down_picture_work(save=False)
        self._tell(value)

    def _tell(self, said) -> None:
        """Intention: the levels taught said in the thread; nothing said when nothing was taught (a child that ended
        with an error hands back no answer, and says nothing here - its error is on the step's own line)."""
        if not isinstance(said, dict):
            return
        taught = said.get("taught")
        if taught:
            self.shared.tell("The Eye learned from the make cycle: " + ", ".join(
                f"{n} {level}" for level, n in sorted(taught.items())), taught=taught)


class TeachEyeInChild:
    """The Eye's make-cycle lessons, taught in a child process from the state folder alone."""

    def __init__(self, state) -> None:
        """Intention: only a plain path crosses into the child, so the body pickles on Windows spawn."""
        self.state = state

    def __call__(self) -> dict:
        """Intention: the same teaching the runner did, here in the child; its answer comes back as a plain dict."""
        from warp2.make.eye_lessons import teach
        return teach(self.state)
