# WARP3/warp2/work/tests/test_paused_training_is_not_planned.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/tests/test_paused_training_is_not_planned.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/loop.py (Loop._training_turn), warp2/train/focus.py.
#  Description:
#    While Andrew's focus file pauses text-model training, the loop's training
#    turn does not plan a round (the harvest gate's read of the whole KG took
#    about 200 seconds between side steps); with the pause lifted, the turn
#    runs as before. BUILD_LOG 2627.
#  User intention (Andrew): text-model training is paused for the Eye's work;
#    nothing thrown away - the pause is lifted in the focus file.
# ============================================================================
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from warp2.work.loop import Loop


class Planned(Exception):
    """Intention: raised the moment the turn starts planning, so the test sees whether it did."""


class Cadence:
    """Intention: the smallest cadence the turn talks to."""

    def says(self, name):
        """Intention: a cadence reading."""
        return {"name": name}


def _focus(tmp_path, paused: bool):
    """Intention: a state folder whose focus file pauses (or does not pause) text-model training."""
    (tmp_path / "control").mkdir()
    (tmp_path / "control" / "training_focus.json").write_text(
        json.dumps({"pause_external_training": paused, "pause_specialization": paused}), encoding="utf-8")
    return tmp_path


def _planning():
    """Intention: a training runner whose plan says it was asked for."""
    def plan(*_a, **_k):
        raise Planned()
    return SimpleNamespace(plan_training=plan)


def _sore():
    """Intention: the first thing the unpaused turn does - also counts as planning."""
    raise Planned()


def test_paused_training_is_not_planned(tmp_path):
    """Intention: paused - no plan, and the report says why."""
    me = SimpleNamespace(state=_focus(tmp_path, True), sore_point=_sore)
    result = {}
    Loop._training_turn(me, result, _planning(), None, Cadence())
    assert result["training"]["paused"] is True
    assert result["training"]["execution_ready"] is False
    assert result["cadence"]["train"] == {"name": "train"}


def test_unpaused_training_is_planned(tmp_path):
    """Intention: lifted - the turn plans as it always did."""
    me = SimpleNamespace(state=_focus(tmp_path, False), sore_point=_sore)
    with pytest.raises(Planned):
        Loop._training_turn(me, {}, _planning(), None, Cadence())
