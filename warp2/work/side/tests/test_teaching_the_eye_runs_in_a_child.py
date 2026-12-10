# WARP3/warp2/work/side/tests/test_teaching_the_eye_runs_in_a_child.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_teaching_the_eye_runs_in_a_child.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/make_eye.py (MakeEyeStep, TeachEyeInChild), warp2/work/side/asked_child.py.
#  Description:
#    teach_eye_what_was_made hands back a child body made of a plain path (it pickles); after the child the runner
#    drops its Eye copies and says what was taught. With no state, or WARP3_TEACH_EYE_INLINE=1, it teaches here.
#  User intention (Andrew, 2026-11-08 15:39): "We can't have the program taking up the entire RAM of the device" -
#    the step grew the runner by 19.7 GB on 2026-12-10 (BUILD_LOG 2858).
# ============================================================================
from __future__ import annotations

import pickle
from types import SimpleNamespace

import pytest

from warp2.make import eye_lessons
from warp2.work.side import asked_child
from warp2.work.side.make_eye import MakeEyeStep, TeachEyeInChild


@pytest.fixture
def world(tmp_path, monkeypatch):
    """Intention: a step with a real state folder, a thread that records, and a put-down that records."""
    told, put_down = [], []
    shared = SimpleNamespace(root=tmp_path, state=tmp_path / "state", tell=lambda text, **kw: told.append(text))
    monkeypatch.setattr(asked_child, "put_down_picture_work", lambda save=True: put_down.append(save))
    monkeypatch.delenv("WARP3_TEACH_EYE_INLINE", raising=False)
    return SimpleNamespace(step=MakeEyeStep(shared), shared=shared, told=told, put_down=put_down)


def test_the_teaching_goes_to_a_child_body_that_pickles(world):
    """Intention: the old step had no child body, so it ran inside the runner."""
    body = world.step.child()
    assert isinstance(body, TeachEyeInChild)
    again = pickle.loads(pickle.dumps(body))
    assert again.state == world.shared.state


def test_the_child_body_teaches_from_the_state_folder(world, monkeypatch):
    """Intention: the child does the same teaching the runner did."""
    seen = []
    monkeypatch.setattr(eye_lessons, "teach", lambda state: seen.append(state) or {"taught": {"code": 2}})
    assert world.step.child()() == {"taught": {"code": 2}}
    assert seen == [world.shared.state]


def test_around_the_child_the_eye_is_put_down_and_the_teaching_said(world):
    """Intention: saved before, dropped unsaved after; the levels taught said once."""
    world.step.before_child()
    world.step.after_child({"taught": {"code": 2}})
    assert world.put_down == [True, False]
    assert world.told == ["The Eye learned from the make cycle: 2 code"]
    world.step.after_child({"taught": {}})
    assert len(world.told) == 1


def test_inline_when_asked_or_without_state(world, monkeypatch):
    """Intention: the switch and a stand-in keep the old way."""
    monkeypatch.setenv("WARP3_TEACH_EYE_INLINE", "1")
    assert world.step.child() is None
    monkeypatch.delenv("WARP3_TEACH_EYE_INLINE")
    world.shared.state = None
    assert world.step.child() is None
