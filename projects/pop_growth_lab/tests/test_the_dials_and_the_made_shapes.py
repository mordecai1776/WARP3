# WARP3/projects/pop_growth_lab/tests/test_the_dials_and_the_made_shapes.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/tests/test_the_dials_and_the_made_shapes.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : pop_growth_lab/lab (dials, shapes, dial_run).
#  Description:
#    A dial at 0 is the single line and changes as it is turned; a network is made to the shape asked on the
#    Eye's own PopNet and stays that shape while taught; the table says where one node first falls short.
#  User intention (Andrew, 2026-11-27 14:42): "then lets get it done".
# ============================================================================
"""Dials turn from one line to harder; shapes are made as asked; the table finds the first turn needing more."""
from __future__ import annotations

import pytest

torch = pytest.importorskip("torch")

from pop_growth_lab.lab.dial_run import table
from pop_growth_lab.lab.dials import DIALS, at
from pop_growth_lab.lab.shapes import made


def test_a_dial_at_nought_is_the_single_line_and_turning_it_changes_the_task():
    for dial in DIALS:
        x, at_0 = at(dial, 0.0).batch(512, 3)
        assert torch.equal(at_0.argmax(1), (x[:, 0] > 0).long()), dial            # at 0: one line
        _x, at_1 = at(dial, 1.0).batch(512, 3)
        _x, at_half = at(dial, 0.5).batch(512, 3)
        changed_half, changed_all = int((at_half.argmax(1) != at_0.argmax(1)).sum()), int((at_1.argmax(1) != at_0.argmax(1)).sum())
        assert 0 < changed_half < changed_all, dial                               # the further it is turned, the more it differs


def test_a_network_is_made_to_the_shape_asked_and_keeps_it():
    task = at("corner_opens", 1.0)
    for shape in ((1,), (3,), (2, 1)):
        row = made(task, 1, shape, 4.0, device="cpu")
        assert tuple(row["shape"]) == shape and row["nodes"] == sum(shape), (shape, row)
        assert 0.0 <= row["right"] <= 1.0 and row["batches"] > 1


def test_the_table_names_the_first_turn_that_needs_more_than_one_node():
    rows = []
    for turn, one, two in ((0.0, 0.99, 0.99), (0.5, 0.80, 0.97), (1.0, 0.75, 0.98)):
        for seed, wobble in ((1, 0.0), (2, 0.01)):
            rows.append({"task": f"corner_opens@{turn:.3f}", "asked": [1], "right": one + wobble, "nodes": 1, "batches": 100})
            rows.append({"task": f"corner_opens@{turn:.3f}", "asked": [2], "right": two + wobble, "nodes": 2, "batches": 100})
    said = table(rows)
    assert "more than one node is first needed at turn: 0.5" in said and "(2,)" in said
    assert "ahead:" in said and "on one node)" in said and "least as good" not in said
