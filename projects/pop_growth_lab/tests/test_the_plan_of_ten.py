# WARP3/projects/pop_growth_lab/tests/test_the_plan_of_ten.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/tests/test_the_plan_of_ten.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : pop_growth_lab/lab (moves, paths, shapes, shaped_reading, eye_rungs, ladder_run, summary, rules).
#  Description:
#    The ten things planned 2026-11-27 15:57, each checked on the Eye's own network or on made-up lines: several
#    nodes at once, grow then tidy, a node folded into all its neighbours, a fresh start at the found shape, rungs
#    of real rows, more seeds where it is too close to call, readings that follow the shape, batches as a cost,
#    teaching speed as a move, one table at the end.
#  User intention (Andrew, 2026-11-27 15:57): "make a plan to get it all in then start to do so".
# ============================================================================
"""Each part of the plan does what it says."""
from __future__ import annotations

import json

import pytest

torch = pytest.importorskip("torch")

from pop_growth_lab.lab.measure import unseen
from pop_growth_lab.lab.moves import every_move
from pop_growth_lab.lab.path_run import task_named
from pop_growth_lab.lab.paths import State, better, hold, step_from
from pop_growth_lab.lab.stuck import Stuck


def _start(name: str = "3_band"):
    task = task_named(name)
    stuck = Stuck(task, 1, 10.0, device="cpu", one_node=True)
    net = stuck.again()
    hold(net)
    seen = unseen(net, task, 1)
    return task, State(net, [], seen["right"], seen["loss"], stuck.batches)


def test_the_new_moves_are_among_the_moves():
    assert {"grow_every_direction:heard_where_it_pulls", "grow_every_direction:as_now_where_it_picks", "tidy",
            "drop:folded_into_all", "speed:twice", "speed:half"} <= set(every_move())


def test_several_nodes_go_in_at_once_and_the_batches_between_are_counted():
    from pop_growth_lab.lab.moves import directions_in_the_pull
    from pop_growth_lab.lab.ways import every_way
    task, start = _start()
    wanted = directions_in_the_pull(start.again(), every_way()["heard_where_it_pulls"])
    assert wanted >= 1
    name = "grow_every_direction:heard_where_it_pulls"
    got = step_from(start, name, every_move()[name], task, 1, 4)
    assert got is not None and 1 <= got.nodes - start.nodes <= wanted
    assert got.taught == start.taught + 4 + max(0, got.nodes - start.nodes - 1)          # one batch between two nodes
    assert sum(got.shape) == got.nodes and got.said()["shape"] == list(got.shape)


def test_a_node_folded_into_all_its_neighbours_leaves_the_answer_as_it_was_where_the_fit_is_exact():
    from pop_growth_lab.lab.grow import grow
    from pop_growth_lab.lab.moves import fold_into_all
    from pop_growth_lab.lab.shapes import MadeAt
    from behemoth_eye.pairs.node_reading import active
    task, start = _start()
    net = start.again()
    assert grow(net, MadeAt(0, torch.Generator().manual_seed(5)), judged=False).get("grown")   # a second node beside the first
    there = active(net.model, 0)
    assert len(there) >= 2
    keep, gone = there[0], there[1]
    with torch.no_grad():                                   # the second node made an exact copy of the first, halved
        net.model.level_zero.weight[gone] = net.model.level_zero.weight[keep]
        net.model.level_zero.bias[gone] = net.model.level_zero.bias[keep]
        net.model.node_gates[0][gone] = net.model.node_gates[0][keep]
    inputs = net.probe.batches()[0][0]
    before = net.logits(inputs).detach().clone()
    assert fold_into_all(net, 0, gone)
    assert float(net.model.classifier.weight[:, int(net.model.node_bank_size) * 0 + gone].abs().sum()) == 0.0
    assert torch.allclose(net.logits(inputs).detach(), before, atol=1e-4)
    assert every_move()["drop:folded_into_all"](start.again()) is False          # one node: nothing to fold into


def test_tidy_and_the_rule_that_grows_then_tidies():
    from pop_growth_lab.lab.rules import every_rule
    task, start = _start()
    assert "grow_then_tidy" in every_rule()
    assert every_move()["tidy"](start.again()) is False                           # one node is never taken out


def test_teaching_speed_is_a_move_and_comes_back_with_the_state():
    task, start = _start()
    usual = [g["lr"] for g in start.again().optimizer.param_groups]
    got = step_from(start, "speed:twice", every_move()["speed:twice"], task, 1, 2)
    assert got is not None and got.speed == 2.0 and got.nodes == start.nodes
    again = got.again()
    assert [g["lr"] for g in again.optimizer.param_groups] == [2 * lr for lr in usual]
    slower = step_from(got, "speed:half", every_move()["speed:half"], task, 1, 2)
    assert slower.speed == 1.0 and [g["lr"] for g in slower.again().optimizer.param_groups] == usual


def test_less_work_wins_between_paths_exactly_as_right_and_the_cost_is_counted():
    from pop_growth_lab.lab.cost import weights_in_use, work
    task, start = _start("1_one_line")
    quick, slow = State(start.again(), [], 0.9, 0.3, 100), State(start.again(), [], 0.9, 0.2, 500)
    assert better(quick, slow, 0.0) and not better(slow, quick, 0.0)
    net = start.again()
    assert start.weights == weights_in_use(net) == task.width + task.classes          # one node: its inputs and its answers
    assert start.spent == work(start.weights, start.taught)
    got = step_from(start, "teach", every_move()["teach"], task, 1, 3)
    assert got.spent == start.spent + work(got.weights, 3) and got.steps[-1]["gain"] == got.right - start.right


