# WARP3/projects/single_point_of_truth/tests/test_false_alarms_are_grouped_broken_down_and_ordered.py
#
# ============================================================================
#  Pathway   : WARP3/projects/single_point_of_truth/tests/test_false_alarms_are_grouped_broken_down_and_ordered.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : spot/alarm_order.py (AlarmOrder, Parts, _hull_corners); spot/solids.py.
#  Description:
#    Figures whose alarms rise and fall together are one group; each figure's make-up is measured from its geometry
#    (the cube's outline has 6 corners, as the hexagon's does); the group that fires at the fewest pictures comes
#    first; and what a firing figure shares with the taught one is named as a candidate concept of it.
#  User intention (Andrew, 2026-12-07 01:20): "It can be classified, it can be broken down, it can be synthesized
#    ... we need to break things down and get things in order."
# ============================================================================
from __future__ import annotations

import numpy as np

from spot.alarm_order import AlarmOrder, Parts, _hull_corners


def _rows():
    """Intention: a cube network's rows - the hexagon and the circle rise together from 2 pictures, the triangle and
    the square fall together and never fire."""
    rows = []
    for pictures, depth, up in ((2, 10, -0.5), (2, 20, 0.3), (4, 10, 0.6), (8, 10, 0.2), (8, 20, 0.9)):
        rows.append({"truth": "cube", "pictures": pictures, "depth": depth,
                     "alarm_by_figure": {"polygon6": up, "circle": up - 0.05, "triangle": -0.2 - up / 4,
                                         "polygon4": -0.25 - up / 4}})
    return rows


def test_an_outline_is_counted_by_its_corners():
    """Intention: a square seen flat has 4 outline corners; points along one edge add none."""
    assert _hull_corners(np.array([[0, 0], [1, 0], [1, 1], [0, 1], [0.5, 0]])) == 4
    assert Parts("cube", 120).values["outline"] == 6 and Parts("polygon6", 4).values["outline"] == 6


def test_alarms_are_grouped_ordered_and_named():
    """Intention: two groups; the firing one first, at 2 pictures; the hexagon's shared outline is a concept."""
    reading = AlarmOrder(_rows(), turns=120)
    groups = sorted(sorted(g) for g in reading.groups)
    assert groups == [["circle", "polygon6"], ["polygon4", "triangle"]]
    ordered = reading.ordered()
    assert sorted(ordered[0]["members"]) == ["circle", "polygon6"] and ordered[0]["first_pictures"] == 2
    assert ordered[-1]["first_pictures"] is None
    assert ordered[0]["each_shares"]["polygon6"]["outline"] == 6
    names = [c["concept"] for c in reading.concepts(ordered)]
    assert "cube: outline 6" in names
    assert "| 1 | circle, polygon6 | 2 |" in reading.page()
