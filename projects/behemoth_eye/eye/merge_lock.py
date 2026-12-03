# WARP3/projects/behemoth_eye/eye/merge_lock.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/merge_lock.py
#  Used by   : eye/warp_eye.py (save_prerequisites, _write_all: the parts book
#              and the kept rows); eye/tests/test_two_writers_keep_both_learnings.py,
#              eye/tests/test_merge_lock_owner.py.
#  Uses      : os, threading, time, uuid, logging; pathlib; eye/owner_alive.py.
#  Description:
#    One writer at a time for a file that is read, merged with what this
#    writer learned, and written back. A small "<file>.lock" beside it is
#    made only if it is not there (the system makes that check and the
#    making one step), holds this writer's own mark (pid, thread, a fresh
#    random name, when it was written, and when its process was born),
#    and is let go after. A second writer waits its turn, so
#    it merges onto the first writer's file instead of onto the older one it
#    read before.
#    A hold is cleared only when the writer that made it is known to be
#    gone: its process ended, or - in this process - its thread ended, or
#    the process now using its pid was born at another time (the pid was
#    given to a new process). Age alone never clears a hold. Clearers take
#    turns (a small "<file>.lock.clearing" hold of their own) and remove the
#    gone hold only after reading it again, so a living writer's hold is
#    never moved aside, not even for a moment. A writer lets go only of a
#    hold that carries its own mark. No writer goes ahead without its turn.
#  User intention (Andrew, 2026-10-16): get everything in working order.
#    Seen 2026-11-14 (codex-465, BUILD_LOG 1639): prerequisites.json and the
#    kept rows are read, merged and written with no hold, so two writers at
#    once can each read the same old file and the later write drops what the
#    earlier one learned. Own temporary names (BUILD_LOG 1638) stop torn
#    files, not lost learning.
#    Seen 2026-11-14 (codex-467, BUILD_LOG 1643): the first version went
#    ahead without the hold after 3 min, cleared a hold by its age alone
#    while its writer lived, and let go of the hold by its name, so an old
#    writer could remove a newer writer's hold. All three are closed here.
#    Seen 2026-11-14 (codex-468/469, muse-1781/1782, BUILD_LOG 1648): a living
#    writer's hold was still cleared after an hour of age, and clearing moved
#    the hold aside before checking it, so a living successor's hold could be
#    gone for a moment and a third writer could take the turn. Both closed:
#    a pid's reuse is found by its birth time, and clearers take turns and
#    check before they remove.
# ============================================================================
"""One writer at a time for a read-merge-write of one file."""
from __future__ import annotations

import logging
import os
import threading
import time
import uuid
from pathlib import Path

from .owner_alive import OwnerAlive

# Intention: how often a waiting writer says it is still waiting. It keeps waiting - going ahead unheld is what
# lost learning (codex-467) - until the holder lets go or is gone.
WAIT_SECONDS = 180.0
# Intention: a hold this old is said in the log ("held long; needs a look"). It is NOT cleared for its age: a pid's
# reuse is found by the process's birth time (codex-469, muse-1781), never by age.
REUSED_PID_SECONDS = 3600.0
# Intention: two readings of one process's birth time differ by less than this (Linux reads it to about a second).
BIRTH_SLACK_SECONDS = 2.0
# Intention: a hold file with no readable mark is made and marked in one moment; one still unreadable after this
# was cut off while being made.
UNREADABLE_SECONDS = 60.0
PAUSE_SECONDS = 0.05

# Intention: the holds this thread has, so a save that asks again for a file it already holds does not wait on itself.
_HELD = threading.local()


def _held_here() -> set:
    """Intention: this thread's holds."""
    if not hasattr(_HELD, "paths"):
        _HELD.paths = set()
    return _HELD.paths


