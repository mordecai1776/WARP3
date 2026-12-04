# WARP3/warp2/house/asking_now.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/asking_now.py
#  Used by   : warp2/house/client.py (each ask, as it is sent and as it ends),
#              warp2/make/judges.py (the panel: who has been asked, who is
#              being asked, who is still to be asked).
#  Uses      : warp2/record/kept_file.py (write_kept - never a torn file);
#              stdlib os, time.
#  Description:
#    WHAT IS BEING ASKED RIGHT NOW, WRITTEN DOWN WHILE IT IS ASKED.
#    AskingNow: one file per asking process, state/house/asking/<pid>.json -
#    the house request id in flight, the door, the model, since when; when the
#    answer comes (or fails) the same file says it ended, how, and after how
#    many seconds. PanelNow: one file per judging process,
#    state/work/judging_now/<pid>.json - what is judged (its target), the
#    whole panel, who has been heard, who is being asked now, who is left.
#    Read together, an audit tells ONE LONG REQUEST (the same request id for a
#    long time) from MANY SLOW JUDGES (the id changing, the panel moving on),
#    and sees what work of the panel is left. Nothing here marks any work
#    done: a file is marked judged only by its own sweep, after its verdict.
#    A note that cannot be written never stops the ask. (BUILD_LOG 2612.)
#  User intention (Andrew, 2026-10-16): "get everything in working order."
#    Relay: Codex 773 via Muse 3065 (2026-12-04): "Can the sweep's progress
#    record name the active house request ID and remaining panel work, so the
#    next audit can tell one long request from many slow judges".
# ============================================================================
"""What is being asked right now: the house request in flight, and the panel's work left."""
from __future__ import annotations

import os
import time
from pathlib import Path

from warp2.record.kept_file import write_kept


def _stamp(at: float) -> str:
    """Intention: a time a person reads, in the machine's own clock."""
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(at))


def _write(file: Path, value: dict) -> bool:
    """Intention: the note written whole; False when it could not be (the ask goes on all the same)."""
    try:
        write_kept(file, value, indent=1)
        return True
    except OSError:  # fault: ok - a note that cannot be written never stops the ask it describes
        return False


class AskingNow:
    """The house ask this process has in flight."""

    def __init__(self, state, clock=time.time) -> None:
        """Intention: where this process writes its ask; `clock` is time.time unless a test gives its own."""
        self.file = Path(state) / "house" / "asking" / f"{os.getpid()}.json"
        self.clock, self.note = clock, {}

    def sent(self, request_id: str, door: str, model: str) -> bool:
        """Intention: the ask is named as it is sent - its id, door, model and since when."""
        now = self.clock()
        self.note = {"pid": os.getpid(), "request_id": str(request_id), "door": str(door), "model": str(model),
                     "since": now, "since_text": _stamp(now), "ended": None}
        return _write(self.file, self.note)

    def ended(self, outcome: str) -> bool:
        """Intention: the same ask said ended - how (answered, cut, or the error), and after how long."""
        if not self.note:
            return False
        now = self.clock()
        self.note = dict(self.note, ended=now, ended_text=_stamp(now), outcome=str(outcome),
                         seconds=round(now - float(self.note["since"]), 3))
        return _write(self.file, self.note)


class PanelNow:
    """The panel judging one thing in this process: heard, asking, left."""

    def __init__(self, state, target: str, level: str, panel: list, clock=time.time) -> None:
        """Intention: one panel's note; no state (a judge with no state folder) writes nothing."""
        self.file = None if state is None else Path(state) / "work" / "judging_now" / f"{os.getpid()}.json"
        self.clock = clock
        began = clock()
        self.note = {"pid": os.getpid(), "target": str(target), "level": str(level), "panel": [str(m) for m in panel],
                     "heard": [], "passed_over": [], "asking": "", "left": [str(m) for m in panel],
                     "since": began, "since_text": _stamp(began), "done": False}

    def _save(self) -> bool:
        """Intention: the note as it stands now."""
        if self.file is None:
            return False
        self.note["at"] = self.clock()
        return _write(self.file, self.note)

    def asking(self, model: str) -> bool:
        """Intention: the judge being asked now leaves the list of those left."""
        model = str(model)
        self.note["asking"] = model
        self.note["left"] = [m for m in self.note["left"] if m != model]
        return self._save()

    def heard(self, model: str) -> bool:
        """Intention: the judge being asked has answered (or could not be asked); nobody is asked now."""
        model = str(model)
        self.note["heard"].append(model)
        self.note["asking"] = ""
        return self._save()

    def passed_over(self, model: str) -> bool:
        """Intention: a judge the settled verdict did not need to ask is not work left."""
        model = str(model)
        self.note["passed_over"].append(model)
        self.note["left"] = [m for m in self.note["left"] if m != model]
        return self._save()

    def done(self) -> bool:
        """Intention: the panel's verdict is in."""
        self.note.update(done=True, asking="", left=[])
        return self._save()
