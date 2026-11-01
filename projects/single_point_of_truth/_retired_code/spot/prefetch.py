# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/prefetch.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/prefetch.py
#  Used by   : train.py (the inner training loop), tests.
#  Uses      : numpy, concurrent.futures; spot/compose.py.
#  Description:
#    THE BATCH FEEDER — builds each step's canvases AHEAD of the step that
#    needs them, on worker threads, so canvas generation stops being the thing
#    the GPU waits for.
#
#    WHY IT EXISTS. The void used to be one call to `uniform()` and cost
#    nothing. It is now a mixture of several generator families per canvas
#    (FFT spectra, fractal octaves, Voronoi cells) — deliberately, because a
#    cheap void was the shortcut the model was solving instead of the picture.
#    Measured cost: 11 ms per 192x192 canvas, which at batch 4 caps the run at
#    ~8.6 steps/s of DATA ALONE regardless of how fast the GPU is. Over a week
#    that is the difference between topping out near 10^6 steps and running
#    well past it, and depth past the grok point is the whole point of the
#    ladder. So the fix belongs here, not in a weaker void.
#
#    WHY THREADS ARE SAFE HERE — AND WHY THIS DOES NOT BREAK THE DETERMINISM
#    LAW. Every canvas is a PURE FUNCTION of (seed, counter, stream): nothing
#    is drawn from a shared, advancing generator, so no two workers can race
#    for the "next" random number and there is no order in which they must run.
#    Batch k is the same bytes whether it was built by one thread or six, now
#    or three steps early. The test that guards this asserts exactly that,
#    byte for byte, against the serial path. numpy releases the GIL inside the
#    array work, so the threads do overlap for real: measured 34.7 -> 58.8
#    canvas-pairs/s on two cores, and it scales with the cores available.
#
#    ADAPTIVE, NOT CAPPED. Worker count derives from the machine rather than a
#    hardcoded number, and a box with one usable core falls back to the plain
#    serial path — same code, no queue, no threads. The queue depth is likewise
#    derived from the worker count. Nothing here is a limit the user has to
#    know about.
#
#    DELIBERATELY NOT IN SpotConfig. `cfg.sha256()` names the run directory, so
#    anything added to the config invalidates resume. Worker count is a
#    property of the MACHINE, not of the experiment — two boxes must produce
#    the same run. It is read from the environment (SPOT_PREFETCH) instead, so
#    tuning it never orphans a checkpoint.
#  User intention (Andrew 2026-07-25):
#    Chose "add prefetch first" over starting the week-long run, to buy back
#    the depth the mixed void cost. The run must still hit well beyond the grok
#    point, and every result must stay replayable.
# ============================================================================
from __future__ import annotations

import os
from collections import deque
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from spot import compose

# The stride between one step's counters and the next. Kept here so the feeder
# and any serial fallback cannot drift apart — they must index identically.
COUNTER_STRIDE = 100003


def resolve_workers(requested=None) -> int:
    """How many builder threads to use. 0/1 means run serially.

    Derived from the machine, overridable by SPOT_PREFETCH for a box where the
    default is wrong.

    MEASURED, not reasoned. The first rule here was `cores - 1`, to "leave a
    core for the trainer" — which on a 2-core box resolves to 1, and 1 worker
    takes the serial path, so prefetch silently did nothing at all: 9.57 vs
    9.64 steps/s. `cores` measured 14.77 steps/s (1.54x) on that same box.
    Leaving a core spare is the wrong instinct here because both sides release
    the GIL and spend their time in native code, so they interleave rather than
    fight. Oversubscribing does cost: 4 and 6 workers on 2 cores fell back to
    1.42x and 1.32x. `cores` is the measured peak.
    """
    if requested is None:
        env = os.environ.get("SPOT_PREFETCH", "").strip()
        if env:
            try:
                requested = int(env)
            except ValueError:
                requested = None
    if requested is None:
        requested = os.cpu_count() or 1
    return max(0, int(requested))


class BatchFeeder:
    """Yields (canvases, target_maps) for consecutive steps, built ahead.

    Constructed with the step the loop is about to start at; `next_batch()` is
    called once per step, in order. That ordering is what lets the feeder run
    ahead without needing to know anything about the training loop.
    """

    def __init__(self, truth_array, cfg, batch_size, start_step,
                 workers=None, depth=None):
        self.ta = truth_array
        self.cfg = cfg
        self.B = int(batch_size)
        self.step = int(start_step)
        self.workers = resolve_workers(workers)
        # HOW FAR AHEAD TO RUN — bounded by MEMORY, not just by a count.
        #
        # workers + 2 keeps every worker busy across a consumer stall. But a
        # queued batch is 2B canvases, and once the capacity probe starts
        # handing out batches of 128 or 256 that is 113-226 MB PER QUEUED
        # BATCH: a fixed depth of ten would quietly hold gigabytes of RAM to
        # feed a GPU that is already full. So the depth also has to fit a byte
        # budget, and at large batch it shrinks to the minimum of 2 — which
        # costs nothing, because at that size one batch already takes long
        # enough to build that running far ahead buys no overlap.
        if depth is not None:
            self.depth = int(depth)
        else:
            px = int(getattr(cfg, "image_size", 64)) * \
                max(1, int(getattr(cfg, "aug_context_canvas_multiplier", 1)))
            per_batch = 2 * self.B * int(getattr(cfg, "channels", 3)) * px * px * 4
            budget = float(getattr(cfg, "prefetch_bytes", 512e6))
            self.depth = max(2, min(self.workers + 2,
                                    int(budget // max(1, per_batch))))
        self._ex = ThreadPoolExecutor(self.workers) if self.workers > 1 else None
        self._q: deque = deque()

    # -- the actual work, identical in both paths -------------------------
    def build(self, step: int):
        """Build one step's batch. Pure function of `step` — this is the whole
        reason threads are safe, so it must stay free of shared state."""
        base = step * COUNTER_STRIDE
        pos = [compose.positive(self.ta, self.cfg, base + j, "pos")
               for j in range(self.B)]
        neg = [compose.negative(self.cfg, base + j, "neg")
               for j in range(self.B)]
        canvases = np.stack([c for c, _ in pos] + [c for c, _ in neg])
        tmaps = np.stack([compose.target_map(m) for _, m in pos]
                         + [compose.target_map(m) for _, m in neg])
        return canvases, tmaps

    # -- consumer ---------------------------------------------------------
    def _fill(self):
        while len(self._q) < self.depth:
            self._q.append((self.step, self._ex.submit(self.build, self.step)))
            self.step += 1

    def next_batch(self):
        """The next step's (canvases, target_maps), in order."""
        if self._ex is None:                       # serial fallback, one core
            out = self.build(self.step)
            self.step += 1
            return out
        self._fill()
        _step, fut = self._q.popleft()
        return fut.result()                        # a worker error surfaces here

    def close(self):
        """Drop pending work and release the threads. Safe to call twice."""
        if self._ex is not None:
            for _step, fut in self._q:
                fut.cancel()
            self._q.clear()
            self._ex.shutdown(wait=False, cancel_futures=True)
            self._ex = None

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        self.close()
        return False
