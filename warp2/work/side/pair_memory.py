# WARP2/warp2/work/side/pair_memory.py
# Pathway   : picture child / observation-only process-memory boundaries.
# Used by   : picture_device.py; ConceptCycle strength calls; isolated tests.
# Uses      : control/inside.py, record/swallowed.py; stdlib contextlib and time.
# Description: two scalar process counter readings around one strength call.
# User intention: standing hourly memory investigation; measure and store only,
# without retaining tensors, loading models, or restarting active work.
"""Two process samples around one pair call; never allocator peaks or ownership."""
from contextlib import contextmanager
import math
import os
from pathlib import Path
import sys
import time

from warp2.control.inside import _process_memory
from warp2.record.swallowed import noted


def _sample():
    """Read only this process's small counters, with missing values left unknown."""
    try:
        raw = _process_memory()
        return {key: raw[key] for key in ("private_mb", "working_mb")
                if type(raw.get(key)) in (int, float) and math.isfinite(raw[key])}
    except Exception as exc:
        noted("pair_memory.sample", exc)
        return {}


@contextmanager
def observe_pair_strength(home, cascade_id, cycle, pair, inputs):
    """Measure matching active-trial calls only, preserving results and exceptions.

    A maximum of two boundary samples can miss a transient allocation entirely.
    It is process memory, not bytes owned by this pair. No model is read twice.
    """
    active = None
    try:
        device = sys.modules.get("warp2.work.side.picture_device")
        candidate = getattr(device, "_CASCADE_OBSERVER", None)
        if candidate is not None and home is not None and cascade_id:
            trial, mark, pid = candidate
            if pid == os.getpid() and Path(home).resolve() == trial.eye_home:
                active = (trial, mark)
        if active is not None:
            shape = [int(n) for n in inputs.shape]
            logical_bytes = int(inputs.numel()) * int(inputs.element_size())
            before_at = time.time()
            began = time.perf_counter()
            before = _sample()
    except Exception as exc:
        noted("pair_memory.begin", exc)
        active = None
    # The observer retains scalar metadata only, not a second input reference.
    inputs = None
    if active is None:
        yield
        return
    outcome = "raised"
    try:
        yield
        outcome = "returned"
    finally:
        try:
            after = _sample()
            after_at = time.time()
            elapsed = max(0.0, time.perf_counter() - began)
            values = [s["private_mb"] for s in (before, after) if "private_mb" in s]
            trial, mark = active
            trial._write({"event": "pair_memory_boundaries", "mark": mark,
                          "t": after_at, "cascade_id": str(cascade_id),
                          "cycle": int(cycle), "pair": str(pair), "outcome": outcome,
                          "input_shape": shape, "input_logical_bytes": logical_bytes,
                          "before": before, "after": after,
                          "before_at": before_at, "after_at": after_at,
                          "boundary_sample_count": 2, "private_sample_count": len(values),
                          "boundary_spacing_seconds": elapsed,
                          "spacing_scope": "host interval enclosing both counter reads and the call",
                          "boundary_private_max_mb": max(values) if values else None,
                          "scope": "process_memory_at_pair_call_boundaries",
                          "coverage": "two boundary samples only; not a transient peak or pair ownership"})
        except Exception as exc:
            noted("pair_memory.end", exc)
