# WARP3/warp2/corpus/kinds/doing.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/corpus/kinds/doing.py
#  Used by   : warp2/corpus/kinds/keep.py (KindsTurn, _kept_one - each file
#              and each way tried on it); tests/.
#  Uses      : warp2/record/kept_file.py (write_kept - never a torn file);
#              (stdlib) os, time, pathlib.
#  Description:
#    WHAT THE KEEPING OF FILES IS DOING NOW, SAID IN A FILE. Before each way
#    is tried on a file of a megabyte or more, state/corpus/kinds/doing.json
#    says which file (its path and bytes), which way (its number, and which
#    of how many), the process, and since when. When the turn ends it says
#    so. One way on one whole file is the unit that has no clock inside it:
#    when a turn runs past its time, or its memory grows, this file names
#    the file and the way at fault without stopping the process or guessing.
#    Small files are not noted - they pass in moments, and a note for each
#    would be a disk write for every small file in the state.
#  User intention (Andrew, 2026-11-14 22:25): "a system to look for
#    nondehydrated things and dehydrates them and puts them in the smaller
#    kg". Asked for by Codex 760 (carried by Muse 3009): the dehydration
#    child held 22 GB and did not stop when asked, and nothing said which
#    file or way it was on. BUILD_LOG 2565.
#    BUILD_LOG 2688 (Codex 803, Grok 1000): each way's memory is read as it
#    starts and ends; a way that grew it by half a gigabyte or more leaves a
#    line in state/corpus/kinds/doing_growth.jsonl that outlives the turn.
# ============================================================================
"""The file and the way the keeping is on now, said in state/corpus/kinds/doing.json."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

from warp2.record.kept_file import write_kept

DOING = "doing.json"
NOTED_FROM = 1 << 20   # Intention: files of a megabyte or more are noted; smaller ones pass in moments
# Intention (BUILD_LOG 2688; Codex 803 / Grok 1000 via Muse 3172/3174): the ways that grew the process's memory, a
# line each, kept on disk after the turn ends - so a 26 GB turn names its file and way afterwards, not only while
# it runs. Only growth of half a gigabyte or more is written: the small ways pass without a line.
GREW = "doing_growth.jsonl"
GREW_NOTED = 512 << 20
_MB = 1 << 20


def own_memory():
    """Intention: this process's own memory now and the most it has held since it began, in bytes: (private, peak);
    either None when it cannot be read. On Windows the peak is the peak commit (peak_pagefile), which only rises -
    so a way during which it rose is the way that took the memory, even if it gave it back before it returned."""
    try:
        import psutil
        info = psutil.Process(os.getpid()).memory_info()
    except Exception:  # fault: ok - the note is for looking; a machine that cannot be read is noted without memory
        return None, None
    private = getattr(info, "private", None) or getattr(info, "vms", None)
    peak = getattr(info, "peak_pagefile", None) or getattr(info, "peak_wset", None)
    return (int(private) if private else None), (int(peak) if peak else None)


class Doing:
    """Intention: the one place that says which file and which way the keeping is on, for whoever looks."""

    def __init__(self, folder, memory=own_memory, clock=time.monotonic) -> None:
        """Intention: the note's place (the kinds folder) and nothing noted yet; how memory is read and time is told
        can be given by a test."""
        self.file = Path(folder) / DOING
        self.grew = Path(folder) / GREW
        self.memory, self.clock = memory, clock
        self.now = None
        self.open = None

    def on(self, path, size: int, kind: str, phase: str) -> None:
        """Intention: a file begun - noted when it is big enough to take time; a small one clears the note's file
        name so a stale big one is not shown as current. The way before it, on the last file, has ended."""
        self._close_way()
        self.now = ({"file": str(path), "bytes": int(size), "kind": kind, "phase": phase,
                     "file_since": time.strftime("%Y-%m-%d %H:%M:%S")} if int(size) >= NOTED_FROM else None)

    def way(self, number, at: int, of: int) -> None:
        """Intention: the way about to be tried on the file now, said before it runs (it may never come back), with
        the process's memory as it starts; the way before it has ended."""
        self._close_way()
        if self.now is None:
            return
        private, peak = self.memory()
        self.now.update({"way": number, "way_at": at + 1, "ways": of,
                         "way_since": time.strftime("%Y-%m-%d %H:%M:%S"),
                         "private_mb": _mb(private), "peak_mb": _mb(peak)})
        self.open = {"private": private, "peak": peak, "began": self.clock(), **self.now}
        self._write("working")

    def ended(self) -> None:
        """Intention: the turn's keeping ended - said, so the note is not read as work still going on."""
        self._close_way()
        self.now = None
        self._write("ended")

    def _close_way(self) -> None:
        """Intention (BUILD_LOG 2688): the way that was running has come back - when the process's memory (its peak
        if known, else its own memory now) grew by half a gigabyte or more while it ran, one line says which file,
        which way, how long, and the memory before and after."""
        was, self.open = self.open, None
        if was is None:
            return
        private, peak = self.memory()
        # Intention (2689): a lifetime peak can stay flat while a later way takes substantial private memory.
        # Keep either observed increase; a transient allocation is still caught by the peak when it rises.
        increases = [after - before for before, after in ((was["peak"], peak), (was["private"], private))
                     if before is not None and after is not None]
        growth = max(increases, default=0)
        if growth < GREW_NOTED:
            return
        line = {"at": time.strftime("%Y-%m-%d %H:%M:%S"), "pid": os.getpid(),
                **{key: was[key] for key in ("file", "bytes", "kind", "phase", "way", "way_at", "ways", "way_since")},
                "seconds": round(self.clock() - was["began"], 1), "grew_mb": _mb(growth),
                "private_mb_before": _mb(was["private"]), "private_mb_after": _mb(private),
                "peak_mb_before": _mb(was["peak"]), "peak_mb_after": _mb(peak)}
        try:
            with open(self.grew, "a", encoding="utf-8") as out:
                out.write(json.dumps(line) + "\n")
        except OSError:  # fault: ok the line is for looking; the keeping goes on without it
            pass

    def _write(self, state: str) -> None:
        """Intention: the note written whole; a note that cannot be written never stops the keeping."""
        try:
            write_kept(self.file, {"state": state, "pid": os.getpid(), "at": time.strftime("%Y-%m-%d %H:%M:%S"),
                                   **(self.now or {})}, indent=1)
        except OSError:  # fault: ok the note is for looking; the keeping goes on without it
            pass


def _mb(value):
    """Intention: bytes as whole megabytes for the note; None stays None."""
    return None if value is None else int(value) // _MB
