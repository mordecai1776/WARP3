# WARP3/warp2/capability/tests/test_a_try_runs_in_a_child_and_ends_in_the_runner.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/capability/tests/test_a_try_runs_in_a_child_and_ends_in_the_runner.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/capability.py (CapabilityStep, TryInChild), warp2/capability/notes.py (TaskNotes).
#  Description:
#    The Eye's try at a model task runs in a child (BUILD_LOG 2882): the step hands back a child body of plain
#    values; the child chooses and tries with no loop, store or thread, saves its Eye before it ends, and hands
#    back plain values; the runner drops its own Eye unsaved and does the ending (KG facts, the thread) itself,
#    with the same answer keys the inline step gives.
#  User intention (Andrew, 2026-10-08: "go on with 3" - a heavy step's body runs in a child so the runner keeps
#    beating); measured 2026-12-11: try 25942 grew the runner 22,949 MB.
# ============================================================================
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[3]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from warp2.work.side import capability  # noqa: E402
from warp2.work.side.capability import CapabilityStep, TryInChild  # noqa: E402

TASK = {"id": "text-classification", "label": "text-classification"}
NOTE = {"task": "text-classification", "dataset": "a/b", "said": "the Eye got 40%", "right": 0.4, "guessing": 0.5}


class _Store:
    """Intention: a KG stand-in that keeps the facts told to it."""

    def __init__(self):
        """Intention: no facts yet."""
        self.facts = []

    def assert_fact(self, subject, verb, attr=None, value=None):
        """Intention: keep one fact."""
        self.facts.append((subject, attr, value))


def _shared(tmp_path, store=None):
    """Intention: a shared stand-in with a state folder, a loop holding a store, and a thread that keeps what is said."""
    said = []
    return SimpleNamespace(state=tmp_path, root=None, loop=SimpleNamespace(store=store, projects=None),
                           tell=lambda text, task=None: said.append(text), said=said)


def _no_eye(monkeypatch, calls):
    """Intention: the try itself stood in (it would open the Eye), and every put-down of the Eye counted."""
    def tried(self):
        """Intention: what a try hands back, and which shared it saw."""
        calls.append(("tried", getattr(self.shared, "loop", "no loop")))
        return {"task": dict(TASK), "dataset": "a/b", "note": dict(NOTE), "standing_line": ""}
    monkeypatch.setattr(CapabilityStep, "try_once", tried)
    from warp2.work.side import asked_child
    monkeypatch.setattr(asked_child, "put_down_picture_work", lambda save=True: calls.append(("put_down", save)))


def test_the_step_hands_back_a_child_body_of_plain_values(tmp_path):
    """Intention: with a state folder the try is a child body (it was None, so it ran in the runner); none without."""
    body = CapabilityStep(_shared(tmp_path)).child()
    assert isinstance(body, TryInChild)
    assert body.state == str(tmp_path)
    assert CapabilityStep(SimpleNamespace(state=None)).child() is None


def test_the_child_tries_without_the_loop_saves_its_eye_and_answers_in_plain_values(tmp_path, monkeypatch):
    """Intention: the child's step has no loop; its Eye is saved before it ends; its answer survives JSON."""
    calls = []
    _no_eye(monkeypatch, calls)
    value = TryInChild(tmp_path)()
    assert calls == [("tried", "no loop"), ("put_down", True)]
    assert json.loads(json.dumps(value)) == value
    assert value["in_child"] is True and value["task"] == TASK["id"] and value["task_asked"] == TASK


def test_the_runner_drops_its_eye_unsaved_then_ends_the_try_with_the_same_keys(tmp_path, monkeypatch):
    """Intention: after the child, the runner's Eye is dropped unsaved, the KG gets the try's facts, the thread is
    told, and the answer carries every key the inline step's answer does."""
    calls = []
    _no_eye(monkeypatch, calls)
    store = _Store()
    shared = _shared(tmp_path, store)
    value = TryInChild(tmp_path)()
    calls.clear()
    step = CapabilityStep(shared)
    step.after_child(value)
    assert calls == [("put_down", False)]
    assert ("task:text-classification", "kind", "model_task") in store.facts
    assert shared.said and "40%" in shared.said[0]
    inline = CapabilityStep(_shared(tmp_path / "inline", _Store())).body()
    assert set(inline) <= set(value), set(inline) - set(value)
    assert value["note"] == inline["note"] and value["dataset"] == inline["dataset"]


def test_an_answer_with_no_task_is_not_ended_as_a_try(tmp_path, monkeypatch):
    """Intention: a child that found no list of tasks hands back only what it said; the runner tells the KG nothing."""
    calls = []
    _no_eye(monkeypatch, calls)
    store = _Store()
    CapabilityStep(_shared(tmp_path, store)).after_child({"said": "the hub's list of tasks could not be had"})
    assert store.facts == []
