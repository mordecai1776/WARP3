# WARP3/warp2/make/tests/test_a_blind_wake_leaves_a_mark.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/make/tests/test_a_blind_wake_leaves_a_mark.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : warp2/make/stage.py (_record, wake), warp2/make/cycle.py (_advance),
#              warp2/make/judge_sight.py (FRESH_SECONDS).
#  Description:
#    When a node that waited "for a judge that can see" wakes (BUILD_LOG
#    1716/1717), the wake must be seen: its reason and time go in the node's
#    whys, and the make cycle's journal line for that same step starts with
#    "make cycle: <level> woke from waiting for a judge that can see: <why>".
#  User intention (Andrew, 2026-10-16): "temperatures, not bars"; BUILD_LOG
#    1718, Grok-610 ("is the 'one try per six hours' actually visible as a
#    journal 'record:' line ... within one cycle").
# ============================================================================
from __future__ import annotations

from types import SimpleNamespace

from warp2.make import cycle, stage
from warp2.make.judge_sight import FRESH_SECONDS
from warp2.make.tests.test_a_verdict_nobody_could_see_is_not_a_fail import _setup

MARK = "woke from waiting for a judge that can see"


def _waited_a_span(tmp_path):
    """Intention: a node a blind panel left, which has waited one whole sight span."""
    ctx, job, node = _setup(tmp_path, 0.0)
    stage._record(ctx, job, node)
    node["data"]["unseen_since"] = time_before_span(node)
    return ctx, job, node


def time_before_span(node) -> float:
    """Intention: a start of waiting one sight span and a second ago."""
    return float(node["data"].get("unseen_since", 0.0) or 1.0) - FRESH_SECONDS - 1


def test_the_wake_is_written_in_the_node(tmp_path):
    ctx, job, node = _waited_a_span(tmp_path)
    assert stage.wake(ctx, job) == 1
    assert any(w.startswith("woke ") and "sight span" in w for w in node["whys"]), node["whys"]
    assert any(MARK in w for w in job.row["woke"]), job.row
    print("\n  [OK] the wake and its reason are kept in the node")


def test_the_wake_is_in_the_same_cycle_journal_line(tmp_path, monkeypatch):
    ctx, job, node = _waited_a_span(tmp_path)
    monkeypatch.setattr(stage, "step", lambda c, j, n: "research: asked 0 question(s)")
    said = cycle.MakeCycle._advance(SimpleNamespace(), ctx, job)["said"]
    assert said.startswith(f"make cycle: {node['level']} {MARK}"), said
    assert said.endswith("research: asked 0 question(s)"), said
    print("\n  [OK] the step's journal line shows the wake: " + said)


def test_no_wake_no_mark(tmp_path, monkeypatch):
    ctx, job, node = _setup(tmp_path, 0.0)
    stage._record(ctx, job, node)
    monkeypatch.setattr(stage, "step", lambda c, j, n: "research: asked 0 question(s)")
    said = cycle.MakeCycle._advance(SimpleNamespace(), ctx, job)["said"]
    assert MARK not in said and node["why"] == stage.UNSEEN, said
    print("\n  [OK] still waiting: no wake is claimed")
