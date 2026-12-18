# WARP3/warp2/work/side/tests/test_practice_draws_teach_draw.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_practice_draws_teach_draw.py
#  Used by   : CHECK_FIXES.bat; pytest.
#  Uses      : warp2/work/side/practice_draw.py, warp2/work/side/turns.py,
#              projects/behemoth_eye/eye/warp_eye.py (WarpEye.answer_with_actions).
#  Description:
#    BUILD_LOG 3022: the Eye's draw action had "did" 0 after 1,100 answers -
#    nothing drew any more. A practice-drawing step now draws when no person
#    waits, its lesson counted apart ("practice_did"). These hold: the
#    practice mark is counted; the least-practised subject with pictures and
#    a concept goes next; a waiting ask makes practice give way; the step is
#    in the warp's turn order; a drawing names the code it ran on (BUILD_LOG 3040).
#  User intention (Andrew, 2026-11-22 16:50): "we need to get the action side
#    fixed".
# ============================================================================
"""The Eye practises drawing, and the practice is counted apart."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from projects.behemoth_eye.eye.warp_eye import WarpEye
from warp2.work.side.practice_draw import DrawnBy, PracticeChoice, PracticeDrawStep


class _Action:
    """Intention: an action with one choice, as the Eye's draw action has."""

    choices = ["pixels"]


class _Eye:
    """Intention: the little of the Eye answer_with_actions touches."""

    def __init__(self) -> None:
        """Intention: one action, draw; teaching recorded."""
        self.actions = SimpleNamespace(pairs={"draw": _Action()})
        self.taught = []

    def teach_action(self, name, seen, wanted, again=1) -> None:
        """Intention: record the lesson."""
        self.taught.append((name, wanted))

    def record_outside_action(self, *a) -> None:
        """Intention: nothing outside here."""


def _answer(practice: bool) -> dict:
    """Intention: one draw done, answered through the real answer_with_actions; the counts."""
    me = SimpleNamespace(eye=_Eye(), answers={})
    seen = SimpleNamespace(actions=[{"action": "draw", "choice": "pixels"}])
    WarpEye.answer_with_actions(me, seen, "draw", practice=practice)
    return me.answers["draw"]


def test_a_practice_draw_is_counted_apart() -> None:
    """Intention: practice adds to did AND to practice_did; an asked draw adds to did only."""
    practised = _answer(True)
    asked = _answer(False)
    assert practised["did"] == 1 and practised["practice_did"] == 1
    assert asked["did"] == 1 and "practice_did" not in asked


def test_the_least_practised_subject_with_pictures_goes_next() -> None:
    """Intention: no pictures or no concept - never; otherwise fewest practice drawings, by name when tied."""
    seen = {"cat": ["a.png"], "dog": ["b.png"], "tree": [], "lone": ["c.png"]}
    known = {"cat", "dog", "tree"}
    assert PracticeChoice.next(seen, known, {"cat": 2, "dog": 1}) == "dog"
    assert PracticeChoice.next(seen, known, {"cat": 1, "dog": 1}) == "cat"
    assert PracticeChoice.next({"tree": []}, known, {}) == ""


def test_practice_gives_way_to_a_waiting_ask(monkeypatch, tmp_path) -> None:
    """Intention: a person's ask waiting - nothing drawn, the Eye never loaded."""
    import warp2.work.side.asked as asked
    folder = SimpleNamespace(waiting=lambda kind="": [("x.json", {"subject": "cat"})])
    monkeypatch.setattr(asked, "_requests", lambda shared: folder)
    step = PracticeDrawStep(SimpleNamespace(root=tmp_path, state=tmp_path))
    assert step.draw()["did"] == "nothing"


def test_practice_drawing_is_in_the_turn_order() -> None:
    """Intention: built AND put in - the warp gives the step turns."""
    from warp2.work.side.turns import ORDER
    assert PracticeDrawStep in ORDER


def test_a_drawing_names_the_code_it_ran_on() -> None:
    """Intention (BUILD_LOG 3040, Muse 3911): the drawing class's file, its sha256 and when it was saved come back,
    so drawings before and after a fix to that file are told apart; nothing at all for a class with no file."""
    import hashlib
    import sys
    from projects.behemoth_eye.eye.warp_pictures import EyePictures
    me = EyePictures.__new__(EyePictures)
    mark = DrawnBy.of(me)
    path = sys.modules[EyePictures.__module__].__file__
    assert mark["file"] == "warp_pictures.py"
    assert mark["sha256"] == hashlib.sha256(open(path, "rb").read()).hexdigest()
    assert mark["saved"].endswith("Z")
    nowhere = type("Nowhere", (), {"__module__": "no_such_module_here"})()
    assert DrawnBy.of(nowhere) == {}


@pytest.mark.parametrize("reading", [{"cat": 0.6, "not cat": 0.4},
                                     {"not read": "NotSmallerThanRaw: form exceeds raw"}, {}])
def test_a_practice_receipt_keeps_the_generators_reading(monkeypatch, tmp_path, reading) -> None:
    """Intention: a completed drawing keeps its actual concept reading, refusal or empty result beside its count."""
    from warp2.ask.visual import VisualLearning

    class Drawing:
        """Intention: a stand-in generator returns the existing reading contract without loading or teaching an Eye."""

        def __init__(self):
            """Intention: one known subject and empty action counts for this stand-in."""
            self.seen = {"cat": ["a.png"]}
            self.eye = SimpleNamespace(concepts=SimpleNamespace(pairs={"cat": object()}))
            self.warp = SimpleNamespace(answers={})

        def generate(self, subject, where, seed, practice):
            """Intention: save a stand-in image and count the draw, returning a reading independently of completion."""
            assert (subject, seed, practice) == ("cat", 0, True)
            where.parent.mkdir(parents=True, exist_ok=True)
            where.write_bytes(b"stand-in drawing")
            self.warp.answers["draw"] = {"did": 1, "practice_did": 1}
            return {"reading": reading}

    model = Drawing()
    monkeypatch.setattr(VisualLearning, "_model", lambda self: model)
    step = PracticeDrawStep(SimpleNamespace(root=tmp_path, state=tmp_path))
    monkeypatch.setattr(step, "_ask_waits", lambda: False)
    shown = []
    monkeypatch.setattr(step, "_show", lambda subject, where: shown.append((subject, where)))
    result = step.draw()
    assert result["did"] == "drew" and result["practice_count"] == 1
    assert result["reading"] == reading
    assert result["draw_after"] == {"did": 1, "practice_did": 1}
    assert step._drawn() == {"cat": 1}
    assert shown == [("cat", tmp_path / "visual_learning/practice_draws/cat_00000.png")]
