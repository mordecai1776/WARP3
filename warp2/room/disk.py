# WARP3/warp2/room/disk.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/disk.py
#  Used by   : warp2/work/side/turns.py (SideTurns._run measures each step's
#              disk; SideTurns._fits_the_room leaves out a step the disk cannot
#              hold now), warp2/room/tests/.
#  Uses      : shutil.disk_usage (the drive's own answer), threading,
#              warp2/record/kept_file.py (the record read and written whole).
#  Description:
#    HOW MUCH OF THE DRIVE A STEP TAKES, AND WHETHER IT FITS NOW. While a step
#    runs, the free bytes of the drive the state is on are looked at once a
#    second; the most the free bytes fell below where they started is what the
#    step took. That is kept per step (state/room/disk_taken.json). A step that
#    took more than is free now does not take a turn until the drive has room
#    again; a step never measured is tried and measured. No size is chosen
#    anywhere: what is free is the drive's own answer and what a step needs is
#    what it took last time.
#  User intention (Andrew, 2026-11-29 19:00): "it should adapt to what is there
#    with what it is doing". Measured 2026-12-10/11 (BUILD_LOG 2868): C: full;
#    assemble_webs grew webs.sqlite3 by about 17 MB a minute with 55 MB left,
#    and teach_eye_what_models_did lost 1,447 s of work to "no space left"
#    (OSError 28) - work started that the drive could not hold.
# ============================================================================
"""What each step takes of the drive, and which steps the drive can hold now."""
from __future__ import annotations

import shutil
import threading
import time
from pathlib import Path

from warp2.record.kept_file import UnreadableKept, read_kept, write_kept

FILE = "room/disk_taken.json"


def free_bytes(state) -> int | None:
    """Intention: the free bytes of the drive the state folder is on, or None when the drive will not say."""
    try:
        return int(shutil.disk_usage(str(state)).free)
    except OSError:  # fault: ok - None is "the drive will not say"; fits_the_disk then leaves every step in
        return None


class DiskTaken:
    """Intention: the kept record of what each step took of the drive, read and written whole."""

    def __init__(self, state) -> None:
        """Intention: the record beside the state's other room records."""
        self.path = Path(state) / FILE

    def read(self) -> dict:
        """Intention: {verb: {"took": bytes, ...}}; no record yet is an empty one (every step is tried). BUILD_LOG 2871:
        read through warp2/record/kept_file.py - an unreadable record is left as it is and said (UnreadableKept), and
        fits_the_disk's caller then leaves every step in."""
        got = read_kept(self.path, {})
        return got if isinstance(got, dict) else {}

    def took(self, verb: str) -> int | None:
        """Intention: the bytes this step took last time it was measured, or None if never measured."""
        one = self.read().get(verb)
        if isinstance(one, dict) and isinstance(one.get("took"), (int, float)):
            return int(one["took"])
        return None

    def keep(self, verb: str, measure: dict) -> None:
        """Intention: this step's newest measure kept; a drive too full to keep it is said by the caller's error."""
        record = self.read()
        record[verb] = measure
        write_kept(self.path, record, indent=1, sort_keys=True)   # BUILD_LOG 2871: whole, never a torn record


class DiskWatch:
    """Intention: a step's run watched for the most it took of the drive; kept when the run ends."""

    def __init__(self, state, verb: str, look=None, every: float = 1.0) -> None:
        """Intention: `look` is the free-bytes reading (the drive's own by default); `every` the seconds between looks."""
        self.state, self.verb, self.every = state, verb, float(every)
        self.look = look if look is not None else (lambda: free_bytes(state))
        self.start = self.lowest = None
        self._done = threading.Event()
        self._thread = None

    def _see(self) -> None:
        """Intention: one look; the lowest free seen is kept."""
        now = self.look()
        if now is not None and (self.lowest is None or now < self.lowest):
            self.lowest = now

    def _watch(self) -> None:
        """Intention: look once a second until the run ends."""
        while not self._done.wait(self.every):
            self._see()

    def __enter__(self):
        """Intention: the start is looked at, then the watching begins beside the run."""
        self.start = self.lowest = self.look()
        self._thread = threading.Thread(target=self._watch, name=f"disk-watch-{self.verb}", daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *exc) -> bool:
        """Intention: the watching ends with one last look, and what the run took is kept. Never hides the run's error."""
        self._done.set()
        if self._thread is not None:
            self._thread.join(self.every + 5)
        self._see()
        if self.start is None or self.lowest is None:
            return False
        measure = {"took": max(0, self.start - self.lowest), "free_at_start": self.start,
                   "lowest_free": self.lowest, "when": time.strftime("%Y-%m-%d %H:%M:%S")}
        try:
            DiskTaken(self.state).keep(self.verb, measure)
        except (OSError, UnreadableKept):
            pass  # fault: ok - a drive too full to keep the measure; the step's own line already says what happened
        return False


def fits_the_disk(state, steps: list, free=None) -> list:
    """Intention: the steps the drive can hold now - each one's last take below what is free. A step never measured is
    in (it is tried and measured). When none fits, the one that took least is left in, so the work narrows to what
    needs the least room and does not stop. A drive that will not say what is free leaves every step in."""
    free = free_bytes(state) if free is None else free
    if free is None:
        return steps
    record = DiskTaken(state)
    took = {step.verb: record.took(step.verb) for step in steps}
    fits = [step for step in steps if took[step.verb] is None or took[step.verb] < free]
    if fits or not steps:
        return fits
    return [min(steps, key=lambda step: took[step.verb])]
