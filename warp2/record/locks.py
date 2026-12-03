# WARP3/warp2/record/locks.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/locks.py
#  Used by   : warp2/record/{journal,writes}.py and the store's fact lane —
#              everything that appends to a shared file.
#  Uses      : warp2/record/stop.py (the one runtime home), warp2/settings.py,
#              warp2/util.py; stdlib os, threading, time, and msvcrt on
#              Windows or fcntl elsewhere.
#  Description:
#    The one cross-process mutex. One owner touches a shared file at a time, no
#    matter which doorway reached it — and the waiting happens in the operating
#    system rather than in a loop that guesses when to look.
#  User intention (Andrew):
#    "One owner touches a shared file at a time, no matter which valid doorway
#    reached the storage layer."
# ============================================================================
from __future__ import annotations

import os
import threading
import time
from pathlib import Path

from warp2.record.stop import runtime_dir
from warp2.settings import fraction, number
from warp2.util import ensure_dir, sha256_hex

# How long to wait for a resource before giving up. None means wait forever,
# which is right for a short append and wrong for anything a person is watching.
WAIT_SECONDS = fraction("WARP3_LOCK_WAIT_SECONDS", 60.0, minimum=0.1)

# How old a lock file must be, with nothing holding it, before it is swept.
# MEASURED ON WARP'S LIVE MACHINE: 37,983 one-byte lock files, the oldest over
# a month old. A lock file is the lock's identity, so it is never removed by
# the holder — a lock for a node that no longer exists sits there permanently.
STALE_DAYS = fraction("WARP3_LOCK_STALE_DAYS", 3.0, minimum=0.01)

# How many stale files one sweep may remove. A sweep with no bound is a pause
# nobody asked for in the middle of somebody's run.
SWEEP_BUDGET = number("WARP3_LOCK_SWEEP_BUDGET", 500, minimum=1)

# THE HANDLE IS OPENED ONCE PER PROCESS, NOT ONCE PER ACQUISITION.
# MEASURED IN WARP, 2026-08-08: profiling put 71% of all remaining time in
# `io.open` — 1,290 opens for 210 actions at 1.26 ms each, because a real-time
# virus scanner inspects every file open on that machine. What provides
# cross-process exclusion is the BYTE-RANGE LOCK, not the open handle. So the
# handle is cached and only the byte is taken and released.
_HANDLES: dict = {}
_HANDLES_GUARD = threading.Lock()

# One re-entrant thread lock per resource, so a writer nested beneath an
# already-locked action does not deadlock against itself.
_THREAD_LOCKS: dict = {}
_THREAD_GUARD = threading.Lock()
_HELD = threading.local()

WINDOWS = os.name == "nt"


def lock_dir() -> Path:
    """The one lock home, off the synced tree.

    Intention: WARP wrote locks into a OneDrive-backed folder and that was an
    incident of its own — two lock homes at once, `graph.json` holding a lock
    of the same hashed name in both. It resolves through the same runtime
    resolver as the stop flag, so there is exactly one thing to point elsewhere
    in a test and exactly one place that can put runtime state somewhere it
    must never be.
    """
    return ensure_dir(runtime_dir() / "locks")


def lock_path(resource) -> Path:
    """The same lock path for the same resource, in every process.

    Intention: derived from the resolved path so two spellings of one file
    cannot take two different locks — which is exactly how a shared file ends
    up with two owners who each believe they are alone.
    """
    text = str(resource)
    try:
        settled = str(Path(text).resolve())
    except (OSError, ValueError):
        settled = text
    key = settled.lower() if WINDOWS else settled
    return lock_dir() / f"{sha256_hex(key.encode('utf-8'))[:32]}.lock"


class Held(RuntimeError):
    """Somebody else has it and did not let go inside the wait.

    Intention: a named failure, so a caller can tell "busy" from "broken". A
    timeout that arrives as a generic error gets retried like a bug.
    """


