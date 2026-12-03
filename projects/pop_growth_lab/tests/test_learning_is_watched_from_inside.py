# WARP3/projects/pop_growth_lab/tests/test_learning_is_watched_from_inside.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/tests/test_learning_is_watched_from_inside.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : pop_growth_lab/lab (study, study_run, shapes, path_run).
#  Description:
#    A network is watched while it learns: each reading says how compressed the task is in it, what formation it
#    has and what is happening inside; the steps are sized against the usual step, jumpiness tells smooth from one
#    big step, and the biggest steps say what changed alongside them.
#  User intention (Andrew, 2026-11-27 18:12): "start looking for learning patterns and jumps in compression and
#    both of their associations with formations connections and node count".
# ============================================================================
"""Readings while learning, and what the jumps came with."""
from __future__ import annotations

import pytest

torch = pytest.importorskip("torch")

from pop_growth_lab.lab.study import biggest_steps, goes_with, jumpiness, spread_count, steps_of, times_usual


def test_smooth_and_one_big_step_are_told_apart():
    smooth, one_jump = [0.1] * 10, [0.0] * 9 + [1.0]
    assert abs(jumpiness(smooth) - 0.1) < 1e-12 and jumpiness(one_jump) == 1.0 and jumpiness([0.0, 0.0]) == 0.0
    sized = times_usual([0.1, 0.1, 0.1, 0.8])
    assert abs(sized[3] - 8.0) < 1e-9 and sized[0] < 1.0
    assert spread_count(torch.tensor([1.0, 0.0, 0.0])) == 1.0 and abs(spread_count(torch.tensor([1.0, 1.0, 1.0, 1.0])) - 4.0) < 1e-9


def _reading(batches, bits, nodes, turned):
    return {"batches": batches, "right": 1.0 - bits, "bits": bits, "bits_saved": 1 - bits, "bits_per_weight": (1 - bits) / (10 * nodes),
            "nodes": nodes, "shape": [nodes], "connections": 0, "weights": 10 * nodes, "carriers": float(nodes), "directions": float(nodes),
            "node_share": {"L0_N0": 1.0}, "node_turned": {"L0_N0": turned}}


def test_the_biggest_step_says_what_changed_beside_it_and_ties_are_counted():
    readings = [_reading(0, 0.90, 1, 0.0), _reading(10, 0.89, 1, 0.001), _reading(20, 0.88, 1, 0.001),
                _reading(30, 0.50, 2, 0.4), _reading(40, 0.49, 2, 0.001)]
    top = biggest_steps(readings, "bits", most=1)[0]
    assert top["at_batches"] == 30 and top["beside"]["nodes"] == 1 and top["turned_most"] == "L0_N0" and top["turned"] == 0.4
    assert top["times_usual"] > 30 and top["shape"] == [[1], [2]]
    tie = goes_with([readings])
    assert tie["nodes"] > 0.99 and tie["turned"] > 0.99 and tie["connections"] == 0.0     # the jump came with a node and a turn
    assert len(steps_of(readings, "bits")) == 4


def test_a_real_network_is_watched_and_its_readings_hold_together():
    from pop_growth_lab.lab.path_run import task_named
    from pop_growth_lab.lab.shapes import build
    from pop_growth_lab.lab.study import watched
    task = task_named("2_corner")
    net, number = build(task, 1, (2, 1), device="cpu")
    readings = watched(net, task, 1, number, 3, 4)
    assert len(readings) == 4 and [r["batches"] for r in readings] == [number, number + 4, number + 8, number + 12]
    last = readings[-1]
    assert last["nodes"] == 3 and last["shape"] == [2, 1] and last["connections"] == 2 and last["weights"] > 0
    assert 0.0 <= last["right"] <= 1.0 and abs(last["bits_saved"] - (1.0 - last["bits"])) < 1e-9          # two answers: one bit at chance
    assert abs(sum(last["node_share"].values()) - 1.0) < 1e-6 and 1.0 <= last["carriers"] <= 3.0 + 1e-9
    assert set(last["node_turned"]) == set(last["node_share"]) and all(t is not None and t >= 0 for t in last["node_turned"].values())
    assert all(t is None for t in readings[0]["node_turned"].values())                                   # nothing to turn from at the first


