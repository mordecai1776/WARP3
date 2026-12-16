# WARP3/warp2/work/side/tests/test_the_eyes_held_apart_answer_is_a_graded_answer.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_the_eyes_held_apart_answer_is_a_graded_answer.py
#  Used by   : pytest (RUN_TESTS.bat, CHECK_FIXES.bat).
#  Uses      : warp2/work/side/media_lessons.py (MediaLessons._graded), warp2/train/outputs.py (the record it
#              writes to), warp2/progress/graded.py (the reading the tab draws).
#  Description:
#    A clip the Eye was never taught from, answered right or wrong, is written to the record of graded answers
#    under the Eye's own part - so the Eye stands in the graded-answers graphs beside every other model, where it
#    stood in none before. The score kept is the share the Eye gave the RIGHT label.
#  User intention (Andrew, 2026-12-15 12:25): "on the gui the did it improve tab lets have it seprate out all the
#    modles"; 2026-09-25: "everything every model does must be kept as training".
# ============================================================================
from __future__ import annotations

from types import SimpleNamespace


def _lessons(state):
    """Intention: a MediaLessons with only what `_graded` reads - no Eye, no clips, nothing opened."""
    from warp2.work.side.media_lessons import MediaLessons
    made = MediaLessons.__new__(MediaLessons)
    made.state = state
    made.part = "sound samples"
    made.modality = "sound"
    return made


def test_a_held_apart_answer_is_written_as_a_graded_answer(tmp_path):
    """Intention: right and wrong both written, under the Eye's part, with the share of the right label as score."""
    from warp2.progress.graded import by_model, whose
    from warp2.train.outputs import Outputs
    made = _lessons(tmp_path)
    made._graded("a.wav", "breathing", "breathing", {"breathing": 0.8, "cat": 0.2})
    made._graded("b.wav", "cat", "breathing", {"breathing": 0.6, "cat": 0.1})
    made._graded("c.wav", "cat", None, {})
    rows = [row for row in Outputs(tmp_path).rows() if row.get("e") == "graded"]
    assert len(rows) == len(("right", "wrong", "nothing"))
    assert [row["passed"] for row in rows] == [True, False, False]
    assert [row["score"] for row in rows] == [0.8, 0.1, 0.0]
    assert all(whose(row) == ["eye:sound samples"] for row in rows), "the Eye's own part is who answered"
    assert all(row["how"] == "held apart" for row in rows)
    # Intention: and the tab's own reading now holds the Eye, which is the whole point.
    days = by_model(Outputs(tmp_path).path)
    assert "eye:sound samples" in days and sum(day["n"] for day in days["eye:sound samples"]) == len(rows)


def test_a_record_that_cannot_be_written_does_not_stop_the_lesson(tmp_path, monkeypatch):
    """Intention: the measure is written where it can be; a turn is never lost because the record would not take it."""
    from warp2.record import swallowed
    made = _lessons(tmp_path)
    said = []
    monkeypatch.setattr(swallowed, "noted", lambda where, trouble: said.append(where))
    monkeypatch.setattr("warp2.train.outputs.Outputs.graded_answer",
                        lambda *a, **k: (_ for _ in ()).throw(OSError("no room")))
    made._graded("a.wav", "cat", "cat", {"cat": 1.0})
    assert said == ["warp2/work/side/media_lessons.py:MediaLessons._graded"]
