# WARP2/projects/master/stream.py
#
# ============================================================================
#  Pathway   : WARP2/projects/master/stream.py
#  Used by   : projects/master/tests/test_stream.py; later, the master's
#              trainer, which draws every step through here so that the size of
#              a batch changes the throughput and never the learning.
#  Uses      : stdlib only (dataclasses, math). NOTHING from warp2, and
#              deliberately no tensor library — this file is the arithmetic of
#              the schedule, which is testable exactly and on any machine.
#  Description:
#    The chunk translated into a weighting: the gradient average's half-life
#    held constant in TOKENS rather than in steps, so the same tokens produce
#    the same learning at any micro-batch size.
#  User intention (Andrew, 2026-08-31):
#    "nothing is done in chunks. Everything is done at a gradient that can be
#    weighted or done by exact mathematical principal for the situation… we
#    will have it take in data in a stream instead of in chunks."
# ============================================================================
"""Streaming rather than chunking, stated as arithmetic rather than as a habit.

The moving average inside every optimiser is already a continuous weighting
over the gradient stream. What makes a chunk a chunk is that its decay is
counted in STEPS, so halving the batch silently halves the memory the average
keeps. Counting the decay in tokens instead removes the chunk without removing
the average: `beta_new = beta_ref ** (batch_new / batch_ref)`.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import log

# The reference point the schedule is anchored to: a decay and the batch size
# it was chosen for. Anchoring is the whole mechanism — a decay with no batch
# size attached is a number that quietly means something different on every
# machine it is run on.
REFERENCE_BETA = 0.95
REFERENCE_BATCH = 512

# The narrowest and widest a derived decay may be. Not a preference: at one
# extreme the average keeps nothing and the "average" is the last gradient, and
# at the other it never forgets and stops tracking the thing it is averaging.
MIN_BETA = 1e-6
MAX_BETA = 1.0 - 1e-9


class Chunked(ValueError):
    """Raised when work is offered in chunks rather than as a stream.

    Intention: A REFUSAL, BECAUSE THE ALTERNATIVE IS SILENT. Gradient
    accumulation pays the memory for an accumulator while trading away
    optimiser steps, and it reintroduces exactly the step-counted decay this
    file exists to remove — but it does so while every number still looks
    reasonable. So it is refused by name at the call site.
    """


@dataclass(frozen=True)
class Schedule:
    """A decay, the batch it is for, and how far back it actually remembers."""

    beta: float
    batch: int
    half_life_tokens: float
    why: str


# Intention: THE TRANSLATION, and it is one line because it is one idea. A
# decay of `beta` at batch `B` keeps a half-life of `-B*ln2/ln(beta)` tokens;
# holding that fixed while the batch changes gives `beta ** (new/ref)`.
def beta_for(batch: int, reference_beta: float = REFERENCE_BETA,
             reference_batch: int = REFERENCE_BATCH) -> float:
    wanted = max(1, int(batch))
    anchor = max(1, int(reference_batch))
    base = min(MAX_BETA, max(MIN_BETA, float(reference_beta)))
    return min(MAX_BETA, max(MIN_BETA, base ** (wanted / anchor)))


# Intention: how many tokens back the average still remembers half of. This is
# the quantity that is held constant, so it is the one a person should be shown
# — a decay is an implementation detail of it.
def half_life_tokens(beta: float, batch: int) -> float:
    # Intention: NO INFINITE BRANCH — the clamp makes `beta >= 1` unreachable,
    # and unreachable code is a claim nothing can check. A decay held below 1
    # always has a finite half-life; at the ceiling it is merely enormous.
    kept = min(MAX_BETA, max(MIN_BETA, float(beta)))
    return -(max(1, int(batch)) * log(2.0)) / log(kept)


# Intention: the whole schedule for a batch size, with the half-life computed
# rather than asserted, so a caller can see that the thing meant to be constant
# actually is.
def schedule(batch: int, reference_beta: float = REFERENCE_BETA,
             reference_batch: int = REFERENCE_BATCH) -> Schedule:
    beta = beta_for(batch, reference_beta, reference_batch)
    life = half_life_tokens(beta, batch)
    return Schedule(beta=beta, batch=max(1, int(batch)),
                    half_life_tokens=round(life, 6),
                    why=(f"decay {beta:.6f} at batch {max(1, int(batch))} keeps the "
                         f"same {life:.1f}-token memory as {reference_beta} at "
                         f"batch {reference_batch}"))


# Intention: the weight the average still gives a gradient seen `tokens_ago`.
# Expressed in TOKENS and not in steps, which is the entire point — the same
# question asked of two batch sizes must get the same answer.
def weight_after(tokens_ago: float, beta: float, batch: int) -> float:
    life = half_life_tokens(beta, batch)
    return 2.0 ** (-max(0.0, float(tokens_ago)) / life)


# Intention: whether two schedules remember the same thing. Compared on the
# half-life rather than on the decay, because two decays that differ are
# supposed to differ — it is the memory behind them that must not.
def equivalent(left: Schedule, right: Schedule, tolerance: float = 1e-6) -> bool:
    spread = abs(left.half_life_tokens - right.half_life_tokens)
    scale = max(1.0, abs(left.half_life_tokens))
    return (spread / scale) <= float(tolerance)


# Intention: THE REFUSAL. Accumulating gradients across micro-batches to
# simulate a larger one is the chunk coming back in disguise, and it was
# measured to be the worse trade — the accumulator's memory is paid for while
# the optimiser steps it would have bought are given away.
def accumulate(steps: int) -> None:
    raise Chunked(
        f"gradient accumulation over {steps} steps reintroduces the chunk this "
        f"module exists to remove; use the smallest batch that saturates the "
        f"machine and let beta_for carry the weighting")


# Intention: the layers that cannot survive a stream, named so the refusal is
# specific. Batch-dependent normalisation is the one real casualty of a small
# batch: its statistics are computed across the batch, and across a batch of
# one they are meaningless. Layer and RMS normalisation are batch-independent
# by construction and are fine.
BATCH_DEPENDENT = ("batchnorm", "batch_norm", "syncbatchnorm", "batchnorm1d",
                   "batchnorm2d", "batchnorm3d")


# Intention: refuse a layer whose statistics need a batch, at the moment the
# model is described rather than at the moment the loss goes strange. A stream
# and a batch statistic cannot both be true.
def check_layers(layers) -> list:
    offending = [str(name) for name in layers
                 if str(name).lower().replace("-", "_") in BATCH_DEPENDENT]
    if offending:
        raise Chunked(
            f"batch-dependent normalisation cannot be fed by a stream: "
            f"{', '.join(offending)}; use layer or RMS normalisation")
    return list(layers)
