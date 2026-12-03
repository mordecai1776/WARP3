# WARP3/warp2/make/tests/test_scoring_reads_change_nothing.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/make/tests/test_scoring_reads_change_nothing.py
#  Used by   : run_tests.py, CHECK_FIXES.bat.
#  Uses      : warp2/make/{measure_read,eye_lessons,practice}.py, warp2/capability/trial.py.
#  Description:
#    BUILD_LOG 2491: the reads that only score the Eye (the judge's guesses,
#    the practice answers, a try's held-out test) ask the book to change
#    nothing (measure=True); a book with no `measure` is still read.
#  User intention (Andrew, his law as Muse 2852/2855 quote it): a self-test
#    is a measure and a store, never a training input.
# ============================================================================
from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


class _Book:
    """Intention: a stand-in Eye book that remembers how it was asked to read."""

    def __init__(self):
        self.asked = []

    def tasks(self):
        return ["judge: x"]

    def read(self, task, inputs, measure=False):
        self.asked.append(measure)
        return [{"passed": 0.7, "failed": 0.3} for _ in inputs]


class _OldBook(_Book):
    """Intention: a book whose read has no `measure` (an older book or a test stand-in)."""

    def read(self, task, inputs):
        self.asked.append(None)
        return [{"passed": 0.7, "failed": 0.3} for _ in inputs]


def test_the_judges_guesses_are_read_to_measure_only():
    from warp2.make.eye_lessons import _guesses_right
    book = _Book()
    said = _guesses_right(book, "judge: x", [[1.0], [2.0]], ["passed", "failed"])
    assert said["of"] == 2 and said["right"] == 1
    assert book.asked == [True]


def test_a_book_with_no_measure_is_still_read():
    from warp2.make.measure_read import measure_read
    book = _OldBook()
    assert len(measure_read(book, "judge: x", [[1.0]])) == 1
    assert book.asked == [None]


def _scoring_calls(path: str, func: str) -> list:
    """Intention: the names of what `func` in `path` calls to read the book."""
    tree = ast.parse((ROOT / path).read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == func:
            return [n for n in ast.walk(node) if isinstance(n, ast.Call)]
    raise AssertionError(f"{func} not found in {path}")


def _reads_plainly(calls) -> bool:
    """Intention: True when a call is book.read(...) with no measure."""
    for c in calls:
        f = c.func
        if isinstance(f, ast.Attribute) and f.attr == "read" and getattr(f.value, "id", "") == "book":
            if not any(k.arg == "measure" for k in c.keywords):
                return True
    return False


def _uses_measure_read(calls) -> bool:
    return any(getattr(c.func, "id", "") == "measure_read" for c in calls)


def test_practice_answers_are_read_to_measure_only():
    calls = _scoring_calls("warp2/make/practice.py", "eye")
    assert _uses_measure_read(calls) and not _reads_plainly(calls)


def test_a_trys_held_out_test_is_read_to_measure_only():
    src = (ROOT / "warp2/capability/trial.py").read_text(encoding="utf-8")
    assert "read_back = measure_read(book, part, test_x)" in src
    assert "read_back = book.read(part, test_x)" not in src


def test_measure_read_adds_no_caught_default():
    """Intention: BUILD_LOG 2492 - measure_read.py catches no error to read plainly in its place (the start gate's
    fault check stopped the warp on that line); a read with an unseeable signature is said, not hidden."""
    from warp2.builders import faults
    found = [kind for kind, _, _ in faults.faults_in(ROOT / "warp2/make/measure_read.py")]
    assert "except_default" not in found


def test_the_judges_rows_name_their_series():
    """Intention: BUILD_LOG 2493 (Muse 2858, "mark the break") - each before/after row of the judge's guesses names
    the measure-only series, so it is never read in one line with the asides-on rows from before 2491."""
    src = (ROOT / "warp2/make/eye_lessons.py").read_text(encoding="utf-8")
    from warp2.make import eye_lessons
    assert eye_lessons.GUESS_SERIES == "measure_only_since_2491"
    assert '"series": GUESS_SERIES' in src
