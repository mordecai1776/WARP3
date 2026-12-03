# WARP3/warp2/work/side/tests/test_the_eye_turn_runs_in_a_child.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_the_eye_turn_runs_in_a_child.py
#  Used by   : pytest.
#  Uses      : warp2/work/side/eye.py (EyeStep.child, after_child, _earned),
#              warp2/work/side/picture_child.py (EyeInChild).
#  Description:
#    The Eye's training turn hands back a body that crosses into a child
#    process with the seconds the runner measured; a stand-in with no state,
#    or WARP3_EYE_INLINE=1, runs it in the runner. A turn in the child leaves
#    asking and naming to the runner, which does them after the child, says
#    the turn, and resets its own clock.
#  User intention (Andrew, 2026-11-01): "if you see a problem fix a problem" -
#    run in the runner, one train_eye turn took it from 3.0 to 16.4 GB private
#    and it kept it.
# ============================================================================
from __future__ import annotations

import pickle
import sys
import time
import types
from types import SimpleNamespace

from warp2.work.side.eye import EyeStep

_DEFAULT = object()


def _step(tmp_path, share=0.5, state=_DEFAULT):
    resolved = "state" if state is _DEFAULT else state
    step = object.__new__(EyeStep)
    step.shared = SimpleNamespace(root=tmp_path, state=(tmp_path / resolved) if resolved else None, loop=None)
    step.share = share
    step._since = time.monotonic() - 100.0
    return step


def test_the_eye_turn_is_a_child_body_with_the_runners_seconds(tmp_path, monkeypatch):
    """Intention: only paths and the seconds cross over, and they are what the runner earned for the turn."""
    from warp2.work.side.picture_child import EyeInChild
    monkeypatch.delenv("WARP3_EYE_INLINE", raising=False)
    step = _step(tmp_path)
    body = step.child()
    assert isinstance(body, EyeInChild)
    assert abs(body.seconds - step._earned()) < 1.0 and body.seconds > 0
    back = pickle.loads(pickle.dumps(body))
    assert back.state == str(tmp_path / "state") and back.seconds == body.seconds


def test_the_child_spends_the_seconds_it_was_given(tmp_path):
    """Intention: in the child the step's own clock (just made) is not the measure; the runner's seconds are."""
    step = _step(tmp_path)
    step._since = time.monotonic()
    step.given = 123.0
    assert step._earned() == 123.0


def test_inline_when_asked_or_with_no_state(tmp_path, monkeypatch):
    """Intention: the switch and a stand-in keep the old inline run."""
    monkeypatch.setenv("WARP3_EYE_INLINE", "1")
    assert _step(tmp_path).child() is None
    monkeypatch.delenv("WARP3_EYE_INLINE", raising=False)
    assert _step(tmp_path, state=None).child() is None


def test_after_the_child_the_runner_asks_names_saves_and_says(tmp_path, monkeypatch):
    """Intention: the runner's copy dropped unsaved, then the asking, a save and the line; its clock reset."""
    calls = []
    import warp2.work.side.asked_child as asked_child
    monkeypatch.setattr(asked_child, "put_down_picture_work", lambda save=True: calls.append(("put_down", save)))
    warp = SimpleNamespace(eye="the eye", save=lambda *a, **k: calls.append(("save",)))
    fake = types.ModuleType("projects.behemoth_eye.eye.warp_eye")
    fake.WarpEye = SimpleNamespace(for_state=lambda state: warp)
    monkeypatch.setitem(sys.modules, "projects.behemoth_eye.eye.warp_eye", fake)
    step = _step(tmp_path)
    step._ask = lambda w, eye, said: (calls.append(("ask", eye)), said.update(needs={"asked": 1, "made": []}))
    step._say = lambda said: calls.append(("say", said["needs"]["asked"]))
    before = step._since
    step.after_child({"in_child": True, "parts": [], "growth": []})
    assert calls == [("put_down", False), ("ask", "the eye"), ("save",), ("say", 1)]
    assert step._since > before


def test_a_failed_child_only_drops_and_resets(tmp_path, monkeypatch):
    """Intention: with no turn back (the child raised) nothing is asked or said, and the clock still resets."""
    calls = []
    import warp2.work.side.asked_child as asked_child
    monkeypatch.setattr(asked_child, "put_down_picture_work", lambda save=True: calls.append(("put_down", save)))
    step = _step(tmp_path)
    step._ask = lambda *a: calls.append(("ask",))
    before = step._since
    step.after_child(None)
    assert calls == [("put_down", False)] and step._since > before
