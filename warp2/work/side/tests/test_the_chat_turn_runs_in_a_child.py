# WARP2/warp2/work/side/tests/test_the_chat_turn_runs_in_a_child.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/tests/test_the_chat_turn_runs_in_a_child.py
#  Used by   : pytest (RUN_TESTS.bat, CHECK_FIXES.bat).
#  Uses      : warp2/work/side/chat.py (ChatStep), warp2/work/side/chat_child.py
#              (ChatInChild, ChildFleet, QuietTagnet), warp2/models/roster.py
#              (read as text: with_worker).
#  Description:
#    The chat's learning turn runs in a child (BUILD_LOG 1078): the step hands
#    back a child body with the seconds it earned, unless WARP2_CHAT_INLINE=1
#    or it has no state; in the child the turn uses the runner's seconds; the
#    child's fleet is built by the roster with no coding worker and through a
#    tag network that keeps nothing.
#  User intention (Andrew, 2026-11-02): "do the fix" — train_chat out of the runner.
# ============================================================================
"""Tests that the chat's learning turn is run in a child process, on the runner's seconds, with the same models."""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from warp2.work.side.chat import ChatStep
from warp2.work.side.chat_child import ChatInChild, ChildFleet, QuietTagnet


def _shared(tmp_path):
    """Intention: a stand-in shared with a root and a state."""
    return SimpleNamespace(root=tmp_path, state=tmp_path / "state", loop=None, tell=lambda *a, **k: None)


def test_the_step_hands_back_a_child_body_with_its_seconds(tmp_path, monkeypatch):
    """Intention: a child body carrying root, state and the earned seconds; inline when asked, or with no state."""
    monkeypatch.delenv("WARP2_CHAT_INLINE", raising=False)
    step = ChatStep(_shared(tmp_path))
    monkeypatch.setattr(step, "_earned", lambda: 123.0)
    body = step.child()
    assert isinstance(body, ChatInChild)
    assert (body.root, body.state, body.seconds) == (str(tmp_path), str(tmp_path / "state"), 123.0)
    monkeypatch.setenv("WARP2_CHAT_INLINE", "1")
    assert step.child() is None
    monkeypatch.delenv("WARP2_CHAT_INLINE")
    assert ChatStep(SimpleNamespace(state=None)).child() is None


def test_in_the_child_the_turn_is_the_runners_seconds(tmp_path):
    """Intention: a given turn is used as it is, never the time since the step was made."""
    step = ChatStep(_shared(tmp_path))
    step.given = 42.5
    assert step._earned() == 42.5


def test_the_childs_fleet_has_no_worker_and_writes_nothing():
    """Intention: the roster is asked for models only, through a tag network that keeps nothing."""
    asked = {}

    def assemble(root, tagnet, state=None, with_worker=True):
        asked.update(root=root, state=state, with_worker=with_worker, tagnet=tagnet)
        tagnet.register("m")
        assert tagnet.store.assert_fact("config:m", "has", attr="is", value="model") == ""
        return {"fleet": "the fleet", "worker": None}

    assert ChildFleet.build("R", "S", assemble=assemble) == "the fleet"
    assert asked["with_worker"] is False and asked["state"] == "S" and isinstance(asked["tagnet"], QuietTagnet)


def test_the_roster_can_skip_the_worker():
    """Intention: assemble takes with_worker, and builds no worker without it."""
    text = (Path(__file__).resolve().parents[3] / "models" / "roster.py").read_text(encoding="utf-8")
    assert "state=None, entries=None, with_worker=True):" in text
    assert "worker = Worker(fleet, gate=gate) if with_worker and fleet.names() else None" in text
