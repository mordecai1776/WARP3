# WARP2/projects/master/tests/test_stream.py
#
# ============================================================================
#  Pathway   : WARP2/projects/master/tests/test_stream.py
#  Used by   : pytest; the gate's proof runner.
#  Uses      : projects/master/stream.py. Stdlib otherwise.
#  Description:
#    The stream held to the one property it exists for: the same tokens produce
#    the same learning at any batch size. Plus the two refusals — gradient
#    accumulation and batch-dependent normalisation — which are the two ways
#    the chunk comes back.
#  User intention (Andrew, 2026-08-31):
#    Nothing in chunks; everything at a gradient that can be weighted or done
#    by exact mathematical principle.
# ============================================================================
from __future__ import annotations

import pytest

import stream


def test_the_same_tokens_produce_the_same_memory_at_any_batch_size():
    """THE ONE PROPERTY THIS FILE EXISTS FOR.

    Intention: what makes a chunk a chunk is that its decay is counted in
    STEPS, so halving the batch silently halves how far back the average
    remembers. Counted in tokens instead, the batch size changes throughput and
    nothing else.
    """
    schedules = [stream.schedule(batch) for batch in (1, 2, 8, 64, 512, 4096)]
    first = schedules[0]
    for other in schedules:
        assert stream.equivalent(first, other), (
            f"batch {other.batch} remembers {other.half_life_tokens} tokens, "
            f"batch {first.batch} remembers {first.half_life_tokens}")

    # The decays genuinely differ — it is the memory behind them that does not.
    assert len({round(s.beta, 9) for s in schedules}) == len(schedules)


def test_a_stream_of_one_needs_a_decay_nobody_would_have_guessed():
    """Intention: the number is the argument. At batch 1 the decay that keeps a
    batch-512 memory is 0.9999, not the 0.95 somebody would carry over by hand
    — and carrying 0.95 over is exactly the silent chunk."""
    single = stream.schedule(1)
    assert single.beta > 0.999
    assert round(single.beta, 4) == 0.9999
    assert stream.REFERENCE_BETA == 0.95, "which is what a person would have copied"


def test_the_anchor_is_stated_rather_than_assumed():
    """Intention: a decay with no batch size attached is a number that quietly
    means something different on every machine. Both halves travel together."""
    at_ref = stream.schedule(stream.REFERENCE_BATCH)
    assert at_ref.beta == stream.REFERENCE_BETA
    assert str(stream.REFERENCE_BATCH) in at_ref.why
    # A different anchor gives a different memory, and says so.
    slower = stream.schedule(1, reference_beta=0.99, reference_batch=512)
    assert slower.half_life_tokens > at_ref.half_life_tokens


def test_the_weight_of_an_old_gradient_is_asked_in_tokens_not_steps():
    """Intention: the same question asked of two batch sizes must get the same
    answer, which is only possible if the question is in tokens."""
    small, large = stream.schedule(1), stream.schedule(512)
    for tokens_ago in (0.0, 100.0, 6918.9, 50000.0):
        near = stream.weight_after(tokens_ago, small.beta, small.batch)
        far = stream.weight_after(tokens_ago, large.beta, large.batch)
        assert abs(near - far) < 1e-6, tokens_ago
    # And at the half-life, half of it is left. That is what half-life means.
    assert abs(stream.weight_after(small.half_life_tokens, small.beta, small.batch)
               - 0.5) < 1e-6
    assert stream.weight_after(0.0, small.beta, small.batch) == 1.0


def test_gradient_accumulation_is_refused_by_name():
    """Intention: accumulating micro-batches to simulate a larger one is the
    chunk coming back in disguise — the accumulator's memory is paid for while
    the optimiser steps it would have bought are given away. Refused loudly,
    because every number still looks reasonable while it happens.
    """
    with pytest.raises(stream.Chunked) as raised:
        stream.accumulate(8)
    assert "chunk" in str(raised.value)


def test_batch_dependent_normalisation_is_refused_at_the_description():
    """Intention: a stream and a batch statistic cannot both be true. Caught
    when the model is described rather than when the loss goes strange, which
    is much later and much harder to attribute."""
    fine = ["linear", "LayerNorm", "rmsnorm", "attention", "gelu"]
    assert stream.check_layers(fine) == fine

    with pytest.raises(stream.Chunked) as raised:
        stream.check_layers(["linear", "BatchNorm1d"])
    assert "BatchNorm1d" in str(raised.value)
    assert "layer or RMS" in str(raised.value)

    for spelling in ("batchnorm", "BATCH_NORM", "SyncBatchNorm", "batch-norm"):
        with pytest.raises(stream.Chunked):
            stream.check_layers([spelling])


def test_a_decay_is_held_inside_bounds_rather_than_running_off_the_end():
    """Intention: at one extreme the average keeps nothing and is just the last
    gradient; at the other it never forgets and stops tracking the thing it
    averages. Neither is a schedule."""
    enormous = stream.beta_for(10 ** 9)
    tiny = stream.beta_for(1, reference_beta=0.999999999, reference_batch=1)
    assert stream.MIN_BETA <= enormous <= stream.MAX_BETA
    assert stream.MIN_BETA <= tiny <= stream.MAX_BETA
    assert stream.beta_for(0) == stream.beta_for(1), "a batch below one is one"
