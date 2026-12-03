# WARP3/projects/pop_growth_lab/tests/test_every_rule_runs_on_a_real_network.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/tests/test_every_rule_runs_on_a_real_network.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : pop_growth_lab/lab (long_run, rules, stuck, tasks).
#  Description:
#    Every rule runs its turns on the Eye's own network from the same start; the rule that changes nothing ends
#    with the nodes it began with; the line to beat and today's rule come first in the table.
#  User intention (Andrew, 2026-11-27 13:45): "then keep building".
# ============================================================================
"""Each rule over time runs on a real PopNet and is written down the same way."""
from __future__ import annotations

import pytest

torch = pytest.importorskip("torch")

from pop_growth_lab.lab.long_run import long, table
from pop_growth_lab.lab.rules import every_rule
from pop_growth_lab.lab.stuck import Stuck
from pop_growth_lab.lab.tasks import TASKS


def test_the_line_to_beat_and_todays_rule_come_first():
    assert list(every_rule())[:2] == ["nothing_changed", "the_eyes_own"] and len(every_rule()) >= 7


def test_every_rule_has_its_turns_from_the_same_network():
    stuck = Stuck(TASKS[1], 1, 20.0, device="cpu")
    rows = []
    for name, made in every_rule().items():
        row = long(stuck, made(), stretch=3, turns=3)
        rows.append(row)
        assert row["batches"] == 9 and row["nodes_before"] == stuck.nodes, name
        assert row["nodes_after"] <= row["nodes_before"] + row["grew"] or name == "the_eyes_own", name   # its own pruning may take more
        if name in ("nothing_changed", "taught_only"):
            assert row["grew"] == 0 and row["removed"] == 0
    assert "nothing_changed" in table(rows) and "loss x nodes" in table(rows)


def test_the_ladder_starts_at_what_one_node_can_do():
    """Intention (Andrew 2026-11-27 14:21): the rungs rise from one line; a network held at one node stays at one
    node and its own removals are held; the ladder's table names what one node gets and the least nodes found."""
    from pop_growth_lab.lab.ladder_run import main, tables
    from pop_growth_lab.lab.tasks import LADDER
    assert [t.name[0] for t in LADDER] == list("123456") and LADDER[0].name == "1_one_line"
    one = Stuck(LADDER[0], 1, 15.0, device="cpu", one_node=True)
    assert one.nodes == 1 and one.again().nodes() == 1
    rows = main(40.0, 1, say=lambda _line: None, ladder=LADDER[:1])
    said = tables(rows)
    assert "one node gets" in said and "still rising" in said and any("one_node_right" in r for r in rows)
    ran = [r for r in rows if "curve" in r]
    assert ran and all(len(r["curve"]) > 0 and r["spent"] > 0 and r["weights"] > 0 and "last_gain" in r for r in ran)
    assert all(r["curve"][-1]["spent"] >= r["curve"][0]["spent"] for r in ran)                    # work only adds up


def test_a_node_can_be_grown_beside_the_others_where_the_loss_pulls_hardest():
    """The ladder's finding kept as a check: the level is measured, not always the next one; and the rule that
    uses it is among the rules."""
    from behemoth_eye.pairs.useful_growth import best_level
    from pop_growth_lab.lab.path_run import task_named
    from pop_growth_lab.lab.rules import every_rule
    from pop_growth_lab.lab.stuck import Stuck
    from pop_growth_lab.lab.ways import every_way
    from pop_growth_lab.lab.ways.base import next_level
    way = every_way()["heard_where_it_pulls"]
    assert "grow_when_stalled_heard_where_it_pulls" in every_rule()
    net = Stuck(task_named("3_band"), 1, 10.0, device="cpu", one_node=True).again()
    entries = net.probe.batches()
    assert way.level(net.model, entries) == best_level(net.model, entries)[0]
    assert every_way()["born_reading_and_heard"].level(net.model, entries) == next_level(net.model)


def test_the_ladders_table_names_who_is_ahead_with_no_allowance():
    from pop_growth_lab.lab.ladder_run import tables
    def row(rule, right, weights, spent, gain):
        return {"task": "t", "rule": rule, "after": {"right": right}, "nodes_after": 1, "batches": 100, "grew": 0, "removed": 0,
                "weights": weights, "spent": spent, "last_gain": gain}
    said = tables([{"task": "t", "one_node_right": 0.70}, row("small", 0.90, 10, 1000, 0.01), row("big", 0.95, 40, 9000, 0.0),
                   row("close_but_no_cheaper", 0.949, 40, 9000, 0.0), row("wasteful", 0.90, 40, 9000, 0.0)])
    ahead = [line.split()[1] for line in said.splitlines() if line.strip().startswith("ahead:")]
    assert ahead == ["small", "big"]                                    # 0.949 at the same cost is beaten, not "as good"
    assert "(+0.200 on one node)" in said and "1 of 1" in said

