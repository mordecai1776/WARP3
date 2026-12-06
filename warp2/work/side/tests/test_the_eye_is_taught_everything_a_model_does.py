# WARP3/warp2/work/side/tests/test_the_eye_is_taught_everything_a_model_does.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_the_eye_is_taught_everything_a_model_does.py
#  Used by   : pytest (the turn with a real Eye runs on the PC; the rest anywhere); bench/vm_tests.py; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/eye_from_models.py; warp2/work/side/turns.py (ORDER, FOCUS_FIRST);
#              projects/behemoth_eye/eye/{warp_eye,dehydrated_only,door_count}.py - in the Eye test only.
#  Description:
#    The answers not yet taught are taken one kind of work after another, and one already taught is never taken
#    again. A long text is a lesson of windows spread over it; a short one is itself. What was taught and how
#    often the Eye was right beforehand is kept by kind. The step is one of the warp's own and leads the round
#    with the Eye's other lessons. And with a real Eye that takes only the dehydrated form: a turn teaches the
#    part for each kind of work, the door sees tags only, the Eye is asked before it is taught once it has the
#    part, and the next turn teaches nothing twice.
#  User intention (Andrew, 2026-12-03 20:49): "Everything that is done by a model should train the eye on that
#    task. EVERYTHING."
# ============================================================================
from __future__ import annotations

import json

import pytest

from warp2.work.side import eye_from_models


def _example(oid: str, kind: str, passed: bool, words: int = 12) -> dict:
    """Intention: one graded answer as the record gives it."""
    return {"source": "outputs", "output": oid, "kind": kind, "model": "nanny-1", "passed": passed,
            "instruction": " ".join(f"ask{n}" for n in range(words)) + f" about {kind}",
            "response": ("good " if passed else "bad ") + " ".join(f"said{n}" for n in range(words))}


def test_answers_are_taken_one_kind_after_another_and_never_twice():
    """Intention: no kind of work waits behind the kind the models do most; taught is taught."""
    examples = [_example("a1", "build", True), _example("a2", "build", False), _example("a3", "build", True),
                _example("b1", "judge", True), {"source": "elsewhere", "output": "x", "kind": "build"}]
    taken = [one["output"] for one in eye_from_models.in_turn(examples, taught={"a2"})]
    assert taken == ["a1", "b1", "a3"]
    assert eye_from_models.in_turn(examples, taught={"a1", "a2", "a3", "b1"}) == []


def test_a_long_text_is_windows_spread_over_it_and_a_short_one_is_itself():
    """Intention: a prompt of tens of thousands of characters is still a lesson one look holds."""
    long_text = " ".join(f"w{n}" for n in range(10000))
    cut = eye_from_models.windows_of(long_text)
    assert len(cut) == 10 and all(len(window.split()) == 100 for window in cut)   # fault: ok ten thousand words: the root is 100, the root of 100 windows is 10
    assert cut[0].startswith("w0 ") and cut[-1].split()[0] == "w9000"
    assert eye_from_models.windows_of("one two") == ["one two"]
    assert eye_from_models.part_of("build") == "models: build"


def test_what_was_taught_is_kept_by_kind_with_how_often_the_eye_was_right(tmp_path):
    """Intention: the measure that says how near the Eye is to doing a kind of work is kept, not worked out again."""
    progress = eye_from_models.Progress(tmp_path)
    progress.note(_example("a1", "build", True), None)
    progress.note(_example("a2", "build", False), True)
    progress.note(_example("a3", "build", True), False)
    progress.keep()
    again = eye_from_models.Progress(tmp_path)
    assert again.taught() == {"a1", "a2", "a3"}
    assert again.said["kinds"]["build"] == {"taught": 3, "asked": 2, "right": 1}
    assert json.loads((tmp_path / "training" / eye_from_models.KEPT).read_text())["taught"] == ["a1", "a2", "a3"]


def test_the_step_is_the_warps_own_and_leads_the_round():
    """Intention: it is in the loop's order, a learning step, and among the lessons a round opens with."""
    from warp2.work.side.turns import FOCUS_FIRST, ORDER
    step = eye_from_models.EyeFromModelsStep
    assert step in ORDER and step.learning and step.verb == "teach_eye_what_models_did"
    assert step.verb in FOCUS_FIRST


def test_a_turn_teaches_a_real_eye_each_kind_of_work_through_the_door_as_tags_only(tmp_path):
    """Intention: with an Eye that takes only the dehydrated form - the part for each kind is made and taught,
    nothing but tags goes through the door, the Eye is asked before it is taught, and nothing is taught twice."""
    pytest.importorskip("torch")
    from projects.behemoth_eye.eye import dehydrated_only, door_count
    from projects.behemoth_eye.eye.turn_clock import turn
    from projects.behemoth_eye.eye.warp_eye import EyeBook
    home = tmp_path / "models" / "eye"
    home.mkdir(parents=True)
    (home / dehydrated_only.MARK).write_text("{}", encoding="utf-8")
    book = EyeBook(tmp_path, device="cpu")
    examples = [_example("a1", "build", True), _example("b1", "judge", False), _example("a2", "build", False),
                _example("b2", "judge", True)]
    with turn(120.0):
        said = eye_from_models.one_turn(tmp_path, 0.0, book=book, examples=examples)
    assert said["taught"] == 4 and said["still_waiting"] == 0
    # Intention (BUILD_LOG 2697): each grade is the Eye's own concept, made by the look - no flat part; the Eye
    # answers by a quiet look, and before a kind has a concept nothing fires, so there is no answer.
    eye = book.warp.eye
    assert "models: build" not in book.warp.parts and "models: judge" not in book.warp.parts
    assert eye.named("models: build: passed") in eye.concepts.pairs
    assert eye.named("models: judge: failed") in eye.concepts.pairs
    answers = [one["eye_was_right_before"] for one in said["answers"]]
    assert answers[0] is None and answers[1] is None, "nothing fires before a kind has a concept"
    assert said["kinds"]["build"]["taught"] == 2 and said["kinds"]["build"]["asked"] == int(answers[2] is not None)
    assert isinstance(said["grew"], list)
    kept, fresh = door_count.read(home), book.warp.door.fresh
    assert kept["dehydrated"].get("web", 0) + fresh["dehydrated"].get("web", 0) > 0
    assert not kept["not_dehydrated"] and not fresh["not_dehydrated"]
    with turn(60.0):
        again = eye_from_models.one_turn(tmp_path, 0.0, book=book, examples=examples)
    assert again["taught"] == 0 and again["nothing_waiting"]
