# WARP3/warp2/make/tests/test_a_verdict_nobody_could_see_is_not_a_fail.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/make/tests/test_a_verdict_nobody_could_see_is_not_a_fail.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : warp2/make/stage.py (_record, wake, could_wake), warp2/make/job.py,
#              warp2/make/ledger.py, warp2/make/lessons.py, warp2/make/repeats.py.
#  Description:
#    A stage whose every verdict came from a panel that could not see
#    (seeing 0, BUILD_LOG 1715) is not recorded as a fail: no lesson with
#    score 0 for the Eye, the answer is not marked as failed, the try is not
#    counted and the ledger is not written. The node waits and wakes when the
#    judges' sight is read again or a training round ends. A verdict that saw
#    and failed is a fail as before.
#  User intention (Andrew, 2026-10-16): "temperatures, not bars"; BUILD_LOG
#    1716, Grok-608 (is a blind 0.5 treated as a drop, a wait or a retry).
# ============================================================================
from __future__ import annotations

import json
import os
import time
from types import SimpleNamespace

from warp2.make import repeats, stage
from warp2.make.job import Job, WAITING, new_node
from warp2.make.ledger import MADE, make_ledger
from warp2.make.lessons import Lessons


def _setup(tmp_path, seeing):
    """Intention: one part node just judged by a panel with the given sight, and its ctx."""
    state = tmp_path / "state"
    state.mkdir()
    ctx = SimpleNamespace(state=state, ledger=make_ledger(state), fleet=None, sliced={})
    job = Job.start({"item": "work:build:projects/demo/hold.py", "kind": "build",
                     "target": "projects/demo/hold.py"}, "projects/demo/hold.py")
    node = new_node("plan", "a plan for hold")
    node["answers"] = {"models": {"answer": "keep a floor", "by": "tiny-1b", "why": ""}}
    node["verdicts"] = {"models": {"score": 0.5, "right": 0.5, "seeing": seeing, "passed": False,
                                   "by": {"tiny-1b": 0.49}, "why": {}, "wrong_items": []}}
    job.nodes[node["id"]] = node
    job.row.setdefault("order", []).append(node["id"])
    return ctx, job, node


def test_a_blind_verdict_waits_and_writes_no_evidence(tmp_path):
    ctx, job, node = _setup(tmp_path, 0.0)
    said = stage._record(ctx, job, node)
    assert node["status"] == WAITING and node["why"] == stage.UNSEEN, said
    assert node["attempt"] == 0, "a blind verdict is not a counted try"
    assert not Lessons(ctx.state).rows(), "no score-0 lesson teaches the Eye 'failed'"
    assert not repeats.is_repeat(node, "keep a floor"), "the answer is not marked as one that failed"
    assert ctx.ledger.mean(MADE, "models", "plan")[1] == 0, "no blind score in the ledger"
    print("\n  [OK] seeing 0: waiting, nothing written as evidence")


def test_the_node_wakes_when_sight_is_read_again(tmp_path):
    ctx, job, node = _setup(tmp_path, 0.0)
    stage._record(ctx, job, node)
    assert not stage.could_wake(ctx, job) and stage.wake(ctx, job) == 0
    book = ctx.state / "judges" / "sight.json"
    book.parent.mkdir(parents=True)
    book.write_text(json.dumps({}), encoding="utf-8")
    later = time.time() + 5
    os.utime(book, (later, later))
    assert stage.could_wake(ctx, job) and stage.wake(ctx, job) == 1
    assert node["status"] == "open" and node["step"] == 0
    print("\n  [OK] a new reading of the judges' sight wakes it")


def test_a_verdict_that_saw_and_failed_is_still_a_fail(tmp_path):
    ctx, job, node = _setup(tmp_path, 0.4)
    stage._record(ctx, job, node)
    assert node["why"] != stage.UNSEEN and node["attempt"] == 1
    assert Lessons(ctx.state).rows() and repeats.is_repeat(node, "keep a floor")
    print("\n  [OK] seeing 0.4 and not passed: a fail as before")
