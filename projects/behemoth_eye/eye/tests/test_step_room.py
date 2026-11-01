# WARP2/projects/behemoth_eye/eye/tests/test_step_room.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/tests/test_step_room.py
#  Used by   : pytest.
#  Uses      : eye/step_room.py, eye/painter.py.
#  Description:
#    A step's room follows the free memory and the measured cost of a row;
#    the painter, short of room, cuts its pictures into groups and its steps
#    into smaller steps and still teaches every row.
#  User intention (Andrew, 2026-10-03): "ok how is it now" — the runner had
#    gone to 23 GB teaching 226 pictures at once.
# ============================================================================
from __future__ import annotations

import numpy as np
import torch


def test_room_is_the_share_of_free_memory_over_a_rows_cost(monkeypatch):
    from behemoth_eye.eye import step_room
    monkeypatch.setattr(step_room, "free_on", lambda device: 1000)
    room = step_room.StepRoom()
    assert room.rows(torch.device("cpu"), 10) == 50
    room.cost = 100.0
    assert room.rows(torch.device("cpu"), 10) == 5
    monkeypatch.setattr(step_room, "free_on", lambda device: 10)
    assert room.rows(torch.device("cpu"), 10) == 1  # never under one


def test_on_the_processor_a_step_runs_as_it_is():
    from behemoth_eye.eye.step_room import StepRoom
    room = StepRoom()
    assert room.measured(torch.device("cpu"), 5, lambda: {"done": 1}) == {"done": 1} and room.cost == 0.0


def test_first_gpu_step_measures_training_memory_before_admitting_a_batch(monkeypatch):
    """Input bytes alone can admit a batch whose activations exhaust the GPU."""
    from behemoth_eye.eye import step_room
    monkeypatch.setattr(step_room, "free_on", lambda device: 10000)
    monkeypatch.setattr(torch.cuda, "is_available", lambda: True)
    monkeypatch.setattr(torch.cuda, "reset_peak_memory_stats", lambda device: None)
    monkeypatch.setattr(torch.cuda, "memory_allocated", lambda device: 1000)
    monkeypatch.setattr(torch.cuda, "max_memory_allocated", lambda device: 2000)
    room = step_room.StepRoom()
    device = torch.device("cuda")
    assert room.rows(device, 10) == 1
    assert room.measured(device, 1, lambda: "trained") == "trained"
    assert room.rows(device, 10) == 5


def test_picture_groups_use_the_training_device_memory(monkeypatch):
    """A GPU painter must group by GPU room, not the host's larger RAM room."""
    from behemoth_eye.eye import painter as painter_module, step_room
    from behemoth_eye.eye.painter import Painter

    p = Painter(3, "cpu", plain=True)
    seen = []
    real = p.pair.learn_values
    monkeypatch.setattr(p.pair, "learn_values",
                        lambda rows, wanted, rate, **more:
                        (seen.append(rows.shape[0]), real(rows, wanted, rate, **more))[1])
    monkeypatch.setattr(step_room, "free_on", lambda device: 200)
    monkeypatch.setattr(step_room, "machine_free", lambda: 10_000)
    pictures = [{"subject": "red", "picture": np.random.rand(3, 8, 8), "passes": 1}
                for _ in range(3)]
    p.learn_many(pictures)
    assert seen and max(seen) <= 1


def test_the_painter_short_of_room_cuts_its_steps_and_groups_and_teaches_every_row(monkeypatch):
    from behemoth_eye.eye import painter as painter_module, step_room
    from behemoth_eye.eye.painter import Painter, looks_by_level
    p = Painter(3, "cpu", plain=True)
    taught = []
    real = p.pair.learn_values
    monkeypatch.setattr(p.pair, "learn_values", lambda rows, wanted, rate, **more: (taught.append(rows.shape[0]), real(rows, wanted, rate, **more))[1])
    pictures = [{"subject": "red", "picture": np.random.rand(3, 8, 8), "passes": 1} for _ in range(3)]
    whole = p.learn_many(pictures)
    every = sum(taught)
    taught.clear()
    monkeypatch.setattr(step_room.StepRoom, "rows", lambda self, device, row_bytes: 7)
    monkeypatch.setattr(step_room, "machine_free", lambda: 1)  # one picture a group
    cut = p.learn_many(pictures)
    assert sum(taught) == every and max(taught) <= 7 and cut["steps"] > whole["steps"]
    assert cut["pictures"] == 3 and whole["steps"] == len(looks_by_level((8, 8)))


def test_the_fixed_part_of_a_step_is_not_charged_to_its_rows():
    """Intention (2026-10-04, review): bytes = fixed + cost x rows, fitted over the steps measured."""
    from behemoth_eye.eye.step_room import StepRoom
    room = StepRoom()
    room._fit(10, 5000.0 + 20 * 10)
    assert room.cost == 520.0 and room.fixed == 0.0  # one size seen: the plain share
    for count in (100, 1000, 50):
        room._fit(count, 5000.0 + 20 * count)
    assert abs(room.cost - 20.0) < 1e-9 and abs(room.fixed - 5000.0) < 1e-6


def test_each_picture_keeps_its_own_weight_and_the_probe_one_pictures_rows(monkeypatch):
    """Intention (2026-10-04, review): rows carry their picture's rate; the probe keeps one picture's rows of a level."""
    from behemoth_eye.eye.painter import Painter
    p = Painter(3, "cpu", plain=True)
    seen = []
    real = p.pair.learn_values

    def watch(rows, wanted, rate, weights=None, keep=0, **more):
        seen.append((rows.shape[0], float(rate), weights.clone(), keep))
        assert more["value_shape"] == (3, 8, 8)
        return real(rows, wanted, rate, weights=weights, keep=keep, **more)
    monkeypatch.setattr(p.pair, "learn_values", watch)
    pics = [{"subject": "a", "picture": np.random.rand(3, 8, 8), "passes": 1, "rate": 3.0},
            {"subject": "b", "picture": np.random.rand(3, 8, 8), "passes": 1, "rate": 1.0}]
    p.learn_many(pics)
    rows, rate, weights, keep = seen[-1]
    assert rate == 2.0 and keep == rows // 2
    assert sorted(set(weights.tolist())) == [1.0, 3.0]
