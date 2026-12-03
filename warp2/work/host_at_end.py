# WARP3/warp2/work/host_at_end.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/host_at_end.py
#  Used by   : warp2/work/session.py (Session.__exit__, when a sitting ends on
#              an OSError), warp2/work/tests/test_a_session_ended_by_os_error_keeps_the_host.py.
#  Uses      : warp2/work/memory_gate.py (free_physical_bytes, free_commit_bytes);
#              (stdlib) ctypes, os.
#  Description:
#    What the host looked like at the moment a sitting ended on an operating
#    system error: free RAM, free commit, the commit limit and what is
#    committed, and this process's open handle count (open file descriptors
#    off Windows), with when it was read and how long after the sitting knew
#    it was ending (BUILD_LOG 2175, Codex-555 via Muse-2158: the lag is kept so
#    the reading is not assumed simultaneous with the error). Read once, at the end, and written
#    into the seal, so a resource error (WinError 1450, 2026-11-22 10:03 UTC)
#    can be laid beside the host state it happened in. It never raises: a part
#    it cannot read is said as None.
#  User intention: Andrew's standing grant (2026-10-16) to fix what is found;
#    the question is Codex-554 / Muse-2156 (a contact's suggestion, judged on
#    its merits): "A host snapshot taken at the moment a session ends on an
#    OSError answers Codex's question as Codex asked it."; Codex-555's list
#    (free RAM, committed bytes and commit limit, handle count, pid, the seal
#    id) and its question about the sampling lag, carried in Muse-2158.
# ============================================================================
from __future__ import annotations

import os
import time


class HostAtEnd:
    """Intention: one reading of the host, taken when a sitting ends on an OSError; never raises."""

    @staticmethod
    def wanted(kind) -> bool:
        """Intention: only an operating system error (OSError and its kinds, MemoryError too) asks for the reading."""
        return isinstance(kind, type) and issubclass(kind, (OSError, MemoryError))

    @staticmethod
    def handles() -> int | None:
        """Intention: this process's open handles on Windows, its open file descriptors elsewhere; None if unknown."""
        try:
            if os.name == "nt":
                import ctypes
                from ctypes import wintypes
                count = wintypes.DWORD(0)
                kernel = ctypes.windll.kernel32
                if kernel.GetProcessHandleCount(kernel.GetCurrentProcess(), ctypes.byref(count)):
                    return int(count.value)
                return None
            for folder in ("/proc/self/fd", "/dev/fd"):
                if os.path.isdir(folder):
                    return len(os.listdir(folder))
        except Exception:  # fault: ok a reading taken while a sitting dies must never replace the real error; None is said, not hidden
            return None
        return None

    @staticmethod
    def commit_limit_bytes() -> int | None:
        """Intention: the most Windows can promise programs (RAM plus page file); None where it cannot say."""
        if os.name != "nt":
            return None
        import ctypes

        class MemoryStatus(ctypes.Structure):
            """Intention: the Windows MEMORYSTATUSEX layout, so GlobalMemoryStatusEx can fill in the commit limit."""
            _fields_ = [
                ("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        status = MemoryStatus()
        status.dwLength = ctypes.sizeof(status)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return int(status.ullTotalPageFile)
        return None

    @staticmethod
    def _mb(read) -> int | None:
        """Intention: one memory reading in MB, or None when it cannot be read."""
        try:
            value = read()
        except Exception:  # fault: ok a reading taken while a sitting dies must never replace the real error; None is said, not hidden
            return None
        return None if value is None else int(value) // 2**20

    def read(self, ending_at: float | None = None) -> dict:
        """Intention: the reading itself - free RAM, commit (free, limit, used), handles, the process, and its lag.

        `ending_at` is when the sitting knew it was ending (the start of its
        exit); the lag is the time from then to the end of this reading. The
        time from the raise to the exit (the unwinding) is not measured, and
        the row says so rather than calling the reading simultaneous.
        """
        from warp2.work.memory_gate import free_commit_bytes, free_physical_bytes
        free_commit = self._mb(free_commit_bytes)
        limit = self._mb(self.commit_limit_bytes)
        reading = {"free_ram_mb": self._mb(free_physical_bytes), "free_commit_mb": free_commit,
                   "commit_limit_mb": limit,
                   "committed_mb": None if limit is None or free_commit is None else limit - free_commit,
                   "handles": self.handles(), "pid": os.getpid()}
        read_at = time.time()
        reading["read_at"] = round(read_at, 3)
        reading["lag_s"] = None if ending_at is None else round(max(0.0, read_at - float(ending_at)), 3)
        reading["lag_from"] = "the sitting's exit began (the unwinding before it is not measured)"
        return reading
