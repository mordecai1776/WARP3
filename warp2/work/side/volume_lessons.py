# WARP3/warp2/work/side/volume_lessons.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/volume_lessons.py
#  Used by   : warp2/work/side/turns.py (ORDER, FOCUS_FIRST); warp2/train/closeness.py (its ring);
#              warp2/work/side/tests/test_volumes_are_taught_as_change_forms.py.
#  Uses      : warp2/work/side/step.py (Step), warp2/work/side/media_lessons.py (MediaInChild, lessons_of,
#              turn_seconds, held_level), warp2/work/side/asked_child.py (put_down_picture_work).
#  Description:
#    The Eye's 3-D lessons as one of the warp's own steps: the study's 3-D figures as volumes (warp2/ask/volume_clips.py)
#    given to the Eye as their exact change form through the 3-D door ("volume changes") and taught to its
#    "volumes: solids as changes" part, in a child process, as the sound and video lessons are.
#  User intention (Andrew, 2026-12-08 23:47): a sound, a video and a 3-D volume as their change forms - "We need to set
#    dehydration as a universal input". (2026-12-09 15:01): "Quit leaveing tings not done get it done" (closes 2832.9).
# ============================================================================
"""The Eye's 3-D lessons step."""
from __future__ import annotations

from warp2.work.side.step import Step


class VolumeLessonsStep(Step):
    """Intention: teach the Eye 3-D volumes, a turn at a time."""

    verb = "learn_volumes"
    target = "eye:volumes"
    produced = ("state:volume_learning",)
    learning = True

    def level(self, value) -> float | None:
        """Intention: how good it is now - the held-apart volumes answered right (media_lessons.held_level)."""
        from warp2.work.side.media_lessons import held_level
        return held_level(value)

    def body(self) -> dict:
        """Intention: the turn run here (a stand-in with no child, or a test)."""
        from warp2.work.side.media_lessons import lessons_of
        return lessons_of("volume", self.shared.state).body()

    def child(self):
        """Intention: the turn in a child process, so its memory ends with it; none for a stand-in with no state."""
        if getattr(self.shared, "state", None) is None:
            return None
        from warp2.work.side.media_lessons import MediaInChild, turn_seconds
        return MediaInChild(self.shared.root, self.shared.state, "volume", turn_seconds(self))

    def before_child(self) -> None:
        """Intention: the runner's Eye saved and let go, so the child reads the latest and has the room."""
        from warp2.work.side.asked_child import put_down_picture_work
        put_down_picture_work()

    def after_child(self, value) -> None:
        """Intention: the runner's copies dropped, not saved - the child's save is the newer one."""
        from warp2.work.side.asked_child import put_down_picture_work
        put_down_picture_work(save=False)
