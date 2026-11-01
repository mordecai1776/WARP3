# WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_prefetch.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_prefetch.py
#  Used by   : pytest.
#  Uses      : numpy; spot/{config,truth,compose,prefetch}.
#  Description:
#    THE DETERMINISM GUARD ON THE FEEDER. Moving canvas generation onto worker
#    threads is only safe because every canvas is a pure function of its
#    counter — nothing is drawn from a shared, advancing generator. That claim
#    is easy to state and easy to break later (one cached array, one module
#    global, one shared rng and it is silently false), and if it breaks, the
#    determinism law breaks with it: a run would no longer replay, and every
#    result would be unreproducible without anything looking wrong.
#
#    So this asserts it BYTE FOR BYTE. The feeder's batches must equal the
#    serial construction the training loop used before, at several worker
#    counts, in both orders, including the exact counter arithmetic
#    (step * 100003 + j, streams "pos"/"neg") — because a feeder that produced
#    valid-but-different batches would silently make this run incomparable to
#    every measurement taken before it.
#  User intention (Andrew 2026-07-25):
#    Chose to add prefetch before starting the week-long run. Speed is not
#    worth anything if it costs replayability.
# ============================================================================
from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from spot import compose
from spot.config import SpotConfig
from spot.prefetch import COUNTER_STRIDE, BatchFeeder, resolve_workers
from spot.truth import load_truth

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def truth_array():
    cfg = SpotConfig()
    p = sorted((ROOT / "truth").glob("t*.png"))[0]
    return load_truth(p, cfg.image_size, cfg.channels)["array"]


def _serial(ta, cfg, B, step):
    """The construction train.py used before the feeder existed. This is the
    reference the threaded path must match exactly."""
    base = step * 100003
    pos = [compose.positive(ta, cfg, base + j, "pos") for j in range(B)]
    neg = [compose.negative(cfg, base + j, "neg") for j in range(B)]
    canvases = np.stack([c for c, _ in pos] + [c for c, _ in neg])
    tmaps = np.stack([compose.target_map(m) for _, m in pos]
                     + [compose.target_map(m) for _, m in neg])
    return canvases, tmaps


def test_counter_stride_is_unchanged():
    """The stride is part of which samples a run sees. Changing it would make
    this run incomparable to every earlier one, so it is pinned."""
    assert COUNTER_STRIDE == 100003


@pytest.mark.parametrize("workers", [0, 1, 2, 4])
def test_batches_are_byte_identical_to_the_serial_path(truth_array, workers):
    cfg = SpotConfig()
    B = 2
    feeder = BatchFeeder(truth_array, cfg, B, start_step=17, workers=workers)
    try:
        for step in range(17, 22):
            got_c, got_t = feeder.next_batch()
            want_c, want_t = _serial(truth_array, cfg, B, step)
            assert got_c.shape == want_c.shape
            assert np.array_equal(got_c, want_c), f"canvases differ at step {step}"
            assert np.array_equal(got_t, want_t), f"targets differ at step {step}"
    finally:
        feeder.close()


def test_threaded_equals_serial_across_many_steps(truth_array):
    """Threads and no threads must agree over a stretch long enough that the
    queue actually runs ahead — a bug that only appears once the pool is
    saturated would slip past a two-step check."""
    cfg = SpotConfig()
    a = BatchFeeder(truth_array, cfg, 1, start_step=0, workers=0)
    b = BatchFeeder(truth_array, cfg, 1, start_step=0, workers=4, depth=8)
    try:
        for _ in range(12):
            ca, ta_ = a.next_batch()
            cb, tb = b.next_batch()
            assert np.array_equal(ca, cb)
            assert np.array_equal(ta_, tb)
    finally:
        a.close(); b.close()


def test_resume_from_a_later_step_matches(truth_array):
    """The round-robin restarts every model mid-ladder, so a feeder created at
    step N must produce exactly what a feeder that ran from 0 would produce at
    step N. Otherwise resuming would quietly change the data."""
    cfg = SpotConfig()
    scratch = BatchFeeder(truth_array, cfg, 1, start_step=0, workers=2)
    try:
        for _ in range(5):
            scratch.next_batch()
        from_zero = scratch.next_batch()           # this is step 5
    finally:
        scratch.close()
    resumed = BatchFeeder(truth_array, cfg, 1, start_step=5, workers=2)
    try:
        got = resumed.next_batch()
    finally:
        resumed.close()
    assert np.array_equal(got[0], from_zero[0])
    assert np.array_equal(got[1], from_zero[1])


def test_close_is_idempotent_and_releases(truth_array):
    """close() runs from a `finally` that can be reached more than once."""
    f = BatchFeeder(truth_array, SpotConfig(), 1, start_step=0, workers=2)
    f.next_batch()
    f.close()
    f.close()
    assert f._ex is None


def test_worker_count_is_derived_not_hardcoded(monkeypatch):
    """Adaptive: it comes from the machine, and the environment can override it
    without touching SpotConfig (which would invalidate every run directory)."""
    monkeypatch.delenv("SPOT_PREFETCH", raising=False)
    assert resolve_workers() >= 0
    monkeypatch.setenv("SPOT_PREFETCH", "3")
    assert resolve_workers() == 3
    monkeypatch.setenv("SPOT_PREFETCH", "not-a-number")
    assert resolve_workers() >= 0            # a bad value must not crash the run
    assert resolve_workers(0) == 0           # explicit serial stays serial


def test_prefetch_is_not_in_the_config_hash():
    """A performance knob must never change cfg.sha256(), because that names the
    run directory — tuning threads would otherwise orphan every checkpoint."""
    fields = set(SpotConfig().__dataclass_fields__)
    assert not [f for f in fields if "prefetch" in f or "worker" in f], fields
