# WARP3/projects/behemoth_eye/eye/tests/test_a_lesson_is_taught_on_what_it_read_when_its_rows_were_marked.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/
#              test_a_lesson_is_taught_on_what_it_read_when_its_rows_were_marked.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : eye/warp_eye.py (EyeBook, EyePart.learn), eye/turn_clock.py
#              (turn), eye/picture_measures.py (PictureMeasures.lesson);
#              (stdlib) time, tempfile.
#  Description:
#    When a lesson's measure moved an adapter, every kept example's rows are
#    marked to be read again - the lesson's own too. Inside a turn with no
#    time left to read them, the lesson was taught on 0 rows, 0 steps (seen
#    live 2026-11-25 for "blocks: chat", "blocks: code", "blocks: fleet",
#    lesson after lesson). Now it is taught on the rows it read itself, and
#    the kept set still says its rows are to be read again.
#  User intention (Andrew, 2026-10-25): the pairs are SAVED AND RETRAINED;
#    "If a pair stays at 0 steps while it has usable pictures, that is a bug:
#    fix it." (2026-11-09 22:53): "All work on the warp should use a set
#    amount of compute and be built to do so." (BUILD_LOG 2251.)
# ============================================================================
from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from projects.behemoth_eye.eye import picture_measures  # noqa: E402
from projects.behemoth_eye.eye.turn_clock import turn  # noqa: E402
from projects.behemoth_eye.eye.warp_eye import EyeBook  # noqa: E402

KINDS = {"weather": ["rain", "forecast", "city"], "bank": ["balance", "account", "payment"]}


def _examples(count: int) -> tuple:
    """Intention: `count` short text examples of two kinds, in turn, as the task try gives them."""
    names = sorted(KINDS)
    rows = [(f"please {KINDS[names[i % 2]][i % 3]} for my day {i}", names[i % 2]) for i in range(count)]
    return [[{"name": "text", "weight": 1.0, "says": text, "holds": []}] for text, _ in rows], [kind for _, kind in rows]


class SlowReading:
    """Intention: makes reading an example cost real time, as bringing its company in from disk does on the machine."""

    def __init__(self, eye, seconds: float) -> None:
        """Intention: stand in front of the Eye's own reading and wait before each one."""
        self.read, self.seconds = eye.piece_rows, float(seconds)
        eye.piece_rows = self

    def __call__(self, *given, **named):
        """Intention: one reading, after its wait."""
        time.sleep(self.seconds)
        return self.read(*given, **named)


def _adapter_moved(self, array, modality, label, weight):
    """Intention: what the "own" measure does when it moved an adapter - every kept row marked to be read again."""
    kept = self.part.warp.pending.get(self.part.name, [])
    for i, k in enumerate(kept):
        kept[i] = k[:4] + (None,)
    return {"on": {"own": True}, "shown": 0, "aligned": 1}


def test_a_lesson_whose_rows_were_all_marked_is_still_taught_on_what_it_read(monkeypatch):
    book = EyeBook(Path(tempfile.mkdtemp()))
    tags, labels = _examples(6)
    # Intention: the Eye's first look is slow by itself (it is made then); it is taken before the turn.
    book.learn("task: warm", tags[:2], labels[:2], sorted(KINDS), "vector", everything=False)
    monkeypatch.setattr(picture_measures.PictureMeasures, "lesson", _adapter_moved)
    SlowReading(book.warp.eye, 1.0)
    with turn(1.2):
        said = book.learn("task: marked", tags, labels, sorted(KINDS), "vector", everything=False)["task"]
    assert said["taught"] >= 1
    assert said["left"] > 0, "the turn was spent on the reading, as measured live"
    assert said["fit_rows"] >= 1, "taught on the rows the lesson read, not on nothing"
    assert said["steps"] >= 1
    kept = book.warp.pending.get("task: marked", [])
    assert kept and all(k[4] is None for k in kept), "the kept set is still read fresh at a lesson with time"


def test_with_no_turn_the_marked_rows_are_read_again_as_before(monkeypatch):
    book = EyeBook(Path(tempfile.mkdtemp()))
    tags, labels = _examples(4)
    monkeypatch.setattr(picture_measures.PictureMeasures, "lesson", _adapter_moved)
    said = book.learn("task: free", tags, labels, sorted(KINDS), "vector", everything=False)["task"]
    assert said["left"] == 0
    assert said["fit_rows"] >= said["taught"] >= 1
    kept = book.warp.pending.get("task: free", [])
    assert kept and all(k[4] is not None for k in kept), "with time, every marked row was read again"
