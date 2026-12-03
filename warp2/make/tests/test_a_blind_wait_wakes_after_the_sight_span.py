# WARP3/warp2/make/tests/test_a_blind_wait_wakes_after_the_sight_span.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/make/tests/test_a_blind_wait_wakes_after_the_sight_span.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : warp2/make/stage.py (_record, wake, could_wake),
#              warp2/make/judge_sight.py (FRESH_SECONDS).
#  Description:
#    A node that waits "for a judge that can see" (BUILD_LOG 1716) must not
#    wait forever when nobody else judges: the sight book is only written
#    when a judge judges, so if every node waited, nothing would wake them.
#    Once a node has waited as long as a sight is trusted (FRESH_SECONDS) it
#    wakes, so its next judging reads the sight afresh. Before that span it
#    stays waiting (one try per span, no runaway retry).
#  User intention (Andrew, 2026-10-16): "temperatures, not bars"; BUILD_LOG
#    1717, Muse-1966 ("a wait with no clock can itself sit forever").
# ============================================================================
from __future__ import annotations

from warp2.make import stage
from warp2.make.judge_sight import FRESH_SECONDS
from warp2.make.tests.test_a_verdict_nobody_could_see_is_not_a_fail import _setup


def test_a_blind_wait_does_not_wake_early(tmp_path):
    ctx, job, node = _setup(tmp_path, 0.0)
    stage._record(ctx, job, node)
    assert node["why"] == stage.UNSEEN
    assert not stage.could_wake(ctx, job) and stage.wake(ctx, job) == 0
    print("\n  [OK] just begun to wait: still waiting")


def test_a_blind_wait_wakes_after_the_sight_span(tmp_path):
    ctx, job, node = _setup(tmp_path, 0.0)
    stage._record(ctx, job, node)
    node["data"]["unseen_since"] = float(node["data"].get("unseen_since", 0.0) or 1.0) - FRESH_SECONDS - 1
    assert stage.could_wake(ctx, job), "waited a whole sight span with nobody judging: must wake"
    assert stage.wake(ctx, job) == 1 and node["status"] == "open" and node["step"] == 0
    print("\n  [OK] waited a whole sight span: wakes to read the sight afresh")
