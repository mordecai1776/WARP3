# WARP3/warp2/work/side/tests/test_a_lesson_turn_learns_as_long_as_it_pays_to_open_and_save.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_a_lesson_turn_learns_as_long_as_it_pays_to_open_and_save.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : warp2/work/side/media_lessons.py (MediaInChild, lessons_of); projects/behemoth_eye/eye/turn_clock.py.
#  Description:
#    A media lesson turn is given the longer of its share of time and what the last turn of its kind paid to open and
#    save the Eye (kept as fixed_seconds), so most of a turn is learning, not opening and saving; and a lesson child
#    leaves its raw captures to the backlog step instead of opening the KG store to settle them.
#  User intention (Andrew, 2026-12-11 11:22): "get the eye training more".
# ============================================================================
from __future__ import annotations

from warp2.work.side import media_lessons


class _Lessons:
    """Intention: a stand-in kind of lesson whose last turn paid `fixed` seconds to open and save the Eye."""

    def __init__(self, fixed) -> None:
        """Intention: the kept progress it says."""
        self.fixed, self.given = fixed, None

    def _progress(self) -> dict:
        """Intention: the kept progress."""
        return {"taught": 3} if self.fixed is None else {"taught": 3, "fixed_seconds": self.fixed}

    def body(self) -> dict:
        """Intention: the turn's own time, as the turn clock says it."""
        from projects.behemoth_eye.eye.turn_clock import current
        self.given = current()
        return {"taught": 1}


def test_the_turn_is_at_least_as_long_as_opening_and_saving(monkeypatch):
    """Intention: a 600 s share and a 900 s open-and-save make a 900 s turn; a 100 s one leaves the share."""
    for fixed, wanted in ((900.0, 900.0), (100.0, 600.0), (None, 600.0)):
        made = _Lessons(fixed)
        monkeypatch.setattr(media_lessons, "lessons_of", lambda kind, state, made=made: made)
        said = media_lessons.MediaInChild(".", ".", "sound", 600.0)()
        assert said["turn_seconds"] == wanted and said["in_child"]


def test_a_lesson_childs_captures_are_left_to_the_backlog(tmp_path, monkeypatch):
    """Intention: with the lesson child's mark set, a published generation is not settled here - no store is opened
    (it would read the whole lane book) - and it is left whole for the backlog step."""
    from projects.behemoth_eye.eye.in_flight_capture import SETTLE_LATER, InFlightCapture
    capture = InFlightCapture(tmp_path / "archive", kg_state=tmp_path / "state")
    monkeypatch.setenv(SETTLE_LATER, "1")
    assert capture._settle({"target_directory": str(tmp_path)}) is False
    assert capture._store is None
