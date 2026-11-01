# Pathway: Eye / concept cascade / observational phase timing.
# Used by: concept_cycle.py; picture_device.cascade_size reads snapshot().
# Uses: stdlib contextlib, time, uuid only; never a model, device or dataset.
# Intention: measure the running image's host time without changing its learning.
"""Per-cascade host wall time; completed calls and the current call stay separate."""
from contextlib import contextmanager
import time
import uuid


class CascadeTiming:
    """Publish immutable snapshots so the size thread cannot see half an update."""

    def __init__(self, clock=None):
        """Intention: a fresh identity and clock for this cascade, not a model revision."""
        self.cascade_id = uuid.uuid4().hex
        self._clock = clock if clock is not None else time.perf_counter
        self._state = ({}, {}, None)

    @contextmanager
    def measure(self, phase):
        """Intention: include failed calls' elapsed time and preserve their exception."""
        started = self._clock()
        seconds, calls, previous = self._state
        self._state = (seconds, calls, (phase, started))
        try:
            yield
        finally:
            elapsed = max(0.0, self._clock() - started)
            seconds, calls, _ = self._state
            seconds, calls = dict(seconds), dict(calls)
            seconds[phase] = seconds.get(phase, 0.0) + elapsed
            calls[phase] = calls.get(phase, 0) + 1
            self._state = (seconds, calls, previous)

    def snapshot(self):
        """Intention: a long call is visible before it returns; never synchronize CUDA."""
        seconds, calls, active = self._state
        return {"cascade_id": self.cascade_id, "clock": "host_perf_counter",
                "completed_seconds": dict(seconds), "calls": dict(calls),
                "current_phase": active[0] if active else None,
                "current_elapsed_seconds": max(0.0, self._clock() - active[1]) if active else 0.0}
