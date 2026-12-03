# WARP3/projects/pop_growth_lab/tests/test_paths_are_searched_from_one_node.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/tests/test_paths_are_searched_from_one_node.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : pop_growth_lab/lab (moves, paths, path_run, stuck, tasks, measure).
#  Description:
#    The moves are found by name; a state is kept whole and a move is tried on a copy (the state itself does not
#    change); better is more right, then fewer nodes; a search from a one-node network writes each path down as
#    its moves with what followed each; the least shape as good as the best is picked.
#  User intention (Andrew, 2026-11-27 15:01): "build it all now".
# ============================================================================
"""Moves, states, the order of better, and a short search on a real PopNet."""
from __future__ import annotations

import pytest

torch = pytest.importorskip("torch")

from pop_growth_lab.lab.measure import unseen
from pop_growth_lab.lab.moves import every_move
from pop_growth_lab.lab.path_run import least_as_good, task_named
from pop_growth_lab.lab.paths import State, best_of, hold, search
from pop_growth_lab.lab.stuck import Stuck


def test_the_moves_are_named_and_cover_growing_dropping_and_changes_that_are_not_a_node():
    moves = every_move()
    assert {"teach", "grow:as_now", "grow:born_reading_and_heard", "grow:split_the_busiest", "drop:least_share",
            "drop:by_silence", "sharpen", "open_all_wires"} <= set(moves)
    assert "grow:nothing_added" not in moves and "grow:gate_opens_slowly" not in moves


def test_better_is_more_right_then_fewer_nodes():
    class _S:
        def __init__(self, right, nodes, loss=0.0):
            self.right, self.nodes, self.loss, self.taught = right, nodes, loss, 0
            self.weights, self.spent = nodes * 10, nodes * 1000
    a, b, c = _S(0.95, 3), _S(0.90, 1), _S(0.949, 2)
    assert [s.nodes for s in best_of([a, b, c], 0.0, 3)] == [3, 2, 1]           # the most right first
    assert [s.nodes for s in best_of([a, b, c], 0.01, 3)] == [3, 2, 1]          # nothing is "close enough": no allowance is read


def test_ahead_means_more_right_with_less_and_nothing_counts_as_the_same():
    from pop_growth_lab.lab.cost import beats, frontier

    class _S:
        def __init__(self, right, weights, spent):
            self.right, self.weights, self.spent = right, weights, spent
    small, big, wasteful, close = _S(0.90, 10, 1000), _S(0.95, 40, 9000), _S(0.90, 40, 9000), _S(0.949, 40, 9000)
    assert beats(small, wasteful) and beats(big, wasteful) and not beats(small, big) and not beats(big, small)
    assert beats(big, close)                                    # 0.949 is not "as good as" 0.95 for the same cost
    assert not beats(small, small)
    assert frontier([wasteful, big, close, small]) == [small, big]          # cheapest first; the beaten are gone


def test_the_least_shape_as_good_as_the_best_is_picked():
    rows = [{"shape": [1], "nodes": 1, "right": 0.88}, {"shape": [2], "nodes": 2, "right": 0.97},
            {"shape": [4], "nodes": 4, "right": 0.98}, {"shape": [2, 1], "nodes": 3, "right": 0.975}]
    assert least_as_good(rows, 0.02)["shape"] == [2] and least_as_good(rows, 0.0)["shape"] == [4]


def test_a_search_from_one_node_writes_each_path_down():
    task = task_named("2_corner")
    stuck = Stuck(task, 1, 15.0, device="cpu", one_node=True)
    net = stuck.again()
    hold(net)
    seen = unseen(net, task, 1)
    start = State(net, [], seen["right"], seen["loss"], stuck.batches)
    moves = {name: move for name, move in every_move().items() if name in ("teach", "grow:born_reading_and_heard", "sharpen")}
    reached = search(start, task, 1, stretch=4, steps=2, keep=2, same=0.0, moves=moves)
    assert start.again().nodes() == 1                                           # trying moves did not change the start
    assert len(reached) > 1 and reached[0].right >= reached[-1].right
    deepest = max(reached, key=lambda s: len(s.steps))
    assert len(deepest.steps) == 2 and all({"move", "right", "nodes"} <= set(step) for step in deepest.steps)
    assert any(s.nodes == 2 for s in reached)                                   # a path that grew a node was reached