class HoldMark:
    """Intention: what a hold file says - who made it - written and read the same way."""

    def __init__(self, pid: int, thread_id: int, name: str, written: float | None = None, born: float | None = None):
        self.pid = int(pid)
        self.thread_id = int(thread_id)
        self.name = name
        # Intention: when the mark was written; a process born after this cannot be the one that wrote it.
        self.written = time.time() if written is None else float(written)
        # Intention: when the writer's process was born; None in marks made before BUILD_LOG 1648, or if unknown.
        self.born = None if born is None else float(born)

    @classmethod
    def mine(cls, alive: OwnerAlive | None = None) -> "HoldMark":
        """Intention: a fresh mark for this thread, never equal to any other hold's mark, carrying its birth time."""
        pid = os.getpid()
        return cls(pid, threading.get_ident(), uuid.uuid4().hex, born=(alive or OwnerAlive()).born(pid))

    @classmethod
    def read(cls, text: str):
        """Intention: the mark in a hold file, or None if it cannot be read. Older marks have no birth time
        (BUILD_LOG 1644: "pid thread name written"); they are read with born None."""
        parts = text.split()
        if len(parts) < 3:
            return None
        try:
            written = float(parts[3]) if len(parts) > 3 else 0.0
            born = float(parts[4]) if len(parts) > 4 and parts[4] != "-" else None
            return cls(int(parts[0]), int(parts[1]), parts[2], written=written, born=born)
        except ValueError:  # fault: ok a mark that does not parse is unreadable - None is the answer the docstring gives
            return None

    def text(self) -> str:
        born = "-" if self.born is None else f"{self.born:.3f}"
        return f"{self.pid} {self.thread_id} {self.name} {self.written:.3f} {born}"


def pid_reused(mark: HoldMark, alive: OwnerAlive) -> bool:
    """Intention: True only when it is KNOWN that the process now using the mark's pid is not its writer: its birth
    time differs from the mark's, or it was born after the mark was written. Unknown birth is never proof."""
    now_born = alive.born(mark.pid)
    if now_born is None:
        return False
    if mark.born is not None:
        return abs(now_born - mark.born) > BIRTH_SLACK_SECONDS
    return mark.written > 0 and now_born > mark.written + BIRTH_SLACK_SECONDS


