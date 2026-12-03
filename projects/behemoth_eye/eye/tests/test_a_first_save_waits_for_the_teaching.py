# WARP3/projects/behemoth_eye/eye/tests/test_a_first_save_waits_for_the_teaching.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_first_save_waits_for_the_teaching.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : eye/warp_eye.py (EyeBook, EyePart.learn, _may_save_while_reading),
#              eye/turn_clock.py (turn); (stdlib) tempfile, time.
#  Description:
#    Inside a turn, in a process that has not yet measured a save, a lesson
#    does not save between examples (a fresh child's first save was measured
#    at 306 s and used the whole turn, so "blocks: action" was taught 0
#    steps on 0 rows). It saves once, after it has been taught, so nothing
#    read or taught is lost. With no turn, or once a save has been measured,
#    it saves as it goes, as before.
#  User intention (Andrew, 2026-11-08 20:24): "Make sure when it stops
#    training that it keeps the training it had already done"; (2026-11-10
#    17:02): "why are things going over what is expected it should be built
#    to avoid that to begin with". (BUILD_LOG 2200.)
# ============================================================================
from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from projects.behemoth_eye.eye.turn_clock import turn  # noqa: E402
from projects.behemoth_eye.eye.warp_eye import EyeBook  # noqa: E402

KINDS = {"weather": ["rain", "forecast", "city"], "bank": ["balance", "account", "payment"]}


def _examples(count: int) -> tuple:
    """Intention: `count` short text examples of two kinds, in turn."""
    names = sorted(KINDS)
    rows = [(f"please {KINDS[names[i % 2]][i % 3]} for my day {i}", names[i % 2]) for i in range(count)]
    return [[{"name": "text", "weight": 1.0, "says": text, "holds": []}] for text, _ in rows], [kind for _, kind in rows]


class SlowFirstSave:
    """Intention: stands in for the Eye's write - notes when it ran and how many examples were taught by then, and
    makes the first one cost real time, as the 306 s save does on the machine."""

    def __init__(self, warp, seconds: float) -> None:
        """Intention: stand in front of the Eye's own write."""
        self.write, self.warp, self.seconds, self.calls = warp._write_all, warp, float(seconds), []
        warp._write_all = self

    def __call__(self):
        """Intention: one write, noted, the first one slow."""
        parts = self.warp.parts.get("task: slow", {})
        self.calls.append(parts.get("taught_right"))
        if len(self.calls) == 1:
            time.sleep(self.seconds)
        return self.write()


def test_inside_a_turn_a_first_save_waits_until_the_lesson_is_taught():
    book = EyeBook(Path(tempfile.mkdtemp()))
    tags, labels = _examples(20)
    book.warp.pace = type(book.warp.pace)()      # a fresh process: no save measured yet
    saves = SlowFirstSave(book.warp, 3.0)
    with turn(4.0):
        said = book.learn("task: slow", tags, labels, sorted(KINDS), "vector", everything=False)["task"]
    assert said["steps"] >= 1 and said["fit_rows"] > 0, f"the lesson was taught, not starved by a save: {said}"
    assert len(saves.calls) == 1, "one save, after the teaching"
    assert saves.calls[0] is not None, "the save came after the teaching had been measured"


def test_with_a_measured_save_or_no_turn_it_saves_as_it_goes():
    book = EyeBook(Path(tempfile.mkdtemp()))
    part = book.pair("task: as before", sorted(KINDS), "vector")
    assert part._may_save_while_reading() is True          # no turn open
    with turn(10.0):
        book.warp.pace.last_end = None
        assert part._may_save_while_reading() is False
        book.warp.pace.last_end = time.monotonic()
        assert part._may_save_while_reading() is True
