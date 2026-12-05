# WARP3/warp2/room/odd_job_trace.py
# Pathway: WARP3/warp2/room/odd_job_trace.py
# Used by: warp2/work/card_beat.py, tests.
# Uses: warp2/record/journal.py, warp2/record/resume.py; hashlib, marshal, functools, os, sys, threading, pathlib.
# Description: one diagnostic lane per process, all scheduler outcomes with their same-decision explanation.
# User intention: Andrew's authorized hourly worker audit; relay643/644 requires observed decisions, not guessed causes.
"""Scheduler observations, separate from execution receipts and production training."""
from functools import lru_cache
import hashlib
import marshal
import os
from pathlib import Path
import sys
import threading

from warp2.record.journal import Journal
from warp2.record.resume import this_process


def _build():
    """Intention: the Python build and options next to the hash, so a mismatch from a different
    interpreter can be told apart from changed scheduling (Codex 647 via muse-2551)."""
    flags = {name: getattr(sys.flags, name) for name in dir(sys.flags)
             if not name.startswith("_") and isinstance(getattr(sys.flags, name), int)}
    return {"python": sys.version, "python_implementation": sys.implementation.name,
            "python_executable": sys.executable, "python_flags": flags}


def _code_place(look):
    """Intention: where the loaded code object says it came from (file, first line, name),
    kept beside the hash; a file/line move changes the hash without changing the decision."""
    code = look.__code__
    return {"look_code_file": code.co_filename, "look_code_firstlineno": code.co_firstlineno,
            "look_code_name": getattr(code, "co_qualname", code.co_name)}


class Trace:
    """Intention: a single-writer diagnostic lane using the journal's existing byte/segment policy."""

    def __init__(self, state, look, origin="natural"):
        """Intention: bind evidence to the loaded callable, not the file currently on disk."""
        self.lane = Journal(Path(state) / "room" / "looks" / f"{os.getpid()}.jsonl")
        self.origin = origin
        self.identity = {"process": this_process(), **_build(), **_code_place(look),
                         "look_code_sha256": hashlib.sha256(marshal.dumps(look.__code__)).hexdigest()}
        self.implementation_seq = None
        self.lock = threading.Lock()

    def __call__(self, decision):
        """Intention: the loaded implementation once, then every look, with unknown values intact."""
        with self.lock:
            if self.implementation_seq is None:
                row = self.lane.append({"kind": "implementation", "origin": self.origin, **self.identity})
                self.implementation_seq = row["seq"]
            return self.lane.append({"kind": "look", "origin": self.origin,
                                     "implementation_seq": self.implementation_seq, "decision": decision})


@lru_cache(maxsize=None)
def _trace(state, look):
    """Intention: retain the chain head for each state/callable used by this process, without re-reading each beat."""
    return Trace(state, look)


def write_look(state, look, decision):
    """Intention: lazily open the lane inside look's diagnostic-error boundary, never before its decision."""
    return _trace(str(Path(state).resolve()), look)(decision)
