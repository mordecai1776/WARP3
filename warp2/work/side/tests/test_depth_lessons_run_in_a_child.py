# WARP3/warp2/work/side/tests/test_depth_lessons_run_in_a_child.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_depth_lessons_run_in_a_child.py
#  Used by   : pytest.
#  Uses      : warp2/work/side/depth_lessons.py (DepthLessonsStep.child),
#              warp2/work/side/picture_child.py (DepthInChild).
#  Description:
#    The depth lessons hand back a body that crosses into a child process, with
#    the turn's time; a stand-in with no state, or WARP3_DEPTH_INLINE=1, runs
#    them in the runner.
#  User intention (Andrew, 2026-11-01): "if you see a problem fix it" — the
#    runner grew 1.7 -> 6.1 GB in one learn_depth turn and kept it.
# ============================================================================
from __future__ import annotations

import pickle
from types import SimpleNamespace

from warp2.work.side.depth_lessons import DepthLessonsStep


def _step(tmp_path, share=0.5):
    step = object.__new__(DepthLessonsStep)
    step.shared = SimpleNamespace(root=tmp_path, state=tmp_path / "state")
    step.share = share
    return step


def test_the_depth_turn_is_a_child_body_with_its_time(tmp_path, monkeypatch):
    """Intention: only paths and the time cross over, and the time is the one the runner would have clocked."""
    from warp2.work.side.picture_child import DepthInChild
    from warp2.work.side.true_image_lessons import UNTRAINED_TURN_SECONDS
    monkeypatch.delenv("WARP3_DEPTH_INLINE", raising=False)
    body = _step(tmp_path).child()
    assert isinstance(body, DepthInChild)
    assert body.seconds == float(UNTRAINED_TURN_SECONDS) * 0.5
    back = pickle.loads(pickle.dumps(body))
    assert back.state == str(tmp_path / "state")


def test_inline_when_asked_or_with_no_state(tmp_path, monkeypatch):
    """Intention: the switch and a stand-in keep the old inline run."""
    monkeypatch.setenv("WARP3_DEPTH_INLINE", "1")
    assert _step(tmp_path).child() is None
    monkeypatch.delenv("WARP3_DEPTH_INLINE", raising=False)
    step = _step(tmp_path)
    step.shared = SimpleNamespace(root=tmp_path, state=None)
    assert step.child() is None
