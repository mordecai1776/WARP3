# WARP3/warp2/pieces_book/timing.py
# Pathway   : warp2/pieces_book/timing.py
# Used by   : warp2/pieces_book/{warp_turn,by_cut,run,parts}.py.
# Uses      : warp2/record/kept_file.py; stdlib contextlib, contextvars, os, pathlib, time, uuid.
# Description: Passive, nested stage timings for one pieces-book turn, flushed at every reached boundary.
# User intention: Andrew (2026-11-09) requires measured compute; an unallocated remainder is not a measured stage.
"""Keep stage boundaries without changing cuts, mining, streams or the turn's clock."""
from contextlib import contextmanager
from contextvars import ContextVar
import os
from pathlib import Path
import time
import uuid

from warp2.record.kept_file import write_kept


_CURRENT = ContextVar("pieces_book_timing", default=None)


def _point():
    """Intention: both clocks at an actual observation boundary."""
    return {"monotonic": time.monotonic(), "wall_time": time.time()}


class TimedTurn:
    """Intention: one process's turn and its reached stages, in a unique diagnostic file.

    Parent indexes describe nesting: the intervals overlap and must not be summed as
    separate work. Their duration includes diagnostic flush overhead. Unreached stages
    have no event; unfinished stages have no end or duration. Each process owns its file.
    """

    def __init__(self, state):
        """Intention: establish an identity, without measuring work at construction."""
        self.relative_path = f"diagnostics/pieces_book_turns/{uuid.uuid4().hex}.json"
        self.path = Path(state) / self.relative_path
        self.events = []
        self.stack = []
        self.observed = set()

    def kept(self):
        """Intention: a JSON-ready record of only the boundaries actually reached."""
        return {"relative_path": self.relative_path, "events": self.events}

    def flush(self):
        """Intention: retain reached boundaries even if the turn later fails or is cut."""
        write_kept(self.path, self.kept())

    def __enter__(self):
        """Intention: helper hooks observe only work inside this turn's context."""
        self._token = _CURRENT.set(self)
        return self

    def __exit__(self, *exc):
        """Intention: restore the context even on a failed keep."""
        _CURRENT.reset(self._token)
        del self._token


def first_observation(name):
    """Intention: observe an actual first call once per measured turn, never by making a warm-up call."""
    recording = _CURRENT.get()
    if recording is None or name in recording.observed:
        return False
    recording.observed.add(name)
    return True


@contextmanager
def phase(stage, detail=None):
    """Intention: record a real call boundary; absent observation leaves ordinary helper callers alone."""
    recording = _CURRENT.get()
    if recording is None:
        yield
        return
    index = len(recording.events)
    event = {"stage": stage, "detail": detail, "pid": os.getpid(),
             "parent": recording.stack[-1] if recording.stack else None,
             "start": _point(), "end": None, "seconds": None, "error": None}
    recording.events.append(event)
    recording.stack.append(index)
    recording.flush()
    try:
        yield
    except BaseException as exc:
        event["error"] = {"type": type(exc).__name__, "message": str(exc)}
        raise
    finally:
        event["end"] = _point()
        event["seconds"] = event["end"]["monotonic"] - event["start"]["monotonic"]
        recording.stack.pop()
        recording.flush()
