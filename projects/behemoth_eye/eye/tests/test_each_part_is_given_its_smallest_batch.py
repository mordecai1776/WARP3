# WARP3/projects/behemoth_eye/eye/tests/test_each_part_is_given_its_smallest_batch.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_each_part_is_given_its_smallest_batch.py
#  Used by   : pytest.
#  Uses      : eye/warp_eye.py.
#  Description:
#    That a part is given at least what its smallest batch measurably costs
#    when the turn has it, and otherwise waits with its place kept and goes
#    first the next turn; and that the last training's cost is what is read.
#  Intention (Andrew, 2026-11-01): "If there is no improvement from training
#    there is a problem." Measured on the 15:45 turn: parts were given
#    0.2-3.7 s for trainings that cost 3-17 s and every one ran out of time.
# ============================================================================
from __future__ import annotations

import contextlib
from types import SimpleNamespace


def _warp(parts: dict, pending: dict):
    from projects.behemoth_eye.eye.warp_eye import WarpEye
    warp = object.__new__(WarpEye)
    warp.parts, warp.pending = parts, pending
    warp.sync_from_kg_blocks = lambda **kwargs: 0
    warp.used_by_master = SimpleNamespace(owed=lambda names: [], paid=lambda name: None)
    warp._replay = SimpleNamespace(beside=lambda part, n: [], let_go=lambda part, item, room=0: None)
    warp.piece = lambda data, modality, not_dehydrated=False: data  # stand-in: the real piece(data, modality, not_dehydrated=...)
    warp.master_practice = SimpleNamespace(practice=lambda master, seconds=0.0: {})
    given = {}

    def train_set(concept, pairs, made=1, limit=0, seconds=0.0):
        given[concept] = seconds
        return {"examples": len(pairs), "watched": 0, "chosen": len(pairs), "goal_before": 1.0, "goal_after": 0.5,
                "right_before": 0.5, "right_after": 0.6, "map": {"together_differs": 0.0},
                "keep": [True] * len(pairs), "pieces": [{"loss": 1.0}] * len(pairs)}
    warp.eye = SimpleNamespace(train_set=train_set, within=lambda s: contextlib.nullcontext(),
                               grow=lambda seconds=0.0: [], master=None)
    return warp, given


def _part(each: float, mean: float) -> dict:
    return {"classes": ["right"], "last_each": each,
            "pace": {"rounds": 3, "mean": mean, "square": 0.0, "each": each, "rest": 0, "waited": 0}}


def test_the_last_trainings_cost_is_read_before_the_running_mean():
    from projects.behemoth_eye.eye.warp_eye import _measured_cost
    assert _measured_cost({"last_each": 75.0, "pace": {"rounds": 16, "each": 592.0}}) == 75.0
    assert _measured_cost({"pace": {"rounds": 2, "each": 3.5}}) == 3.5
    assert _measured_cost({"pace": {"rounds": 0, "each": 0.0}}) is None and _measured_cost({}) is None


def test_a_part_gets_its_smallest_batch_or_waits_and_then_goes_first():
    items = [(f"x{i}", "web", "right") for i in range(9)]
    warp, given = _warp({"cheap": _part(1.0, 1.0), "dear": _part(50.0, 0.5)},
                        {"cheap": list(items), "dear": list(items)})
    done = warp.train_pending(made=1, limit=1, seconds=100.0)
    # Intention: the split alone gave "cheap" 100 * 9 / 459 = 2 s; its smallest batch (3 of 9 at 1 s) costs 3 s.
    cheap = [d for d in done if d.get("part") == "cheap" and "class" in d]
    assert cheap and cheap[0]["seconds_given"] >= 3.0 and given["cheap: right"] > 2.5
    # Intention: "dear" needs 150 s of a 100 s turn: it waits, keeps its examples, and goes first next turn.
    assert any(d.get("part") == "dear" and d.get("waits_for_time") for d in done)
    assert "dear: right" not in given and len(warp.pending["dear"]) == 9
    assert warp.parts["dear"]["waited_for_time"] == 1
    assert warp._in_order(["cheap", "dear"]) == ["dear", "cheap"]
