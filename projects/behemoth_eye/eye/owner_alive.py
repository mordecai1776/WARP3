# WARP3/projects/behemoth_eye/eye/owner_alive.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/owner_alive.py
#  Used by   : eye/merge_lock.py (MergeLock: is the writer that holds a file's
#              turn still alive?); eye/tests/test_merge_lock_owner.py.
#  Uses      : os, sys, threading, logging; ctypes (Windows only);
#              /proc (Linux only, for a process's birth time).
#  Description:
#    Says whether a process (and, inside this process, a thread) is still
#    alive, without touching it. On Windows this asks the system for the
#    process's exit code; it never calls os.kill, because os.kill(pid, 0)
#    on Windows ENDS the process instead of asking about it.
#  User intention (Andrew, 2026-10-16): get everything in working order.
#    codex-467 / BUILD_LOG 1643: MergeLock cleared a hold by its age alone,
#    so a slow but living writer could lose its turn. A hold is now cleared
#    only when the writer that made it is gone.
#    codex-468/469, muse-1781/1782, BUILD_LOG 1648: a pid can be given to a
#    new process after its writer ends. Age is no proof of that; a process's
#    birth time is. born() says when the process now using a pid was started,
#    so a hold whose writer was born at another time is known to be gone.
# ============================================================================
"""Is the process or thread that made a hold still alive?"""
from __future__ import annotations

import logging
import os
import sys
import threading

# Intention: Windows' answer for a process that has not ended (GetExitCodeProcess).
_STILL_ACTIVE = 259
# Intention: Windows' right to ask a process only for its exit code - the least right there is.
_QUERY_LIMITED = 0x1000
# Intention: Windows' "access denied" - the process is there, it only belongs to someone else.
_ACCESS_DENIED = 5
# Intention: Windows counts time in 100 ns steps from 1601-01-01; this many steps reach 1970-01-01.
_FILETIME_TO_UNIX = 116444736000000000


class OwnerAlive:
    """Intention: one question - is this pid (and, in this process, this thread) still alive?"""

    def process(self, pid: int) -> bool:
        """Intention: True while the process lives; False once it has ended or never was."""
        if pid <= 0:
            return False
        if pid == os.getpid():
            return True
        if sys.platform == "win32":
            try:
                return self._windows(pid)
            except Exception as exc:  # noqa: BLE001 - a failed question must not end a save
                # Intention: if the system cannot be asked, the holder is taken as alive (waiting is safe; a hold
                # past an hour is still cleared by MergeLock), never as gone (that could share the turn).
                logging.getLogger(__name__).warning("could not ask whether pid %d lives: %s: %s", pid,
                                                    type(exc).__name__, exc)
                return True
        return self._posix(pid)

    def thread(self, pid: int, thread_id: int) -> bool:
        """Intention: a hold made by a thread of THIS process lives only while that thread does; a hold made by
        another process lives while that process does (its threads cannot be seen from here)."""
        if pid != os.getpid():
            return self.process(pid)
        return any(t.ident == thread_id for t in threading.enumerate())

    def born(self, pid: int):
        """Intention: when the process now using this pid was started (seconds since 1970), or None if that cannot
        be found out. None never means "gone": the caller then waits, it does not clear."""
        if pid <= 0:
            return None
        try:
            if sys.platform == "win32":
                return self._windows_born(pid)
            return self._linux_born(pid)
        except Exception as exc:  # noqa: BLE001 - an unanswered question must not end a save
            logging.getLogger(__name__).warning("could not ask when pid %d was born: %s: %s", pid,
                                                type(exc).__name__, exc)
            return None

    @staticmethod
    def _linux_born(pid: int):
        """Intention: the boot time plus the process's start, read from /proc (None where there is no /proc)."""
        stat = _read_small(f"/proc/{pid}/stat")
        boot = _read_small("/proc/stat")
        if stat is None or boot is None:
            return None
        after_name = stat.rsplit(")", 1)[1].split()
        ticks = int(after_name[19])
        btime = next(int(line.split()[1]) for line in boot.splitlines() if line.startswith("btime "))
        return btime + ticks / os.sysconf("SC_CLK_TCK")

    @staticmethod
    def _windows_born(pid: int):
        """Intention: open the process with the least right, read its creation time, close it."""
        import ctypes
        from ctypes import wintypes

        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        kernel.GetProcessTimes.argtypes = (wintypes.HANDLE,) + (ctypes.POINTER(wintypes.FILETIME),) * 4
        kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
        handle = kernel.OpenProcess(_QUERY_LIMITED, False, pid)
        if not handle:
            return None
        try:
            times = [wintypes.FILETIME() for _ in range(4)]
            if not kernel.GetProcessTimes(handle, *[ctypes.byref(t) for t in times]):
                return None
            made = (times[0].dwHighDateTime << 32) | times[0].dwLowDateTime
            return (made - _FILETIME_TO_UNIX) / 1e7
        finally:
            kernel.CloseHandle(handle)

    @staticmethod
    def _posix(pid: int) -> bool:
        """Intention: signal 0 only asks; it sends nothing."""
        try:
            os.kill(pid, 0)
        except ProcessLookupError:  # fault: ok no process has this pid - "not alive" is the answer, not a default
            return False
        except PermissionError:  # fault: ok the process is there and belongs to another user - it is alive
            return True
        except OSError:  # fault: ok the system cannot say this pid is a process - none this writer can wait on
            return False
        return True

    @staticmethod
    def _windows(pid: int) -> bool:
        """Intention: open the process with the least right, read its exit code, close it."""
        import ctypes
        from ctypes import wintypes

        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        kernel.GetExitCodeProcess.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
        kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
        handle = kernel.OpenProcess(_QUERY_LIMITED, False, pid)
        if not handle:
            return ctypes.get_last_error() == _ACCESS_DENIED
        try:
            code = wintypes.DWORD()
            if not kernel.GetExitCodeProcess(handle, ctypes.byref(code)):
                return True
            return code.value == _STILL_ACTIVE
        finally:
            kernel.CloseHandle(handle)


def _read_small(path: str):
    """Intention: a small system file's text, or None if it is not there."""
    try:
        with open(path, encoding="ascii", errors="replace") as handle:
            return handle.read()
    except OSError:  # fault: ok the system file is not there or not readable - None is the answer the docstring gives
        return None