def test_the_readings_follow_the_shape():
    from pop_growth_lab.lab import shaped_reading
    from pop_growth_lab.lab.moves import SQUASHES, attach_squash
    from pop_growth_lab.lab.rules import base
    task, start = _start()
    net = start.again()
    inputs = net.probe.batches()[0][0]
    plain = shaped_reading.EYES_OWN(net.model, inputs)[1][0]
    assert torch.equal(shaped_reading.shaped_outputs(net.model, inputs)[1][0], plain)     # no shape: the Eye's own reader
    attach_squash(net, "bump")
    assert base.node_outputs is shaped_reading.shaped_outputs                             # the lab's parts now read through it
    _features, levels, logits = base.node_outputs(net.model, inputs)
    pre = torch.nn.functional.linear(net.model.features(inputs), net.model.level_zero.weight, net.model.level_zero.bias)
    assert torch.allclose(levels[0], SQUASHES["bump"](pre * torch.sigmoid(net.model.node_gates[0])), atol=1e-6)
    net.model.train(False)
    assert torch.allclose(logits, net.model(inputs), atol=1e-5)                           # the reader and the network agree


def test_a_fresh_network_can_be_taught_a_number_of_batches():
    from pop_growth_lab.lab.shapes import made
    row = made(task_named("3_band"), 1, (2,), 0.0, device="cpu", batches=6)
    assert row["batches"] == 6 and row["shape"] == [2]


def test_real_rows_make_a_task_a_dial_cuts_down():
    from pop_growth_lab.lab.eye_rungs import EyeRows
    draw = torch.Generator().manual_seed(3)
    xs = [torch.randn(2, 3, generator=draw) for _ in range(40)]
    ts = [torch.nn.functional.one_hot(torch.tensor(n % 5), 5).float() for n in range(40)]
    few, all_of = EyeRows("eye:1@0.000", xs, ts, 0.0), EyeRows("eye:1@1.000", xs, ts, 1.0)
    assert len(few.answers) == 2 and len(all_of.answers) == 5 and few.width == 6 and few.classes == 5
    taught, spread = few.batch(0, 0)
    held, _spread = few.batch(0, -1)
    assert taught.shape == (8, 6) and held.shape == (8, 6) and set(spread.argmax(1).tolist()) <= set(few.answers)
    assert all_of.batch(0, 0)[0].shape == (20, 6)


def test_more_seeds_only_where_two_rules_are_too_close_to_call():
    from pop_growth_lab.lab.ladder_run import too_close
    def row(rule, right):
        return {"task": "t", "rule": rule, "after": {"right": right}}
    apart = [row("a", 0.95), row("a", 0.96), row("b", 0.70), row("b", 0.72)]
    close = [row("a", 0.95), row("a", 0.85), row("b", 0.88), row("b", 0.90)]
    assert too_close(apart, "t") == [] and set(too_close(close, "t")) == {"a", "b"} and too_close(apart[:2], "t") == []


def test_one_table_names_what_is_ahead_for_each_task(tmp_path):
    from pop_growth_lab.lab.summary import main
    ladder = [{"task": "band", "seed": 1, "one_node_right": 0.73},
              {"task": "band", "rule": "wide", "after": {"right": 0.98}, "nodes_after": 3, "batches": 4000, "weights": 30, "spent": 90000, "last_gain": 0.01},
              {"task": "band", "rule": "wide", "after": {"right": 0.97}, "nodes_after": 3, "batches": 4000, "weights": 30, "spent": 90000, "last_gain": 0.0},
              {"task": "band", "rule": "huge", "after": {"right": 0.985}, "nodes_after": 8, "batches": 4000, "weights": 80, "spent": 300000},
              {"task": "band", "rule": "huge_and_no_better", "after": {"right": 0.97}, "nodes_after": 8, "batches": 4000, "weights": 80, "spent": 300000},
              {"task": "band", "rule": "a_tests_run", "after": {"right": 1.0}, "nodes_after": 1, "batches": 8}]
    paths = [{"task": "band", "one_node": {"right": 0.73}, "best_path": {"steps": [{"move": "grow:x"}], "right": 0.98, "nodes": 2, "weights": 20, "spent": 50000},
              "fresh_at_found_shape": {"right": 0.80}, "last_move_gain": 0.02}]
    (tmp_path / "ladder.jsonl").write_text("\n".join(json.dumps(r) for r in ladder) + "\n", encoding="utf-8")
    (tmp_path / "paths.jsonl").write_text("\n".join(json.dumps(r) for r in paths) + "\n", encoding="utf-8")
    said = main(tmp_path, say=lambda _line: None)
    ahead = [line.split("|")[1].strip() for line in said.splitlines() if line.startswith("| ") and "ahead by" not in line]
    assert ahead == ["path: grow:x", "rule: huge"]            # the path is more right than "wide" for less; "huge" is the most right
    assert "one node: 0.730" in said and "| +0.250 |" in said and "1 of 1" in said
    assert "0.800 (the path: 0.980)" in said and (tmp_path / "SUMMARY.md").is_file() and "a_tests_run" not in said
