# WARP3/projects/single_point_of_truth/tests/test_flat_because_sure_is_told_from_flat_because_empty.py
#
# ============================================================================
#  Pathway   : WARP3/projects/single_point_of_truth/tests/test_flat_because_sure_is_told_from_flat_because_empty.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : spot/flat_kind.py (kind, steadiness, page).
#  Description:
#    A row of exactly the scores a network of noughts gives is empty; a row that finds every taught and new picture
#    and scores void and unseen figures below nought is sure; a run whose last step moved least is steady.
#  User intention (Andrew, 2026-12-08 22:35): "Going flat means all of the uncertainty in the equation has been ruled
#    out."
# ============================================================================
from __future__ import annotations

from spot.flat_kind import kind, page, steadiness


def _row(depth, finds, held, void, alarm, label=0.5):
    """Intention: one row of the pictures ladder."""
    return {"truth": "cube", "pictures": 2, "n_nodes": 3, "weight_decay": 0.1, "seed_index": 0, "depth": depth,
            "taught_finds": finds, "held_finds": held, "taught_label": label, "held_label": label, "void": void,
            "alarm_figure": alarm, "alarm_surface": alarm}


def test_empty_sure_and_moving_are_told_apart():
    """Intention: noughts everywhere is empty; perfect finding with void and alarms below nought is sure."""
    assert kind(_row(10, 0.5, 0.5, 0.0, 0.0, label=0.0)) == "empty"
    assert kind(_row(10, 1.0, 1.0, -0.7, -0.6)) == "sure"
    assert kind(_row(10, 1.0, 0.44, -0.7, -0.6)) == "moving"


def test_a_run_is_steady_when_its_last_step_moved_least():
    """Intention: the run's own steps decide."""
    rows = [_row(10, 0.6, 0.5, -0.1, 0.1), _row(20, 0.9, 0.8, -0.5, -0.2), _row(40, 0.95, 0.9, -0.6, -0.3),
            _row(80, 0.95, 0.9, -0.61, -0.3)]
    assert steadiness(rows) == "steady"
    jumped = [_row(10, 0.6, 0.5, -0.1, 0.1), _row(20, 0.61, 0.5, -0.1, 0.1), _row(40, 0.95, 0.9, -0.6, -0.3)]
    assert steadiness(jumped) == "still moving" and steadiness(rows[:2]) == "too few rows"
    assert "| cube | 2 | 3 | 0.1 | 0 | 80 | moving | steady | - | - |" in page(rows)
