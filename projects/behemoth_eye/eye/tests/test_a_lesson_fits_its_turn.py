# WARP3/projects/behemoth_eye/eye/tests/test_a_lesson_fits_its_turn.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_lesson_fits_its_turn.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : eye/warp_eye.py (EyeBook, EyePart.learn, _reading_is_done,
#              _teaching_took), eye/turn_clock.py (turn); warp2/work/side/
#              clocked_child.py (ClockedChild), warp2/work/side/turns.py
#              (SideTurns._turn_seconds); (stdlib) time, tempfile.
#  Description:
#    A part's lesson fits the turn it is given. Inside a turn, reading
#    examples stops while the turn still has time to teach, the examples not
#    read are counted, the teaching takes more than one step, and what the
#    teaching needed is kept with the part for its next lesson. With no turn
#    every example is read, as before. A lesson stopped part way keeps what
#    it read (the Eye is saved as it goes). A step's child body runs inside
#    its step's turn.
#  User intention (Andrew, 2026-11-09 22:53): "All work on the warp should use
#    a set amount of compute and be built to do so." (2026-11-10 17:02): "I
#    told you things save so that loss doesn't happen and why are things
#    going over what is expected it should be built to avoid that to begin
#    with"; (17:10): "Put it in everywhere". (BUILD_LOG 1499.)
# ============================================================================
from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

# Intention: named as the WARP names them (projects.behemoth_eye...), so the turn a step's door opens is the one the
# Eye reads - under another name Python holds a second copy of the clock.
from projects.behemoth_eye.eye.turn_clock import current, turn  # noqa: E402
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
        self.read, self.seconds, self.times = eye.piece_rows, float(seconds), 0
        eye.piece_rows = self

    def __call__(self, *given, **named):
        """Intention: one reading, counted, after its wait."""
        self.times += 1
        time.sleep(self.seconds)
        return self.read(*given, **named)


def test_inside_a_turn_the_reading_stops_and_leaves_time_to_teach():
    book = EyeBook(Path(tempfile.mkdtemp()))
    tags, labels = _examples(60)
    # Intention: the Eye's first look is slow by itself (it is made then); it is taken before the turn is measured.
    book.learn("task: warm", tags[:2], labels[:2], sorted(KINDS), "vector", everything=False)
    slow = SlowReading(book.warp.eye, 0.2)
    given = 0.2 * len(labels)            # a turn the reading alone would fill, were every example read
    began = time.monotonic()
    with turn(given):
        said = book.learn("task: fits", tags, labels, sorted(KINDS), "vector", everything=False)["task"]
    spent = time.monotonic() - began
    assert said["left"] > 0, "the examples it had no time to read are counted, not read past the turn"
    assert said["taught"] + said["left"] <= len(labels)
    assert said["steps"] > 1, "the turn's teaching time was used - more than the one step a spent turn gets"
    assert spent < given + given / 2.0, f"the lesson ran {spent:.1f} s in a turn of {given:.0f}"
    record = book.warp.parts["task: fits"]
    assert record.get("teaching_needs", 0) > 0 and "taught_right" in record
    assert slow.times >= said["taught"]


def test_with_no_turn_every_example_is_read_as_before():
    book = EyeBook(Path(tempfile.mkdtemp()))
    tags, labels = _examples(10)
    assert current() is None
    said = book.learn("task: all", tags, labels, sorted(KINDS), "vector", everything=False)["task"]
    assert said["left"] == 0
    assert "teaching_needs" not in book.warp.parts["task: all"]


def test_a_part_that_could_not_finish_asks_for_more_teaching_next_time():
    book = EyeBook(Path(tempfile.mkdtemp()))
    part = book.pair("task: more", sorted(KINDS), "vector")
    record = book.warp.parts["task: more"]
    record["teaching_needs"] = 3.0
    with turn(10.0):
        # Intention: the reading is done once no more than what the teaching needs is left of the turn.
        assert part._reading_is_done(time.monotonic()) is False
    with turn(2.0):
        assert part._reading_is_done(time.monotonic()) is True


def test_a_lesson_stopped_part_way_keeps_what_it_read():
    home = Path(tempfile.mkdtemp())
    book = EyeBook(home)
    tags, labels = _examples(12)
    saves = []
    write = book.warp._write_all
    book.warp._write_all = lambda: (saves.append(len(book.warp.pending.get("task: kept", []))), write())[1]
    book.warp.pace.due = lambda: True
    book.learn("task: kept", tags, labels, sorted(KINDS), "vector", everything=False)
    assert len(saves) > 1, "the Eye is saved as the lesson goes, not only at its end"
    assert saves == sorted(saves) and saves[-1] > saves[0], "each save holds the examples read by then"


def test_a_steps_child_body_runs_inside_its_steps_turn():
    from warp2.work.side.clocked_child import ClockedChild
    from warp2.work.side.turns import SideTurns

    class Body:
        """Intention: a child body that says what turn it found itself in."""

        def __call__(self):
            """Intention: the seconds left of the turn this body is inside, or None."""
            clock = current()
            return None if clock is None else clock.left()

    class Step:
        """Intention: a step with no measure of its own and a third of the machine."""
        share = 1.0 / 3.0

    seconds = SideTurns._turn_seconds(Step())
    left = ClockedChild(Body(), seconds)()
    assert left is not None and 0.0 < left <= seconds
    with turn(seconds / 2.0):
        inner = ClockedChild(Body(), seconds)()
    assert inner <= seconds / 2.0, "a turn inside a turn keeps the sooner end"
    assert current() is None