def test_the_moves_also_merge_pull_and_add_a_skip_and_the_harder_rungs_are_there():
    from pop_growth_lab.lab.tasks import HARDER
    assert {"merge:two_alike", "pull:one_back", "add_skip"} <= set(every_move())
    assert [t.name for t in HARDER] == ["7_five_slices", "8_noisy_corner", "9_hidden_corner"] and HARDER[2].width == 64
    assert HARDER[0].batch(64, 1)[1].shape == (64, 5)


def test_a_skip_is_kept_with_the_state_and_each_step_says_what_was_kept_and_what_it_cost():
    from pop_growth_lab.lab.paths import step_from
    task = task_named("2_corner")
    stuck = Stuck(task, 1, 10.0, device="cpu", one_node=True)
    net = stuck.again()
    hold(net)
    seen = unseen(net, task, 1)
    start = State(net, [], seen["right"], seen["loss"], stuck.batches)
    got = step_from(start, "add_skip", every_move()["add_skip"], task, 1, 6)
    assert got is not None and got.skip is not None and got.nodes == 1           # no node was added
    step = got.steps[-1]
    assert 0.0 <= step["kept"] <= 1.0 and step["batches"] == stuck.batches + 6 and step["seconds"] >= 0
    again = got.again()
    assert getattr(again, "lab_skip", None) is not None                           # the skip comes back with the state
    assert abs(unseen(again, task, 1)["right"] - got.right) < 1e-6
    assert len(got.features()) == 5


def test_a_chooser_learns_which_move_gains_and_picks_it():
    from pop_growth_lab.lab.chooser import Chooser
    rows = []
    for n in range(12):
        feats = [1.0 + n % 3, 0.5 + 0.03 * n, 0.7 - 0.02 * n, float(n % 4), float(n % 2)]
        rows.append({"features": feats, "move": "grow:good", "made": True, "gain": 0.10 + 0.01 * (n % 3), "nodes": 0})
        rows.append({"features": feats, "move": "teach", "made": True, "gain": 0.01, "nodes": 0})
        rows.append({"features": feats, "move": "refused", "made": False, "gain": None, "nodes": None})
    chooser = Chooser().fit(rows)
    assert set(chooser.lines) == {"grow:good", "teach"} and chooser.pick([2.0, 0.6, 0.6, 1.0, 0.0]) == "grow:good"
    assert Chooser().pick([1.0, 0.5, 0.7, 0.0, 0.0]) is None


def test_another_squashing_shape_is_a_move_and_comes_back_with_the_state():
    from pop_growth_lab.lab.moves import SQUASHES
    from pop_growth_lab.lab.paths import step_from
    assert {"squash:bump", "squash:wave", "squash:softsign"} <= set(every_move()) and set(SQUASHES) == {"bump", "wave", "softsign"}
    task = task_named("3_band")
    stuck = Stuck(task, 1, 10.0, device="cpu", one_node=True)
    net = stuck.again()
    hold(net)
    seen = unseen(net, task, 1)
    start = State(net, [], seen["right"], seen["loss"], stuck.batches)
    got = step_from(start, "squash:bump", every_move()["squash:bump"], task, 1, 40)
    assert got is not None and got.squash == "bump" and got.nodes == 1
    again = got.again()
    assert getattr(again, "lab_squash", None) == "bump" and abs(unseen(again, task, 1)["right"] - got.right) < 1e-6
    assert getattr(start.again(), "lab_squash", None) is None                    # the start still squashes as the Eye does
    assert every_move()["squash:bump"](again) is False                           # it has the shape already



def test_the_target_is_not_blurred_by_one_unsteady_shape():
    from pop_growth_lab.lab.path_run import over_the_seeds
    def rows(one, two, four):
        return {"rows": [{"asked": (1,), "shape": [1], "nodes": 1, "right": one}, {"asked": (2,), "shape": [2], "nodes": 2, "right": two},
                         {"asked": (4,), "shape": [4], "nodes": 4, "right": four}]}
    shapes, same = over_the_seeds([rows(0.90, 0.75, 0.996), rows(0.88, 0.99, 0.994)])    # two nodes: unsteady; four: steady
    assert abs(same - 0.002) < 1e-9
    assert least_as_good(shapes, same)["shape"] == [4]                                    # one node at 0.89 is not "as good"
