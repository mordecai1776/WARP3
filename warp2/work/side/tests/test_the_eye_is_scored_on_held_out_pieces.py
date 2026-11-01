# WARP2/warp2/work/side/tests/test_the_eye_is_scored_on_held_out_pieces.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/tests/test_the_eye_is_scored_on_held_out_pieces.py
#  Used by   : pytest.
#  Uses      : warp2/work/side/eye.py (EyeStep progress, level, _held_out,
#              _raw_seconds).
#  Description:
#    The Eye step's score is the slope of its held-out right share across
#    turns; its level is that share; the old within-turn rise is kept beside
#    it; the raw concept gets its part of the turn by measured pace.
#  User intention (Andrew, 2026-11-01): "If there is no improvement from
#    training there is a problem. It means we need better training."
# ============================================================================
from __future__ import annotations

import json
from types import SimpleNamespace

from warp2.work.side.eye import EyeStep


def _step(tmp_path):
    step = object.__new__(EyeStep)
    step.shared = SimpleNamespace(state=tmp_path)
    return step


def _row(cls, before, after, watched=8, part="math"):
    return {"part": part, "class": cls, "watched": watched, "right_before": 0.5, "right_after": 0.75,
            "watched_right_before": before, "watched_right_after": after}


def test_the_first_reading_is_against_before_training_and_the_next_against_the_last(tmp_path):
    """Intention: first turn 0.5 -> 0.75 is a slope of 0.25; next turn at 0.625 is -0.125 (forgetting counts)."""
    step = _step(tmp_path)
    first = step._held_out([_row("right", 0.5, 0.75), {"part": "everything: web", "master taught": 3, "of": 9}])
    assert first["right"] == 0.75 and first["slope"] == 0.25 and first["concepts"] == 1
    assert step.progress({"held_out": first, "parts": [_row("right", 0.5, 0.75)]}) == 0.25
    assert step.level({"held_out": first}) == 0.75
    kept = json.loads((tmp_path / "models" / "eye" / "held_out.json").read_text(encoding="utf-8"))
    assert kept["math: right"]["right"] == 0.75
    second = step._held_out([_row("right", 0.75, 0.625)])
    assert second["slope"] == -0.125
    assert step.progress({"held_out": second}) == 0.0


def test_with_nothing_held_out_read_the_old_rise_is_the_score(tmp_path):
    """Intention: no watched rows is no held-out reading; the within-turn rise still measures the turn."""
    step = _step(tmp_path)
    rows = [_row("right", None, None, watched=0)]
    assert step._held_out(rows) is None
    assert step.progress({"held_out": None, "parts": rows}) == 0.25
    assert step.level({"held_out": None}) is None


def test_the_raw_concept_gets_its_part_by_pace(tmp_path):
    """Intention: a raw picture measured at 100 s against parts claiming 300 s gets a quarter of the turn."""
    step = _step(tmp_path)
    warp = SimpleNamespace(claims=lambda: {"math": 100.0, "everything: web": 200.0})
    assert abs(step._raw_seconds(warp, 400.0) - 400.0 / 3.0) < 1e-6  # unmeasured: the others' mean (150 of 450)
    step._raw_measured(100.0, {"goal_before": 0.5, "goal_after": 0.4})
    assert abs(step._raw_seconds(warp, 400.0) - 100.0) < 1e-6
