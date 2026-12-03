# WARP3/warp2/work/side/tests/test_the_reading_fits_the_turn.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_the_reading_fits_the_turn.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/true_image_lessons.py (ReadBudget, LookAhead);
#              numpy.
#  Description:
#    At full size the look-ahead and its controls read six 2K frames twice
#    a turn (382 s against 20 s at 1/4; learn_true_image seq 14050 took
#    2592 s). The frames are still read at the turn's own size, but only as
#    many as fit the time the turn has for reading: the time left after the
#    pass bar's lessons at their measured cost; a frame's cost is its pixels
#    times the cost per pixel measured this turn, counted twice (before and
#    at the preview). Look-ahead and control frames are read in turn, so a
#    control stays beside a taught frame; the first look-ahead frame is
#    always read; frames left unread are filed with their size. No time set
#    reads every frame, as before.
#  User intention: Andrew: "make it adaptive"; "temperatures not bars".
#    Muse-1096 (its view): "read them at the turn's size ... Choose fewer
#    frames, or smaller-cost frames, to fit the time the step has at the
#    turn's size." BUILD_LOG 1121.
# ============================================================================
from __future__ import annotations

import sys
import types

import numpy as np

from warp2.work.side import true_image_lessons as module
from warp2.work.side.true_image_lessons import LookAhead, ReadBudget


class Frames:
    """Intention: a frozen snapshot of frames named a0.. (look-ahead) and c0.. (controls), each 4 x 5 pixels."""

    def peek(self, count, skip=0):
        """Intention: `count` frames, controls when skipped past the gap."""
        prefix = "c" if skip else "a"
        return [(np.zeros((4, 5, 3), dtype=np.uint8), None, f"{prefix}{i}") for i in range(count)]


class Concept:
    """Intention: a concept that moves every truth a little."""

    def correct(self, truth, high, wide):
        """Intention: the truth moved by 0.1."""
        return truth + 0.1


class Size:
    """Intention: the turn's size: full size, so the truth is the frame."""

    def truth(self, frame, rung):
        """Intention: the frame unchanged."""
        return np.asarray(frame, dtype=np.float64)

    def factor(self, rung, high, wide):
        """Intention: full size."""
        return 1


def _size(monkeypatch):
    """Intention: TrainingSize stood in by the full-size Size; frames made channels-first by true_frame."""
    fake = types.ModuleType("projects.behemoth_eye.eye.errors.training_size")
    fake.TrainingSize = Size
    monkeypatch.setitem(sys.modules, "projects.behemoth_eye.eye.errors.training_size", fake)
    monkeypatch.setattr(module, "true_frame", lambda photo: np.transpose(photo, (2, 0, 1)).astype(np.float64) / 255)


def _clock(monkeypatch, seconds_per_frame: float):
    """Intention: every frame read takes `seconds_per_frame` by the clock."""
    ticks = iter(i * seconds_per_frame for pair in range(1000) for i in (pair, pair + 1))
    monkeypatch.setattr(module.time, "monotonic", lambda: next(ticks))


def test_the_reading_time_is_what_the_pass_bar_leaves_of_the_turn():
    """Intention: the turn's time less the pass bar's lessons at their measured cost; no set time, no limit."""
    rows = [{"rung": 3, "why": "lesson", "seconds": {"teach": 10.0, "make": 3.0}}]
    assert ReadBudget.for_turn(600.0, rows, 3, 10) == 600.0 - 13.0 * 10
    assert ReadBudget.for_turn(600.0, [], 3, 10) == 600.0, "an unmeasured cost takes nothing off"
    assert ReadBudget.for_turn(100.0, rows, 3, 10) == 0.0, "never below nothing"
    assert ReadBudget.for_turn(0.0, rows, 3, 10) is None, "a turn with no set time reads every frame"


def test_only_the_frames_that_fit_are_read_a_control_beside_a_taught_frame(monkeypatch):
    """Intention: 100 s a frame, read twice, in 470 s: the first look-ahead frame and the first control (400 s);
    the rest left unread and filed with their size."""
    _size(monkeypatch)
    _clock(monkeypatch, 100.0)
    held = LookAhead().read(Concept(), Frames(), 3, 7, ReadBudget(470.0))
    assert [r["frame"] for r in held["rows"]] == ["a0"]
    assert [r["frame"] for r in held["controls"]] == ["c0"], "a control is kept beside the taught frame"
    filed = held["budget"]
    assert filed["look_ahead_read"] == 1 and filed["controls_read"] == 1 and filed["size"] == "1/1"
    assert [s["frame"] for s in filed["skipped"]] == ["a1", "c1", "a2", "c2"]
    assert all(s["shape"] == "3x4x5" for s in filed["skipped"])
    assert filed["spent_counted"] == 400.0 and filed["seconds"] == 470.0
    assert filed["per_megapixel"] == round(100.0 / 20 * 1e6, 3)


def test_the_first_look_ahead_frame_is_read_even_with_no_time_left(monkeypatch):
    """Intention: there is always one reading (and a measured cost) — the floor is one frame, not none."""
    _size(monkeypatch)
    _clock(monkeypatch, 100.0)
    held = LookAhead().read(Concept(), Frames(), 3, 7, ReadBudget(0.0))
    assert [r["frame"] for r in held["rows"]] == ["a0"] and held["controls"] == []


def test_with_no_set_time_every_frame_is_read_as_before(monkeypatch):
    """Intention: no budget (or None seconds) reads every look-ahead and control frame."""
    _size(monkeypatch)
    _clock(monkeypatch, 100.0)
    held = LookAhead().read(Concept(), Frames(), 3, 7)
    assert len(held["rows"]) == module.LOOK_AHEAD and len(held["controls"]) == module.CONTROL_FRAMES
    assert held["budget"]["skipped"] == [] and held["budget"]["seconds"] is None
    assert all(abs(r["before"] - 0.1) < 1e-9 for r in held["rows"] + held["controls"])


def test_cheap_frames_all_fit(monkeypatch):
    """Intention: at a small size (1 s a frame) the same time reads every frame — fewer only when they cost more."""
    _size(monkeypatch)
    _clock(monkeypatch, 1.0)
    held = LookAhead().read(Concept(), Frames(), 0, 7, ReadBudget(470.0))
    assert len(held["rows"]) == module.LOOK_AHEAD and len(held["controls"]) == module.CONTROL_FRAMES


def test_the_turn_gives_the_look_ahead_its_reading_time():
    """Intention: the turn builds the budget from its own time and passes it to the look-ahead, and files it."""
    import inspect
    body = inspect.getsource(module.TrueImageLessonsStep.body)
    assert "ReadBudget.for_turn(self.turn_seconds()" in body and "int(progress[\"lessons\"]), budget)" in body
    assert "\"read_budget\"" in body