class Lock:
    """Exclusive, thread-reentrant ownership of one shared resource.

    Intention: used as a context manager, and re-entrant in one thread so the
    store can hold a lock beneath an action that already holds it. Nesting
    counts rather than re-locks, because taking a byte you already hold is
    either a no-op or a deadlock depending on the platform, and neither is
    something a caller should have to know.
    """

    def __init__(self, resource, seconds: float | None = None,
                 forever: bool = False) -> None:
        """Intention: set up the lock for one resource: its file, how long to wait, or wait forever."""
        self.path = lock_path(resource)
        self.resource = str(resource)
        self._key = str(self.path)
        # Intention: `forever` is how a caller says it would rather be queued
        # by the operating system than hold a deadline it does not need. An
        # append to the record is that caller: it is short, it always finishes,
        # and giving up on it would lose the entry.
        self._forever = bool(forever)
        self._seconds = float(WAIT_SECONDS) if seconds is None else float(seconds)
        self._thread_lock = _thread_lock(self._key)
        self._took_thread = False
        self._nested = False
        self._handle = None

    def __enter__(self) -> "Lock":
        """Intention: take the thread lock, then the file lock; a nested take in the same thread only counts up."""
        started = time.monotonic()
        if self._forever:
            self._thread_lock.acquire()
        elif not self._thread_lock.acquire(timeout=self._seconds):
            raise Held(f"another thread here still holds {self.resource}")
        self._took_thread = True
        counts = _counts()
        if counts.get(self._key, 0):
            counts[self._key] += 1
            self._nested = True
            return self
        try:
            handle = _handle(self.path)
            self._take(handle, started)
            self._handle = handle
            counts[self._key] = 1
            return self
        except BaseException:
            self._thread_lock.release()
            self._took_thread = False
            raise

    def __exit__(self, *_unused) -> None:
        """Intention: give back what __enter__ took: count down a nested take, or free the file lock, then the thread lock."""
        counts = _counts()
        if self._nested:
            counts[self._key] = max(0, counts.get(self._key, 1) - 1)
        elif self._handle is not None:
            _release(self._handle)
            counts.pop(self._key, None)
            self._handle = None
        if self._took_thread:
            self._thread_lock.release()
            self._took_thread = False

    # Intention: WAIT IN THE OPERATING SYSTEM, NEVER IN A POLLING LOOP.
    # MEASURED IN WARP: a loop that backed off to a 250 ms sleep never once
    # observed the lock free, because every holder took it briefly and let go
    # between looks — **seven waits, one of them a deliberate 600 seconds, and
    # not a single acquisition.** The lock was never held long; it was never
    # winnable. The cheap non-blocking probe is kept as the first attempt,
    # because it is the fast path when nothing is contending, and the blocking
    # wait is used only after that probe has already failed.
    def _take(self, handle, started: float) -> None:
        handle.seek(0)
        if _try_take(handle):
            return
        if self._forever:
            if _queue_take(handle):
                return
            raise Held(f"{self.resource} could not be taken: the wait failed")
        left = self._seconds - (time.monotonic() - started)
        if left <= 0:
            raise Held(f"{self.resource} is held by another process")
        if _wait_take(handle, left):
            return
        raise Held(f"{self.resource} was still held after {self._seconds:.1f}s")

    # A caller that gave no deadline is queued by the operating system and
    # waits exactly as long as it takes. See `_wait_take` for what happens when
    # a deadline was given, and why the two are different.


def sweep(days: float | None = None, budget: int | None = None) -> dict:
    """Remove lock files nothing holds and nothing has touched in days.

    Intention: WARP's live machine had **37,983** of them. And the first reason
    given for sweeping was WRONG — it said every acquisition pays the directory
    cost of all of them, which sounded obvious and was measured false: 0 files
    0.185 ms per acquire, 5,000 files 0.200 ms, 40,000 files 0.189 ms. FLAT,
    because the filesystem indexes a directory by name. The honest reasons are
    that each file costs a record and gets walked by anything that enumerates —
    backup, the virus scanner already shown to cost 1.26 ms per open — and that
    a pile that size hides what is in it. That last one is not theoretical:
    counting these files by shape is what exposed WARP's two-lock-homes defect.

    THE SAFETY IS THE OPERATING SYSTEM'S. A file is removed only after this
    process takes its lock without waiting — if anybody holds it, the probe
    fails and the file is left exactly where it is.
    """
    age_days = float(days if days is not None else STALE_DAYS)
    older_than = time.time() - age_days * 86400
    allowed = int(budget if budget is not None else SWEEP_BUDGET)
    home = lock_dir()
    looked = removed = held = 0
    for path in sorted(home.glob("*.lock")):
        if removed >= allowed:
            break
        looked += 1
        try:
            # Intention: zero means NO AGE FLOOR, not "older than this exact
            # floating-point instant". Windows timestamp rounding can put a
            # just-created held lock a fraction ahead of `time.time()`, making
            # `sweep(days=0)` skip the very file it was asked to probe and say
            # neither removed nor held. Positive ages retain the ordinary
            # staleness boundary; zero/negative ages inspect every lock.
            if age_days > 0 and path.stat().st_mtime > older_than:
                continue
        except OSError:
            continue
        if str(path) in _HANDLES:
            continue
        try:
            handle = open(path, "r+b")
        except OSError:
            continue
        try:
            if not _try_take(handle):
                held += 1
                continue
            _release(handle)
            handle.close()
            path.unlink()
            removed += 1
        except OSError:
            held += 1
        finally:
            try:
                handle.close()
            except OSError:
                pass
    return {"looked": looked, "removed": removed, "held": held, "home": str(home)}


