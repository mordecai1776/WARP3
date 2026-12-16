# WARP3/warp2/work/side/video_lessons.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/video_lessons.py
#  Used by   : warp2/work/side/turns.py (ORDER); warp2/work/side/tests/test_sound_and_video_lessons.py.
#  Uses      : warp2/work/side/step.py (Step), warp2/work/side/media_lessons.py (MediaInChild, lessons_of,
#              turn_seconds), warp2/work/side/asked_child.py (put_down_picture_work).
#  Description:
#    The Eye's video lessons as one of the warp's own steps: real video clips (Kinetics-mini) read through the Eye's video
#    head (frames through time) and taught to its "videos: kinetics_mini" part, in a child process (media_lessons.py).
#    WHAT THE EYE IS GIVEN: the clip's own CHANGE FORM - its exact changes, numbers with no tokens on them
#    (media_lessons.lessons_of, as_changes, BUILD_LOG 2829). The web-tag form of these lessons is kept beside it
#    (media_lessons.lessons_by_web_tags) and is NOT what the turns teach; Andrew's "The tags and web tags are
#    the tokens" (2026-12-14 23:01) is not met until they are (BUILD_LOG 2958 b, open).
#  User intention (Andrew, 2026-11-23 10:57, "suere" - to: a video reader and a step that teaches from it).
# ============================================================================
"""The Eye's video lessons step."""
from __future__ import annotations

from warp2.work.side.step import Step


class VideoLessonsStep(Step):
    """Intention: teach the Eye real video, a turn at a time."""

    verb = "learn_videos"
    target = "eye:videos"
    produced = ("state:video_learning",)
    learning = True

    def level(self, value) -> float | None:
        """Intention (BUILD_LOG 2719): how good it is now - the held-apart clips answered right (media_lessons.py
        held_level); its need for training is worked out from it (need.py)."""
        from warp2.work.side.media_lessons import held_level
        return held_level(value)

    def body(self) -> dict:
        """Intention: the turn run here (a stand-in with no child, or a test)."""
        from warp2.work.side.media_lessons import lessons_of
        return lessons_of("video", self.shared.state).body()

    def child(self):
        """Intention: the turn in a child process, so its memory ends with it; none for a stand-in with no state."""
        if getattr(self.shared, "state", None) is None:
            return None
        from warp2.work.side.media_lessons import MediaInChild, turn_seconds
        return MediaInChild(self.shared.root, self.shared.state, "video", turn_seconds(self))

    def before_child(self) -> None:
        """Intention: the runner's Eye saved and let go, so the child reads the latest and has the room."""
        from warp2.work.side.asked_child import put_down_picture_work
        put_down_picture_work()

    def after_child(self, value) -> None:
        """Intention: the runner's copies dropped, not saved - the child's save is the newer one."""
        from warp2.work.side.asked_child import put_down_picture_work
        put_down_picture_work(save=False)
