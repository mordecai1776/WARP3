# WARP3/warp2/work/side/tests/test_picture_steps_run_in_a_child.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_picture_steps_run_in_a_child.py
#  Used by   : pytest.
#  Uses      : warp2/work/side/images.py (ImagesStep), warp2/work/side/
#              true_image_lessons.py (TrueImageLessonsStep), warp2/work/side/
#              picture_child.py, warp2/models/free_card.py (_put_down_the_eye).
#  Description:
#    Image practice and the true-image lessons go to a child process carrying
#    only paths and their time; what the child noted is written by the runner;
#    and letting the Eye go saves held-back work first (never after a child).
#    No model is loaded here: the bodies and the Eye are stand-ins.
#  User intention (Andrew, 2026-11-01): "I want you to fix everything that is
#    wrong" — the runner kept the memory these two steps took.
# ============================================================================
from __future__ import annotations

import json
import pickle
import sys
from types import ModuleType, SimpleNamespace

from warp2.models import free_card
from warp2.work.side import asked_child, picture_child
from warp2.work.side.images import ImagesStep
from warp2.work.side.true_image_lessons import TrueImageLessonsStep


class _Store:
    """Intention: a store that keeps what it was told."""

    def __init__(self) -> None:
        self.facts = []

    def assert_fact(self, subject, relation, **fields):
        self.facts.append((subject, fields.get("attr")))


class _Ingestor:
    def __init__(self) -> None:
        self.blocks = []

    def ingest_visual(self, **fields):
        self.blocks.append(fields)


class _Mistakes:
    def __init__(self) -> None:
        self.notes, self.accepted = [], 0

    def note(self, target, said):
        self.notes.append((target, said))

    def note_accepted(self):
        self.accepted += 1


def _shared(tmp_path):
    loop = SimpleNamespace(mistakes=_Mistakes(), store=_Store())
    return SimpleNamespace(root=tmp_path / "tree", state=tmp_path / "state", loop=loop,
                           ingestor=_Ingestor(), last_subject="", tell=lambda *a, **k: None)


def test_both_turns_go_to_a_child_with_only_paths_and_their_time(tmp_path, monkeypatch):
    """Intention: the bodies cross a spawn boundary (plain values only); inline when asked or with no state."""
    monkeypatch.delenv("WARP3_PRACTICE_INLINE", raising=False)
    monkeypatch.delenv("WARP3_TRUE_IMAGE_INLINE", raising=False)
    practice = ImagesStep(_shared(tmp_path))
    practice.share = 0.5
    body = practice.child()
    assert isinstance(body, picture_child.PracticeInChild)
    assert set(vars(body)) == {"root", "state", "seconds", "child_startup"} and body.seconds > 0
    assert isinstance(pickle.loads(pickle.dumps(body)), picture_child.PracticeInChild)
    lessons = TrueImageLessonsStep(_shared(tmp_path))
    body = lessons.child()
    assert isinstance(body, picture_child.TrueImageInChild) and set(vars(body)) == {"root", "state"}
    pickle.dumps(body)
    monkeypatch.setenv("WARP3_PRACTICE_INLINE", "1")
    monkeypatch.setenv("WARP3_TRUE_IMAGE_INLINE", "1")
    assert practice.child() is None and lessons.child() is None
    monkeypatch.delenv("WARP3_PRACTICE_INLINE")
    assert ImagesStep(SimpleNamespace(state=None)).child() is None


def test_the_child_runs_the_same_body_and_hands_back_what_it_noted(tmp_path, monkeypatch):
    """Intention: in the child, blocks and mistakes are kept, not written; the runner writes them after."""
    def body(self):
        self.shared.loop.mistakes.note("practice:cat", "too dark")
        self.shared.loop.mistakes.note_accepted()
        self.shared.ingestor.ingest_visual(subject="cat", status="ok", approved=True, rounds=2)
        return {"subject": "cat", "status": "ok", "approved": True, "rounds": 2}
    monkeypatch.setattr(ImagesStep, "body", body)
    value = picture_child.PracticeInChild(tmp_path / "tree", tmp_path / "state", 5.0)()
    assert value["in_child"] and value["blocks"][0]["subject"] == "cat"
    json.dumps(value)
    put_down = []
    monkeypatch.setattr(asked_child, "put_down_picture_work", lambda save=True: put_down.append(save))
    shared = _shared(tmp_path)
    ImagesStep(shared).after_child(value)
    assert shared.last_subject == "cat" and shared.ingestor.blocks[0]["rounds"] == 2
    assert shared.loop.mistakes.notes == [("practice:cat", "too dark")] and shared.loop.mistakes.accepted == 1
    assert put_down == [False], "after the child the runner's copy is only dropped, never saved over the child's"
    ImagesStep(shared).before_child()
    assert put_down == [False, True]


def test_the_lessons_facts_are_written_by_the_runner_after_a_whole_turn(tmp_path, monkeypatch):
    """Intention: the child has no store; the runner writes the Eye's facts from the progress the child saved."""
    home = tmp_path / "state" / "visual_learning" / "true_image"
    home.mkdir(parents=True)
    (home / "progress.json").write_text(json.dumps({"lessons": 3, "results": [
        {"why": "lesson", "kind": "lens", "strength": 0.1, "smaller_by": 4}]}), encoding="utf-8")
    monkeypatch.setattr(asked_child, "put_down_picture_work", lambda save=True: None)
    shared = _shared(tmp_path)
    TrueImageLessonsStep(shared).after_child({"why": "nothing to teach", "in_child": True})
    assert shared.loop.store.facts == [], "a turn that stopped early wrote none inline either"
    TrueImageLessonsStep(shared).after_child({"facts_written": 0, "in_child": True})
    assert ("eye:error:lens", "lessons") in shared.loop.store.facts


def test_letting_the_eye_go_saves_its_held_back_work_first(monkeypatch):
    """Intention: WarpEye.forget's rule — an unsaved Eye is saved before it is dropped; after a child, only dropped."""
    saved = []

    class _Eye:
        def __init__(self, unsaved):
            self.unsaved = unsaved

        def save(self, force=False):
            saved.append(force)

    opened = {"a": _Eye(True), "b": _Eye(False)}
    module = ModuleType("projects.behemoth_eye.eye.warp_eye")
    module._registry = lambda: opened
    monkeypatch.setitem(sys.modules, "projects.behemoth_eye.eye.warp_eye", module)
    assert free_card._put_down_the_eye() is True
    assert saved == [True] and opened == {}
    opened["c"] = _Eye(True)
    assert free_card._put_down_the_eye(save=False) is True
    assert saved == [True] and opened == {}
