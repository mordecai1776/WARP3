# WARP3/warp2/work/side/tests/test_a_clip_is_taught_from_its_small_form_the_first_time_too.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_a_clip_is_taught_from_its_small_form_the_first_time_too.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/media_lessons.py (ClipReading), warp2/tags/media/clips.py (is_small, keep_clip -
#              stood in for here), warp2/train/closeness.py, warp2/train/front.py.
#  Description:
#    A clip read from its file for the first time is kept small and then READ AGAIN FROM THE SMALL FORM, and
#    that second reading is what is taught; a clip already small is taught from it; both are counted as taught
#    from the small form. A small form that does not give back the clip that was kept stops the turn and says
#    so. A clip in no state with a small-form folder is taught as it was read and is not counted as small.
#    And the Eye's lessons on the dehydrated form stand second on the training front, right behind the stage
#    being built - they were on it nowhere.
#  User intention (Andrew, 2026-12-03 16:38): "I have repeated and constantly stated and demanded the the eye
#    learn and work through dehydrated forms". (16:45): "TAKE IN AND GIVE DEHYDRATED FORMS".
# ============================================================================
from __future__ import annotations

import numpy as np
import pytest

from warp2.tags.media import clips
from warp2.work.side.media_lessons import ClipReading


class _Reader:
    """Intention: a head that reads a clip from its file, and from the small form once it is kept there."""

    def __init__(self, from_file, from_small=None) -> None:
        self.from_file, self.from_small, self.reads = from_file, from_small, []

    def read(self, path):
        small = clips.is_small(path)
        self.reads.append("small" if small else "file")
        return (self.from_small if small else self.from_file), "what is said beside it"


def _kept(monkeypatch, keeps: bool = True) -> set:
    """Intention: a small-form folder standing in - what is kept in it, and the two questions asked of it."""
    held: set = set()
    monkeypatch.setattr(clips, "is_small", lambda path: str(path) in held)

    def keep(path, data, meta, subject=""):
        if not keeps:
            return None
        held.add(str(path))
        return {"kept": str(path)}

    monkeypatch.setattr(clips, "keep_clip", keep)
    return held


def test_a_new_clip_is_kept_and_then_taught_from_the_small_form(monkeypatch):
    _kept(monkeypatch)
    file_reading, small_reading = np.arange(6).reshape(1, 6), np.arange(6).reshape(1, 6)
    reader, progress = _Reader(file_reading, small_reading), {}
    taught = ClipReading(reader, progress).read("a.wav", "dog")
    assert taught is small_reading and reader.reads == ["file", "small"]
    assert progress["read"] == {"from_small": 0, "from_files": 1, "kept_small": 1, "taught_from_small": 1}
    again = ClipReading(reader, progress).read("a.wav", "dog")
    assert again is small_reading and reader.reads == ["file", "small", "small"]
    assert progress["read"]["from_small"] == 1 and progress["read"]["taught_from_small"] == 2


def test_a_small_form_that_does_not_give_the_clip_back_stops_the_turn(monkeypatch):
    _kept(monkeypatch)
    reader = _Reader(np.zeros((1, 4)), np.ones((1, 4)))
    with pytest.raises(ValueError, match="does not read back"):
        ClipReading(reader, {}).read("b.wav", "cat")


def test_a_clip_in_no_state_is_taught_as_read_and_not_counted_as_small(monkeypatch):
    _kept(monkeypatch, keeps=False)
    data, progress = np.zeros((1, 4)), {}
    reader = _Reader(data)
    assert ClipReading(reader, progress).read("c.wav", "rain") is data and reader.reads == ["file"]
    assert progress["read"] == {"from_small": 0, "from_files": 1, "kept_small": 0}


def test_the_lessons_on_the_dehydrated_form_stand_second_on_the_training_front():
    from warp2.train.closeness import ring
    from warp2.train.front import training_front
    front = training_front()
    assert front.order[0] == "learn_true_image" and front.order[1] == "learn_the_dehydrated_form"
    assert ring("learn_the_dehydrated_form") == 2 and ring("measure_picture_concepts") == 2


def test_the_lessons_on_the_dehydrated_form_lead_the_round_with_the_rest_of_andrews_focus():
    from warp2.train.closeness import closest_first
    from warp2.work.side.turns import FOCUS_FIRST
    assert "learn_the_dehydrated_form" in FOCUS_FIRST
    # Intention (BUILD_LOG 2621): the picture lessons (2605) and the Eye's tensegrity round (train_eye) are in the focus too.
    # (BUILD_LOG 2714) and the chat's training, last.
    # (BUILD_LOG 2937) the 3-D lessons (learn_volumes, put in the focus by the 2832.9 work) sit beside the picture lessons.
    assert closest_first(FOCUS_FIRST) == ["learn_true_image", "learn_the_dehydrated_form",
                                          "teach_eye_what_models_did", "learn_sounds", "learn_videos",
                                          "learn_pictures", "learn_volumes", "learn_depth", "train_eye", "train_chat"]
