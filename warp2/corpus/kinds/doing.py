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
# ============================================================================
"""The file and the way the keeping is on now, said in state/corpus/kinds/doing.json."""
from __future__ import annotations

import os
import time
from pathlib import Path

from warp2.record.kept_file import write_kept

DOING = "doing.json"
NOTED_FROM = 1 << 20   # Intention: files of a megabyte or more are noted; smaller ones pass in moments


class Doing:
    """Intention: the one place that says which file and which way the keeping is on, for whoever looks."""

    def __init__(self, folder) -> None:
        """Intention: the note's place (the kinds folder) and nothing noted yet."""
        self.file = Path(folder) / DOING
        self.now = None

    def on(self, path, size: int, kind: str, phase: str) -> None:
        """Intention: a file begun - noted when it is big enough to take time; a small one clears the note's file
        name so a stale big one is not shown as current."""
        self.now = ({"file": str(path), "bytes": int(size), "kind": kind, "phase": phase,
                     "file_since": time.strftime("%Y-%m-%d %H:%M:%S")} if int(size) >= NOTED_FROM else None)

    def way(self, number, at: int, of: int) -> None:
        """Intention: the way about to be tried on the file now, said before it runs (it may never come back)."""
        if self.now is None:
            return
        self.now.update({"way": number, "way_at": at + 1, "ways": of,
                         "way_since": time.strftime("%Y-%m-%d %H:%M:%S")})
        self._write("working")

    def ended(self) -> None:
        """Intention: the turn's keeping ended - said, so the note is not read as work still going on."""
        self.now = None
        self._write("ended")

    def _write(self, state: str) -> None:
        """Intention: the note written whole; a note that cannot be written never stops the keeping."""
        try:
            write_kept(self.file, {"state": state, "pid": os.getpid(), "at": time.strftime("%Y-%m-%d %H:%M:%S"),
                                   **(self.now or {})}, indent=1)
        except OSError:  # fault: ok the note is for looking; the keeping goes on without it
            pass