class MergeLock:
    """Intention: hold a file's turn while it is read, merged and written; let it go after.

    Use: `with MergeLock(path): read, merge, write`.
    """

    def __init__(self, path, wait_seconds: float = WAIT_SECONDS, reused_pid_seconds: float = REUSED_PID_SECONDS,
                 pause_seconds: float = PAUSE_SECONDS, alive: OwnerAlive | None = None):
        self.path = Path(path)
        self.lock = self.path.with_name(self.path.name + ".lock")
        self.wait_seconds = float(wait_seconds)
        self.reused_pid_seconds = float(reused_pid_seconds)
        self.pause_seconds = float(pause_seconds)
        self.alive = alive or OwnerAlive()
        self.held = False
        self.nested = False
        self.mark = None

    def __enter__(self) -> "MergeLock":
        self.lock.parent.mkdir(parents=True, exist_ok=True)
        key = str(self.lock.resolve())
        if key in _held_here():
            self.nested = True
            return self
        self.mark = HoldMark.mine(self.alive)
        say_at = time.monotonic() + self.wait_seconds
        while True:
            if self._take():
                self.held = True
                _held_here().add(key)
                self._key = key
                return self
            gone = self._gone_holder()
            if gone is not None:
                self._clear(gone)
                continue
            if time.monotonic() >= say_at:
                logging.getLogger(__name__).warning("%s still held by a living writer; waiting its turn",
                                                    self.lock.name)
                say_at = time.monotonic() + self.wait_seconds
            time.sleep(self.pause_seconds)

    def __exit__(self, *exc) -> bool:
        if self.held:
            self._let_go_of_mine()
            _held_here().discard(self._key)
            self.held = False
        return False

    def _take(self) -> bool:
        """Intention: make the hold file only if no other writer has made it - one step, so two never both win."""
        try:
            handle = os.open(str(self.lock), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except (FileExistsError, PermissionError):
            # Intention: PermissionError is Windows saying the old hold file is being let go of right now.
            return False
        try:
            os.write(handle, self.mark.text().encode("ascii"))
        finally:
            os.close(handle)
        return True

    def _read(self):
        """Intention: (the hold file's text, its age in seconds), or None if there is no hold file to read now."""
        try:
            text = self.lock.read_text(encoding="ascii", errors="replace")
            age = time.time() - self.lock.stat().st_mtime
        except OSError:  # fault: ok no hold file to read now (let go between the look and the read) - None says so
            return None
        return text, age

    def _gone_holder(self):
        """Intention: the hold file's text if the writer that made it is gone, else None (it lives, or no file)."""
        seen = self._read()
        if seen is None:
            return None
        text, age = seen
        mark = HoldMark.read(text)
        if mark is None:
            return text if age > UNREADABLE_SECONDS else None
        if not self.alive.thread(mark.pid, mark.thread_id):
            return text
        if mark.pid != os.getpid() and self._pid_reused(mark):
            logging.getLogger(__name__).warning("%s: pid %d now belongs to a process born after its writer; cleared",
                                                self.lock.name, mark.pid)
            return text
        if age > self.reused_pid_seconds and not getattr(self, "_said_long", False):
            # Intention: said once per writer, not cleared - a living writer keeps its turn (codex-469).
            self._said_long = True
            logging.getLogger(__name__).warning("%s held %.0f s by living pid %d; waiting - needs a look",
                                                self.lock.name, age, mark.pid)
        return None

    def _pid_reused(self, mark: HoldMark) -> bool:
        """Intention: see pid_reused."""
        return pid_reused(mark, self.alive)

    def _clear(self, gone_text: str) -> None:
        """Intention: remove the gone writer's hold, and only that one. Clearers take turns (ClearingTurn), and the
        hold is read again inside that turn: while it still says gone_text no living writer can make a new hold
        (the file is there) and no other clearer can act, so removing it can never remove a living writer's hold.
        The hold is never moved aside, so a living successor's hold is never missing, not even for a moment."""
        turn = ClearingTurn(self.lock, self.mark, self.alive)
        if not turn.take():
            return
        try:
            seen = self._read()
            if seen is None or seen[0] != gone_text:
                return
            self._remove(self.lock)
        finally:
            turn.let_go()

    def _let_go_of_mine(self) -> None:
        """Intention: let go of the hold file only if it carries this writer's own mark."""
        seen = self._read()
        if seen is None:
            return
        mark = HoldMark.read(seen[0])
        if mark is None or mark.name != self.mark.name:
            logging.getLogger(__name__).warning("%s now carries another writer's mark; left for that writer",
                                                self.lock.name)
            return
        self._remove(self.lock)

    def _remove(self, path: Path) -> None:
        """Intention: a file removed, trying through a passing hold on it (OneDrive reading it)."""
        for _ in range(40):  # fault: ok tries through a passing hold (OneDrive reading it); a hold that stays is cleared when its writer is gone
            try:
                path.unlink()
                return
            except FileNotFoundError:
                return
            except PermissionError:
                time.sleep(self.pause_seconds)
        logging.getLogger(__name__).warning("%s could not be removed; it is cleared when its writer is gone",
                                            path.name)


class ClearingTurn:
    """Intention: one clearer at a time for one hold file, so a gone hold is read and removed by one clearer only.
    Its own small file "<file>.lock.clearing" is held only for the moment of reading and removing; one left by a
    clearer that is gone is moved aside (its own clearer's name) and removed, which can at worst let two clearers
    act at once - each still reads the gone hold again before removing it."""

    def __init__(self, lock: Path, mark: HoldMark, alive: OwnerAlive):
        self.path = lock.with_name(lock.name + ".clearing")
        self.mark = mark
        self.alive = alive
        self.held = False

    def take(self) -> bool:
        """Intention: True if this clearer has the turn now; False if a living clearer has it (try again later)."""
        try:
            handle = os.open(str(self.path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except (FileExistsError, PermissionError):
            self._clear_if_gone()
            return False
        try:
            os.write(handle, self.mark.text().encode("ascii"))
        finally:
            os.close(handle)
        self.held = True
        return True

    def let_go(self) -> None:
        """Intention: let go of the clearing turn this clearer took."""
        if not self.held:
            return
        self.held = False
        for _ in range(40):  # fault: ok tries through a passing hold (OneDrive reading it); a turn left behind is cleared when its clearer is gone
            try:
                self.path.unlink()
                return
            except FileNotFoundError:
                return
            except PermissionError:
                time.sleep(PAUSE_SECONDS)

    def _clear_if_gone(self) -> None:
        """Intention: a clearing turn left by a clearer that is gone (or unreadable after the marking moment) is
        removed, so clearing is never blocked for good."""
        try:
            text = self.path.read_text(encoding="ascii", errors="replace")
            age = time.time() - self.path.stat().st_mtime
        except OSError:
            return
        mark = HoldMark.read(text)
        if mark is None:
            if age <= UNREADABLE_SECONDS:
                return
        elif self.alive.thread(mark.pid, mark.thread_id) and (mark.pid == os.getpid()
                                                                or not pid_reused(mark, self.alive)):
            return
        aside = self.path.with_name(f"{self.path.name}.gone-{self.mark.name}")
        try:
            os.rename(self.path, aside)
        except OSError:
            return
        try:
            aside.unlink()
        except OSError:
            pass
