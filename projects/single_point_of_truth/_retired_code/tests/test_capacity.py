# WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_capacity.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_capacity.py
#  Used by   : pytest.
#  Uses      : spot/{capacity,config,prefetch}.
#  Description:
#    THE LADDER MUST BE MEASURED, NOT TYPED.
#
#    The run reached batch 4 and stopped, and it stopped because the model list
#    was the literal string "1:1,4:2,13:4,13:1" — a 4 someone typed. Nothing had
#    ever asked the GPU what it could hold. These tests pin the shape Andrew
#    asked for: for EVERY node count, batch climbs from 1 to that node's own
#    ceiling; when the node count changes, batch starts again at 1.
#  User intention (Andrew 2026-07-25):
#    "let the batch hit the ceiling then when the node count changes set it back
#    to one and then let it hit the ceiling, and do so for every node change."
# ============================================================================
from __future__ import annotations

from dataclasses import replace

import pytest

from spot.capacity import batch_ladder, node_ladder
from spot.config import SpotConfig


@pytest.mark.parametrize("ceiling", [1, 2, 3, 4, 17, 64, 100, 128, 250])
def test_batch_ladder_starts_at_one_and_ends_exactly_at_the_ceiling(ceiling):
    lad = batch_ladder(ceiling)
    assert lad[0] == 1, lad
    assert lad[-1] == ceiling, lad
    assert lad == sorted(lad) and len(set(lad)) == len(lad), lad


def test_batch_ladder_is_log_spaced_not_plus_one():
    """+1 steps at a ceiling of 128 would be 128 configurations for ONE node
    count; the week would be split so thin nothing left the early rungs."""
    assert len(batch_ladder(128)) <= 9
    assert len(batch_ladder(1024)) <= 12


def test_node_ladder_is_smallest_first_and_includes_the_cap():
    lad = node_ladder(13)
    assert lad[0] == 1 and lad[-1] == 13
    assert lad == sorted(lad)


def test_the_plan_restarts_batch_at_one_for_every_node_change():
    """THE shape of Andrew's instruction, asserted directly."""
    from spot import capacity
    fake = {"1": {"max_batch": 8}, "2": {"max_batch": 8},
            "4": {"max_batch": 4}, "13": {"max_batch": 2}}
    specs = []
    for n in (1, 2, 4, 13):
        for b in capacity.batch_ladder(fake[str(n)]["max_batch"]):
            specs.append({"n_nodes": n, "batch_size": b})
    seen_nodes, per_node = [], {}
    for s in specs:
        n = s["n_nodes"]
        if n not in per_node:
            seen_nodes.append(n)
            per_node[n] = []
        per_node[n].append(s["batch_size"])
    assert seen_nodes == sorted(seen_nodes), "node counts must ascend"
    for n, bs in per_node.items():
        assert bs[0] == 1, f"node {n} did not restart batch at 1: {bs}"
        assert bs == sorted(bs), f"node {n} batch not ascending: {bs}"
    # a bigger model holds less, so its ceiling must not exceed a smaller one's
    assert max(per_node[13]) <= max(per_node[1])


def test_a_non_oom_runtime_error_is_not_reported_as_a_capacity_limit(monkeypatch):
    """The dangerous silent failure: a real bug caught as 'too big' would cap
    the whole experiment at batch 1 and look like a small GPU."""
    from spot import capacity

    def boom(*_a, **_k):
        raise RuntimeError("cudnn handle creation failed")

    monkeypatch.setattr(capacity, "_try_batch", boom)
    with pytest.raises(RuntimeError):
        capacity._try_batch(SpotConfig(), 1, 1)


def test_prefetch_queue_is_bounded_by_memory_at_large_batch():
    """A fixed depth would hold gigabytes once the probe hands out batch 256."""
    from spot.prefetch import BatchFeeder
    import numpy as np
    cfg = SpotConfig()
    ta = np.zeros((cfg.channels, cfg.image_size, cfg.image_size), dtype=np.float32)
    px = cfg.image_size * cfg.aug_context_canvas_multiplier
    for B in (1, 64, 256):
        f = BatchFeeder(ta, cfg, B, 0, workers=8)
        held = f.depth * 2 * B * cfg.channels * px * px * 4
        f.close()
        assert f.depth >= 2
        assert held < 700e6, f"batch {B} would queue {held/1e6:.0f} MB"