def close_handles() -> int:
    """Let go of every cached lock handle.

    Intention: the explicit door for a test or a shutdown that wants the files
    closed. A handle kept open is what stops a lock file being deleted out from
    under a holder, so closing them is deliberate rather than automatic.
    """
    with _HANDLES_GUARD:
        count = len(_HANDLES)
        for handle in _HANDLES.values():
            try:
                handle.close()
            except OSError:
                pass
        _HANDLES.clear()
    return count


# -- the platform, in one place ---------------------------------------------

# Intention: two operating systems, one behaviour, decided here and nowhere
# else. A caller that has to know which one it is on will one day be wrong.
def _try_take(handle) -> bool:
    try:
        handle.seek(0)
        if WINDOWS:
            import msvcrt
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except OSError:
        return False


# THE WAIT, AND WHY THERE ARE TWO OF THEM.
#
# Intention: WARP measured a polling loop STARVING — it backed off to a 250 ms
# sleep, so a holder that took and released the lock faster than that was never
# once observed free: seven waits, one of them a deliberate 600 seconds, and
# not a single acquisition. So the operating system's own queue is the right
# way to wait, and it is used whenever the caller can afford to wait forever.
#
# BUT A DEADLINE MUST BE HONOURED. `flock(LOCK_EX)` on POSIX blocks with no
# timeout at all, and a caller that asked to wait 0.6 seconds waiting 2.5 is a
# lie about the only thing it asked for. FOUND BY THE FIRST CROSS-PROCESS TEST,
# which reported that two processes both held one lock — they had not; the
# second had simply waited out the first and the test could not tell the
# difference.
#
# So: no deadline, queue in the OS. With a deadline, look often — starting at
# one millisecond and never slower than twenty-five, which is a tenth of the
# interval that was measured starving, and the deadline is exact.
def _wait_take(handle, seconds: float) -> bool:
    """The bounded wait — looks often, and the deadline is exact.

    Intention: see the note above this function for why there are two waits.
    Starting at one millisecond and never slower than twenty-five, which is a
    tenth of the interval that was measured starving in WARP.
    """
    ends = time.monotonic() + max(0.0, seconds)
    delay = 0.001
    while time.monotonic() < ends:
        if _try_take(handle):
            return True
        time.sleep(min(delay, max(0.0, ends - time.monotonic())))
        delay = min(delay * 2, 0.025)
    return _try_take(handle)


# Intention: the unbounded wait — the operating system holds the queue and
# grants the byte the moment it frees. Nothing polls, nothing guesses.
def _queue_take(handle) -> bool:
    try:
        handle.seek(0)
        if WINDOWS:
            import msvcrt
            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        return True
    except OSError:
        return False


# Intention: letting the byte go, on either platform. It never raises — a
# release that fails has already lost the lock in every way that matters, and
# raising here would lose the caller's work as well.
def _release(handle) -> None:
    try:
        handle.seek(0)
        if WINDOWS:
            import msvcrt
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
    except OSError:
        pass


# Intention: the one open handle this process uses for a lock file. Opening is
# what costs; the byte is what excludes.
def _handle(path: Path):
    key = str(path)
    with _HANDLES_GUARD:
        held = _HANDLES.get(key)
        if held is not None:
            return held
    ensure_dir(path.parent)
    if not path.exists():
        try:
            with open(path, "xb") as made:
                made.write(b"\0")
        except FileExistsError:
            pass
    handle = open(path, "r+b")
    with _HANDLES_GUARD:
        _HANDLES.setdefault(key, handle)
        kept = _HANDLES[key]
    if kept is not handle:
        handle.close()
    return kept


# Intention: one re-entrant thread lock per resource. Re-entrant because the
# store holds a lock beneath an action that already holds it; one PER RESOURCE
# because a single global one would serialise two writers that never meet.
def _thread_lock(key: str) -> threading.RLock:
    with _THREAD_GUARD:
        found = _THREAD_LOCKS.get(key)
        if found is None:
            found = _THREAD_LOCKS[key] = threading.RLock()
        return found


# Intention: how deep this thread's nesting goes, per resource. Thread-local,
# because two threads nesting the same resource is two separate stories.
def _counts() -> dict:
    counts = getattr(_HELD, "counts", None)
    if counts is None:
        counts = _HELD.counts = {}
    return counts
