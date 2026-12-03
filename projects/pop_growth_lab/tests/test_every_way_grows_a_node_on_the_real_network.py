# WARP3/projects/pop_growth_lab/tests/test_every_way_grows_a_node_on_the_real_network.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/tests/test_every_way_grows_a_node_on_the_real_network.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : pop_growth_lab/lab (tasks, stuck, grow, measure, ways).
#  Description:
#    Every way in the lab grows one node on the Eye's own network from the same kept network; the ways that
#    say they change nothing at birth change nothing; the same seed gives the same batches.
#  User intention (Andrew, 2026-11-27 00:50): "a project where we can test as many ideas as we can".
# ============================================================================
"""Each idea runs on a real PopNet, from the same start, and is measured the same way."""
from __future__ import annotations

import pytest

torch = pytest.importorskip("torch")

from pop_growth_lab.lab.grow import grow
from pop_growth_lab.lab.measure import carried, unseen
from pop_growth_lab.lab.stuck import Stuck
from pop_growth_lab.lab.tasks import TASKS
from pop_growth_lab.lab.ways import every_way
from pop_growth_lab.lab.ways.born_reading_and_heard import probe_loss


def test_the_same_seed_gives_the_same_batch():
    task = TASKS[0]
    one, two = task.batch(32, 7), task.batch(32, 7)
    assert torch.equal(one[0], two[0]) and torch.equal(one[1], two[1]) and one[1].shape == (32, task.classes)


def test_todays_way_is_first_and_the_ideas_are_found():
    ways = every_way()
    assert list(ways)[0] == "as_now" and {"born_reading", "born_reading_and_heard", "best_of_a_few"} <= set(ways)


def test_every_way_grows_one_node_from_the_same_network_and_is_measured():
    task = TASKS[0]
    stuck = Stuck(task, 1, 20.0, device="cpu")
    start = unseen(stuck.again(), task, 1)
    from behemoth_eye.pairs.node_reading import active
    model = stuck.again().model
    top = max(level for level in range(int(model.max_levels)) if active(model, level))
    for name, way in every_way().items():
        if not getattr(way, "adds", True):
            continue                                                     # the way that adds nothing grows no node
        net = stuck.again()
        assert unseen(net, task, 1) == start, name                       # every way starts from the very same network
        probe_before = probe_loss(net.model, net.probe.batches())
        said = grow(net, way)
        assert said["grown"], (name, said)
        if name not in ("as_now_where_it_picks", "split_the_busiest", "level_by_what_it_reads", "heard_where_it_pulls"):
            assert said["level"] == top + 1, (name, said)                # every idea adds its node on the next level
        assert net.nodes() == stuck.nodes + 1, name                      # one node, no more
        born = unseen(net, task, 1)
        if name in ("as_now", "as_now_where_it_picks", "born_reading", "wired_by_the_error", "reads_all_below", "split_the_busiest"):
            assert abs(born["loss"] - start["loss"]) < 1e-4, name        # these say the answer does not change at birth
        elif name != "gate_opens_slowly":
            # these set the node's outgoing weights by measure on the probe: there the loss may only get better
            assert probe_loss(net.model, net.probe.batches()) <= probe_before + 1e-6, name
        assert 0.0 <= carried(net, task, 1, said["level"], said["index"]) <= 1.0


def test_a_pairs_own_held_rows_are_its_lessons_and_its_measure():
    from pop_growth_lab.lab.real import HeldLessons
    rows_x = [torch.full((6,), float(n)) for n in range(10)]
    rows_t = [torch.tensor([1.0, 0.0]) if n % 3 else torch.tensor([0.0, 1.0]) for n in range(10)]
    task = HeldLessons("eye:test", rows_x, rows_t)
    assert len(task.teach) == 5 and len(task.unseen) == 5 and task.classes == 2 and task.width == 6
    taught_x, _ = task.batch(0, 7)
    unseen_x, _ = task.batch(0, -1)
    assert {float(x[0]) for x in taught_x} == {0.0, 2.0, 4.0, 6.0, 8.0}          # the even rows are taught
    assert {float(x[0]) for x in unseen_x} == {1.0, 3.0, 5.0, 7.0, 9.0}          # the odd rows are never shown

