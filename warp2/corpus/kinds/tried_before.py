# WARP3/warp2/corpus/kinds/tried_before.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/corpus/kinds/tried_before.py
#  Used by   : warp2/corpus/kinds/keep.py (KindsTurn, _kept_one).
#  Uses      : (stdlib) hashlib, json, os, time, pathlib; warp2/record/kept_file.py (write_kept); psutil when there.
#  Description:
#    WHAT A WAY ALREADY FAILED AT, SO IT IS NOT DONE AGAIN. state/corpus/kinds/tried_before.json holds, for each
#    file, the ways that failed on it as it was written then (its write time), and how:
#      died     - the turn ended inside the way and never came back (out of memory, killed). Found at the start of
#                 the next turn: doing.json still says "working" for a process that is gone, and names the file,
#                 the way and the memory it had. Said in the log by name.
#      not back - the way's smallest form did not give the very bytes back.
#    A way that failed on a file is not tried on it again until the file is written again (its write time
#    changes) or the keeping's code changes (the fingerprint of warp2/corpus/kinds and warp2/pieces_book, so a fix
#    to a way is tried at once). Every other way still is.
#    Before, a file that killed the turn killed every turn after it - nine times on 2026-12-07 - and a form that
#    did not come back was made again every turn.
#  User intention (Andrew, 2026-12-07 22:17): "Let's add that and let's make it have a system where it makes sure
#    is dosnt keep doing the same work over and over again" - name the file a crash happened on, and do not repeat
#    work that already failed.
# ============================================================================
from __future__ import annotations

import hashlib
import os
import time
from pathlib import Path

from warp2.record.kept_file import UnreadableKept, read_kept, write_kept

NOTE = "tried_before.json"
DIED, NOT_BACK = "died", "not back"


def code_print(root=None) -> str:
    """Intention: one fingerprint of the keeping's code (every .py in warp2/corpus/kinds and warp2/pieces_book, tests
    left out) - when it changes, what failed before is tried again."""
    root = Path(root) if root is not None else Path(__file__).resolve().parents[2]
    digest = hashlib.sha256()
    for folder in ("corpus/kinds", "pieces_book"):
        for file in sorted((root / folder).glob("*.py")):
            digest.update(file.name.encode("utf-8"))
            digest.update(file.read_bytes())
    return digest.hexdigest()[:16]


def process_alive(pid: int) -> bool:
    """Intention: whether a process of this number still runs (psutil when there; else the plain OS check)."""
    try:
        import psutil
        return bool(psutil.pid_exists(int(pid)))
    except ImportError:  # fault: ok - no psutil: the OS's own signal-0 check answers the same question
        try:
            os.kill(int(pid), 0)
        except OSError:  # fault: ok - the OS says no such process: it is not alive
            return False
        return True


def write_time(path) -> int | None:
    """Intention: a file's write time now, or None when it is gone."""
    try:
        return Path(path).stat().st_mtime_ns
    except OSError:  # fault: ok - a file gone has no write time; nothing is held against it
        return None


class TriedBefore:
    """Intention: the ways that failed on each file as it was written, kept across turns."""

    def __init__(self, folder, alive=process_alive, say=print, print_now: str | None = None) -> None:
        """Intention: the note read (empty when there is none); how a process is checked, where it is said, and the
        keeping code's fingerprint now."""
        self.file = Path(folder) / NOTE
        self.alive, self.say = alive, say
        self.print_now = print_now if print_now is not None else code_print()
        self.failed = read_kept(self.file, dict)
        self.changed = False

    def from_last_turn(self, doing_file) -> dict | None:
        """Intention: if the last turn died inside a way (doing.json says "working" for a process that is gone),
        that way is noted as having died on that file, and said by name. What was found, or None."""
        try:
            note = read_kept(doing_file, None)
        except UnreadableKept:  # fault: ok - a doing note that cannot be read names no file; nothing is held against one
            return None
        if note is None or note.get("state") != "working" or "way" not in note or self.alive(int(note.get("pid", 0))):
            return None
        stamp = write_time(note["file"])
        if stamp is None:
            return None
        self.note(note["file"], stamp, note["way"], DIED, peak_mb=note.get("peak_mb"), private_mb=note.get("private_mb"),
                  since=note.get("way_since"))
        self.say(f"  the last turn died inside way {note['way']} on {note['file']} ({note.get('bytes', 0):,} bytes, "
                 f"{note.get('phase', '')}; memory {note.get('private_mb')} MB, peak {note.get('peak_mb')} MB, "
                 f"since {note.get('way_since')}) - that way is not tried on it again until it is written again")
        return note

    def note(self, path, stamp: int, way, how: str, **said) -> None:
        """Intention: one way noted as failed on a file as written at `stamp` - a newer writing starts it clean."""
        key = str(path)
        held = self.failed.get(key)
        if held is None or int(held.get("stamp", -1)) != int(stamp):
            held = {"stamp": int(stamp), "ways": {}}
        entry = held["ways"].get(str(way), {"how": how, "times": 0})
        entry.update({"how": how, "times": int(entry["times"]) + 1, "at": time.strftime("%Y-%m-%d %H:%M:%S"),
                      "print": self.print_now,
                      **{k: v for k, v in said.items() if v is not None}})
        held["ways"][str(way)] = entry
        self.failed[key] = held
        self.changed = True

    def ways_failed(self, path, stamp: int) -> set:
        """Intention: the way numbers that failed on this file as it is written now, with the keeping code as it is
        now - a way noted under other code is tried again."""
        held = self.failed.get(str(path))
        if held is None or int(held.get("stamp", -1)) != int(stamp):
            return set()
        return {int(way) for way, entry in held["ways"].items() if entry.get("print") == self.print_now}

    def save(self) -> None:
        """Intention: the note written once, when something changed; files written again since are let go."""
        if not self.changed:
            return
        self.failed = {k: v for k, v in self.failed.items() if write_time(k) == int(v.get("stamp", -1))}
        write_kept(self.file, self.failed, indent=1)
        self.changed = False
