# WARP3/warp2/work/side/tests/test_practice_runs_the_eye_in_a_child.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_practice_runs_the_eye_in_a_child.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/practice.py (PracticeStep), warp2/work/side/practice_child.py
#              (EyeLevels, PracticeEyeInChild), warp2/make/practice.py (turn).
#  Description:
#    When the leading need is the Eye's part, practice_what_is_weakest hands back a child body (the Eye never opens
#    in the runner); when it is the models' or a gate rule's, it runs here as before; the child tries the Eye's levels
#    in order until one is practised; and when the Eye had nothing, the runner goes on with the rest.
#  User intention (Andrew, 2026-11-05): "Let's do them all" — the step ran ~48 min against 8 and grew the runner
#    1.75 -> 4.19 GB by opening the Eye in it.
# ============================================================================
from __future__ import annotations

import pickle
from types import SimpleNamespace

import pytest

from warp2.make import practice as make_practice
from warp2.make import training_needs
from warp2.work.side import practice_child
from warp2.work.side.practice import PracticeStep
from warp2.work.side.practice_child import EyeLevels, PracticeEyeInChild

EYE = {"kind": "eye", "maker": "eye:parts", "level": "rung1", "need": 0.9, "area": "the Eye"}
EYE2 = {"kind": "eye", "maker": "eye:parts", "level": "rung2", "need": 0.8, "area": "the Eye"}
MODELS = {"kind": "models", "maker": "models", "level": "rung1", "need": 0.7, "area": "models"}


@pytest.fixture
def world(tmp_path, monkeypatch):
    """Intention: a step with a stand-in loop, the needs and the passed work set by each test."""
    told = []
    shared = SimpleNamespace(root=tmp_path, state=tmp_path / "state",
                             loop=SimpleNamespace(store=None, fleet=None, queue=None),
                             tell=lambda text, **kw: told.append(text))
    monkeypatch.setattr(make_practice, "_passed_at", lambda state, level: [{"x": 1}] if level != "empty" else [])
    monkeypatch.delenv("WARP3_PRACTICE_INLINE", raising=False)
    return SimpleNamespace(step=PracticeStep(shared), told=told, monkeypatch=monkeypatch)


def _needs(monkeypatch, rows):
    """Intention: the needs, in order of need."""
    monkeypatch.setattr(training_needs, "needs", lambda *a, **k: list(rows))


def test_the_eye_leading_goes_to_a_child_that_crosses_into_a_process(world):
    """Intention: the Eye's levels, in order, up to the first need that is not the Eye's; the body pickles."""
    _needs(world.monkeypatch, [EYE, EYE2, MODELS])
    body = world.step.child()
    assert isinstance(body, PracticeEyeInChild)
    assert [lv for lv, _, _ in body.levels] == ["rung1", "rung2"]
    assert pickle.loads(pickle.dumps(body)).levels == body.levels


def test_models_leading_stays_in_the_runner(world):
    """Intention: a need that needs the runner's fleet runs here, as before."""
    _needs(world.monkeypatch, [MODELS, EYE])
    assert world.step.child() is None


def test_an_eye_level_with_nothing_passed_is_not_sent(world):
    """Intention: a level with no passed work has nothing to practise; it is passed over without opening the Eye."""
    _needs(world.monkeypatch, [dict(EYE, level="empty"), MODELS])
    assert EyeLevels.leading("s", None, None, None) == []


def test_the_child_tries_levels_until_one_is_practised(world, tmp_path):
    """Intention: the first level had nothing; the second was practised and is handed back with its need."""
    calls = []

    def eye(state, ledger, level):
        calls.append(level)
        return {"did": "nothing", "why": "all right"} if level == "rung1" else {"did": "practised", "level": level}

    world.monkeypatch.setattr(make_practice, "eye", eye)
    saved = []
    world.monkeypatch.setattr("warp2.make.ledger.make_ledger",
                              lambda state: SimpleNamespace(save=lambda: saved.append(1)))
    said = PracticeEyeInChild(tmp_path, [("rung1", 0.9, "the Eye"), ("rung2", 0.8, "the Eye")])()
    assert calls == ["rung1", "rung2"]
    assert said["did"] == "practised" and said["need"] == 0.8 and said["in_child"] is True and saved


def test_when_the_eye_had_nothing_the_runner_goes_on_with_the_rest(world):
    """Intention: after a child that practised nothing, the models' need is practised here, never the Eye's."""
    _needs(world.monkeypatch, [EYE, MODELS])
    seen = []

    def models(state, fleet, ledger, level):
        seen.append(("models", level))
        return {"did": "practised", "who": "m", "level": level}

    world.monkeypatch.setattr(make_practice, "models", models)
    world.monkeypatch.setattr(make_practice, "eye", lambda *a: pytest.fail("the Eye must not open in the runner"))
    world.monkeypatch.setattr("warp2.work.side.asked_child.put_down_picture_work", lambda save=True: None)
    world.monkeypatch.setattr("warp2.make.ledger.make_ledger", lambda state: SimpleNamespace(save=lambda: None))
    world.step.after_child({"did": "nothing", "in_child": True})
    assert seen == [("models", "rung1")] and world.told


def test_the_old_way_still_runs_inline_when_asked(world):
    """Intention: WARP3_PRACTICE_INLINE=1 keeps it all in the runner."""
    _needs(world.monkeypatch, [EYE])
    world.monkeypatch.setenv("WARP3_PRACTICE_INLINE", "1")
    assert world.step.child() is None
