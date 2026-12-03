# WARP3/warp2/work/side/tests/test_a_lesson_with_nothing_to_learn_says_so.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/
#              test_a_lesson_with_nothing_to_learn_says_so.py
#  Used by   : pytest (and CHECK_FIXES.bat).
#  Uses      : warp2/work/side/media_lessons.py (MediaLessons).
#  Description:
#    A LESSON WITH NOTHING TO LEARN SAYS SO AND GIVES ITS TURN BACK. The Eye's
#    media lessons list their clips from the dataset's home on the web; a
#    machine kept offline cannot reach it and a machine that has not
#    downloaded the set has nothing to list. Neither is a fault of the step,
#    but it used to RAISE - which makes the turn a failure and grows the
#    step's failure streak. Measured 2026-11-29: learn_sounds, learn_videos,
#    learn_depth and learn_true_image all raised that way, and the test that
#    exists to run every one of the warp's steps
#    (test_every_step_runs.py) could never run those four. The depth and
#    true-image halves of the same fix are proved by that test, which needs
#    the Eye's weights; this file proves the media half without them.
#  User intention (Andrew; project rules): a step must give its turn back with
#    what it did, not break, when the world has nothing for it.
#    BUILD_LOG 2431.
# ============================================================================
"""A media lesson with no clips, or no way to list them, says so instead of raising."""
from warp2.work.side.media_lessons import MediaLessons


class _NoClips:
    """Intention: clips whose list cannot be reached - as a machine kept offline finds them."""

    def __init__(self, home) -> None:
        self.home = home

    def labels(self):
        raise OSError("no test may reach the internet (tried the dataset's home)")


class _EmptyClips:
    """Intention: clips that can be listed and hold nothing - as a machine that has not downloaded the set."""

    def __init__(self, home) -> None:
        self.home = home

    def labels(self):
        return []


def _lessons(state, clips):
    """Intention: the lessons for a modality with these clips; the book is stood in, so no weights are read."""
    return MediaLessons(state, clips, "sounds: esc50", "sound", "progress.json")


def test_clips_that_cannot_be_listed_are_said_and_the_turn_comes_back(tmp_path):
    said = _lessons(tmp_path, _NoClips(tmp_path)).body(book=object())
    assert said["taught"] == [] and "cannot be listed" in said["why"]


def test_no_clips_at_all_is_said_and_the_turn_comes_back(tmp_path):
    said = _lessons(tmp_path, _EmptyClips(tmp_path)).body(book=object())
    assert said["taught"] == [] and said["why"] == "no sound clip is here yet"