def test_every_kind_of_the_study_runs_and_is_said():
    from pop_growth_lab.lab import study_run
    said = []
    rows = study_run.main(20.0, 1, tasks=("2_corner",), say=said.append)
    assert {row["kind"] for row in rows} == set(study_run.KINDS), said
    assert all(len(row["readings"]) == study_run.READINGS + 1 for row in rows)
    assert any("jumpiness of bits" in line for line in said) and any("goes with" in line for line in said)


def test_the_settings_are_in_every_reading_and_a_change_part_way_shows_in_them():
    from pop_growth_lab.lab import study_run
    from pop_growth_lab.lab.path_run import task_named
    from pop_growth_lab.lab.stuck import ROWS
    from pop_growth_lab.lab.study import around
    assert {"usual", "speed_half", "speed_twice", "speed_half_midway", "speed_twice_midway", "no_shrink", "rows_quarter",
            "rows_four_times"} == set(study_run.SETTINGS)
    task = task_named("2_corner")
    usual = study_run.one_run(task, 1, "two_and_one", 4.0, "usual")
    first = usual["readings"][0]
    assert first["speed"] > 0 and 0.0 < first["gates_open"] <= 1.0 and 0.0 < first["wires_open"] <= 1.0 and "shrink" in first
    assert usual["changed_at"] is None and usual["readings"][-1]["rows_seen"] == usual["readings"][-1]["batches"] * ROWS
    assert usual["stretch"] is None and usual["readings"][-1]["batches"] > usual["readings"][0]["batches"]     # ended by time, and taught
    midway = study_run.one_run(task, 1, "two_and_one", 4.0, "speed_twice_midway")
    at = midway["changed_at"]
    assert at == study_run.READINGS // 2
    assert abs(midway["readings"][at + 1]["speed"] - 2 * midway["readings"][at]["speed"]) < 1e-12        # the readings show the change
    assert midway["readings"][at]["speed"] == first["speed"] and len(around(midway["readings"], at)) == 2
    assert any("the setting was changed at reading" in line for line in study_run.said_of(midway))
    from_start = study_run.one_run(task, 1, "one_node", 3.0, "speed_half")
    assert abs(from_start["readings"][0]["speed"] - first["speed"] / 2) < 1e-12
    off = study_run.one_run(task, 1, "one_node", 3.0, "no_shrink")
    assert off["readings"][-1]["shrink"] == 0.0
    few = study_run.one_run(task, 1, "one_node", 3.0, "rows_quarter")
    assert few["readings"][-1]["rows_seen"] < few["readings"][-1]["batches"] * ROWS
    said = study_run.by_setting([usual, midway, from_start])
    assert "speed_twice_midway" in said and "rows at biggest step" in said


def test_a_stretch_ends_at_its_time_when_the_network_has_grown_slow():
    from pop_growth_lab.lab.path_run import task_named
    from pop_growth_lab.lab.shapes import build
    from pop_growth_lab.lab.study import watched
    task = task_named("2_corner")
    net, number = build(task, 1, (1,), device="cpu")
    readings = watched(net, task, 1, number, 2, 10_000, slice_seconds=0.2)       # a stretch far too long for its time
    assert len(readings) == 3 and readings[-1]["batches"] - number < 20_000       # each ended at its time, not its count
    assert readings[1]["batches"] > number and readings[-1]["rows_seen"] == readings[-1]["batches"] * 256


def test_a_run_takes_the_time_it_was_given_even_when_its_first_batch_is_slow():
    import time
    from pop_growth_lab.lab import study_run
    from pop_growth_lab.lab.path_run import task_named

    class SlowStart:
        """Stands in for a concept task: its first batch takes long (its pieces are made then)."""
        def __init__(self, task):
            self.task, self.name, self.width, self.classes, self.asked = task, task.name, task.width, task.classes, 0
        def batch(self, rows, seed):
            self.asked += 1
            if self.asked == 1:
                time.sleep(1.5)
            return self.task.batch(rows, seed)
    began = time.monotonic()
    row = study_run.one_run(SlowStart(task_named("2_corner")), 1, "one_node", 6.0)
    took = time.monotonic() - began
    assert 5.0 < took < 14.0 and row["readings"][-1]["batches"] > 2 * study_run.READINGS
    with pytest.raises(ValueError):
        from pop_growth_lab.lab.study import watched
        watched(None, None, 1, 0, 1, None)

