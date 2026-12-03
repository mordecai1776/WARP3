# WARP3/warp2/record/child_startup.py
# Pathway   : warp2/record/child_startup.py
# Used by   : supervisor.py, warp2/work/side/picture_child.py, warp2/ask/picture_round.py.
# Uses      : kept_file.py; stdlib contextvars, os, pathlib, time, uuid.
# Description: Keep the first actual startup boundaries under one spawned-child identity.
# User intention: Andrew (2026-11-09): work uses measured compute; nothing unmeasured is a number.
"""Passive picture-startup boundaries, persisted before a child can lose them."""
from contextvars import ContextVar
import os
from pathlib import Path
import time
import uuid

from warp2.record.kept_file import write_kept


_CURRENT = ContextVar("picture_child_startup", default=None)
_STAGES = ("parent_spawn", "child_entry", "eye_ready", "first_part")


class ChildStartup:
    """Intention: one pickleable identity shared by a parent and its spawned child.

    Construction is not a measurement. The parent stamps and flushes immediately before
    Process.start; spawn_to_entry includes that flush, serialization and child imports.
    Entry is the supervisor child's entry, before its setup and target call. Eye-ready
    means the picture model has returned from its loader. First-part means the named
    PictureRound part callable is about to run, after admission and retirement setup.
    Each mark is flushed atomically; after spawn only the child writes this unique file.
    """

    def __init__(self, state):
        """Intention: establish identity without claiming the child has started."""
        self.relative_path = f"diagnostics/picture_startup/{uuid.uuid4().hex}.json"
        self.path = Path(state) / self.relative_path
        self.events = {stage: None for stage in _STAGES}

    def mark(self, stage, detail=None):
        """Intention: retain the first observed boundary, including its process and both clocks."""
        if self.events[stage] is not None:
            return
        self.events[stage] = {"monotonic": time.monotonic(), "wall_time": time.time(),
                              "pid": os.getpid(), "detail": detail}
        write_kept(self.path, self.kept())

    def kept(self):
        """Intention: measured intervals only; absent endpoints stay unknown."""
        seconds = {}
        for name, before, after in (
                ("spawn_to_entry", "parent_spawn", "child_entry"),
                ("entry_to_eye", "child_entry", "eye_ready"),
                ("entry_to_part", "child_entry", "first_part"),
                ("spawn_to_part", "parent_spawn", "first_part")):
            a, b = self.events[before], self.events[after]
            seconds[name] = b["monotonic"] - a["monotonic"] if a is not None and b is not None else None
        return {"relative_path": self.relative_path, "events": dict(self.events), "seconds": seconds}

    def __enter__(self):
        """Intention: picture-round hooks only report within the measured practice child."""
        self._token = _CURRENT.set(self)
        return self

    def __exit__(self, *exc):
        """Intention: restore the context even when the body fails."""
        _CURRENT.reset(self._token)
        del self._token


def note_stage(stage, detail=None):
    """Intention: observe actual picture work without forcing any model load or part execution."""
    current = _CURRENT.get()
    if current is not None:
        current.mark(stage, detail)


def note_target_stage(target, stage):
    """Intention: optional supervisor observation, importing no picture model in the parent."""
    recording = getattr(target, "child_startup", None)
    if isinstance(recording, ChildStartup):
        recording.mark(stage)
