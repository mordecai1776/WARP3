# WARP3/warp2/work/side/picture_lessons.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/picture_lessons.py
#  Used by   : warp2/work/side/turns.py (ORDER, FOCUS_FIRST); tests.
#  Uses      : warp2/work/side/step.py (Step); warp2/work/side/media_lessons.py (lessons_of, MediaInChild,
#              turn_seconds); warp2/work/side/asked_child.py (put_down_picture_work).
#  Description:
#    The Eye's picture lessons. A turn takes the next of the warp's curated pictures and teaches it in a child
#    process (media_lessons.py), with its topic as the label.
#    WHAT THE EYE IS GIVEN: the clip's own CHANGE FORM - its exact changes, numbers with no tokens on them
#    (media_lessons.lessons_of, as_changes, BUILD_LOG 2829). The web-tag form of these lessons is kept beside it
#    (media_lessons.lessons_by_web_tags) and is NOT what the turns teach; Andrew's "The tags and web tags are
#    the tokens" (2026-12-14 23:01) is not met until they are (BUILD_LOG 2958 b, open).
#    This header said "through the door, as tags only" from BUILD_LOG 2605 until 2026-12-15, and that stopped being
#    true at 2829, when the lessons were changed to give change forms. It was named as wrong in 2958 d and is put
#    right here.
#  User intention (Andrew, 2026-12-03 17:05): the Eye must "take in and give dehydrated forms to include web tags";
#    (23:01): "Then correct it and do not leave things like that form not on". BUILD_LOG 2605.
# ============================================================================
"""The Eye's picture lessons step, from web tags through the door."""
from __future__ import annotations

from warp2.work.side.step import Step


class PictureLessonsStep(Step):
    """Intention: teach the Eye real pictures in the dehydrated form, a turn at a time."""

    verb = "learn_pictures"
    target = "eye:pictures"
    produced = ("state:picture_learning",)
    learning = True

    def level(self, value) -> float | None:
        """Intention (BUILD_LOG 2719): how good it is now - the held-apart clips answered right (media_lessons.py
        held_level); its need for training is worked out from it (need.py)."""
        from warp2.work.side.media_lessons import held_level
        return held_level(value)

    def body(self) -> dict:
        """Intention: the turn run here (a stand-in with no child, or a test)."""
        from warp2.work.side.media_lessons import lessons_of
        return lessons_of("picture", self.shared.state).body()

    def child(self):
        """Intention: the turn in a child process, so its memory ends with it; none for a stand-in with no state."""
        if getattr(self.shared, "state", None) is None:
            return None
        from warp2.work.side.media_lessons import MediaInChild, turn_seconds
        return MediaInChild(self.shared.root, self.shared.state, "picture", turn_seconds(self))

    def before_child(self) -> None:
        """Intention: the runner's Eye saved and let go, so the child reads the latest and has the room."""
        from warp2.work.side.asked_child import put_down_picture_work
        put_down_picture_work()

    def after_child(self, value) -> None:
        """Intention: the runner's copies dropped, not saved - the child's save is the newer one."""
        from warp2.work.side.asked_child import put_down_picture_work
        put_down_picture_work(save=False)
