# WARP3/warp2/work/side/tests/test_a_held_clip_is_read_to_measure_only.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_a_held_clip_is_read_to_measure_only.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/media_lessons.py (MediaLessons), projects/behemoth_eye/eye/turn_clock.py (turn);
#              numpy; (stdlib) pathlib.
#  Description:
#    A turn of sound or video lessons reads its held-apart clips to MEASURE only (book.read with measure=True), and
#    writes the whole Eye at the end of the turn only when the last lesson did not already end on a written save -
#    the held reads after that save change nothing, so a second save wrote the same Eye again. Measured 2026-12-01
#    12:21-12:41 UTC: one learn_sounds turn saved the Eye twice, the second after only held reads.
#  User intention (Andrew's standing law, as carried by Muse 2852): a self-test is a measure and a store, never a
#    direction and never a training input. BUILD_LOG 2489.
# ============================================================================
from __future__ import annotations

import numpy as np

from projects.behemoth_eye.eye.turn_clock import turn
from warp2.work.side.media_lessons import MediaLessons


class _Clips:
    """Intention: two labels, one clip to teach a time, two held-apart clips - no file and no web touched."""

    def __init__(self, home) -> None:
        self.home = home

    def labels(self):
        return ["dog", "rain"]

    def next(self):
        return str(self.home / "1-a.wav"), "dog", "1-a.wav"

    def held_apart(self, count):
        return [(str(self.home / "5-d.wav"), "dog", "5-d.wav"), (str(self.home / "5-e.wav"), "rain", "5-e.wav")]


class _Reader:
    """Intention: a head that gives every clip the same small array."""

    def read(self, path):
        return np.zeros((1, 8), dtype=np.float32), {}


class _Warp:
    """Intention: the Eye's saving, counted; whether the last lesson ended on a written save is set by the test."""

    def __init__(self, ended_saved: bool) -> None:
        self.ended_saved, self.saves, self.lesson_ended_saved = ended_saved, [], False
        self.eye = type("Eye", (), {"heads": type("Heads", (), {"readers": {"sound": _Reader()}})()})()

    def save(self, force=False, checkpoint=False):
        """Intention: a save counted as how it was asked for - a checkpoint, or a full write."""
        self.saves.append("checkpoint" if checkpoint else force)
        return []


class _Book:
    """Intention: an EyeBook stood in - each lesson sets how it ended; each read's measure flag is kept."""

    def __init__(self, ended_saved: bool) -> None:
        self.warp, self.measures = _Warp(ended_saved), []

    def look(self, task, inputs, label, classes=()):
        """Intention: a lesson looked at (BUILD_LOG 2697: lessons are looks); it sets how it ended."""
        self.warp.lesson_ended_saved = self.warp.ended_saved
        return {"looked": 1, "of": 1, "new_concepts": 0, "made": []}

    def answer(self, task, inputs, classes):
        """Intention: a held clip answered by quiet looks - a measure, nothing taught (kept as such)."""
        self.measures.append(True)
        return {"dog": 0.6, "rain": 0.4}

    def grow(self):
        """Intention: no growth round in the stand-in."""
        return []


def _turn(tmp_path, ended_saved: bool):
    """Intention: one short turn of lessons on the stood-in book."""
    book = _Book(ended_saved)
    with turn(0.5):
        said = MediaLessons(tmp_path, _Clips(tmp_path), "sounds: esc50", "sound", "progress.json").body(book)
    return book, said


def test_every_held_clip_is_read_to_measure_only(tmp_path):
    book, said = _turn(tmp_path, ended_saved=False)
    assert book.measures and all(m is True for m in book.measures), book.measures
    assert said["held_checked_this_turn"] == len(book.measures)


def test_the_eye_is_not_written_again_when_the_last_lesson_ended_on_a_save(tmp_path):
    book, said = _turn(tmp_path, ended_saved=True)
    assert book.warp.saves == [] and said["saved"] == "already"


def test_the_eye_is_written_when_the_last_lesson_left_work_unsaved(tmp_path):
    book, said = _turn(tmp_path, ended_saved=False)
    # Intention (BUILD_LOG 2880): a lesson turn writes a checkpoint; the derived views wait for the next full save.
    assert book.warp.saves == ["checkpoint"] and said["saved"].startswith("checkpoint")
