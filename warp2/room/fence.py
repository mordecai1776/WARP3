# WARP3/warp2/room/fence.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/fence.py
#  Used by   : warp2/record/supervisor.py (each step's child is fenced to the
#              room it was given, and its peak read after).
#  Uses      : stdlib ctypes (Windows job objects); psutil (elsewhere).
#  Description:
#    A FENCE AROUND ONE CHILD - WHICH MEASURES AND NEVER REFUSES. On Windows
#    the child (and every process it starts) is put in a job object, and the
#    job says the most the child ever used, exactly, even after it ends. That
#    is the child's true need, which the room it waits for next time is read
#    from. A process started to outlive the child (the model house) may leave
#    the job (BUILD_LOG 1487).
#    THE JOB SETS NO LIMIT (BUILD_LOG 1491). From BUILD_LOG 1481 to 1490 the
#    job's memory was capped at the room given. Measured 2026-11-09/10 from
#    Windows' own record: a child that reached its cap did not fail cleanly -
#    python crashed inside torch (c10.dll, access violation, 22:50 and 22:52),
#    and a child that could not even start under a cap raised Windows' red
#    "unable to start correctly" box (0xc000012d, the commitment limit, and
#    0xc0000142; at 21:36, 23:03 and 02:59). A need learned from a child that
#    died at its cap was the cap, not the need. A cap is a set limit, and
#    "there should never be a hard cap anywhere ever". What keeps the machine
#    from being overrun is the wait for room before a child starts, the load
#    fitted to the room it was handed, and memory given back - not a wall.
#    Elsewhere the peak is read by looking at the child and its children each
#    time the supervisor wakes.
#  User intention (Andrew, 2026-11-09 17:45): "get the ram use down to
#    reasonable levels and get it to be adaptive to what it has access to."
#    (BUILD_LOG 1481.)
#    2026-11-05: "There should never be a hard cap anywhere ever - it goes
#    against the design principles." 2026-11-10 03:05, on the red error boxes:
#    "There's some sort of conflict that's happening between the libraries
#    you're using and the availabilities of the machine." (BUILD_LOG 1491.)
# ============================================================================
"""A child in a fence that measures: its true peak kept by Windows, no limit set."""
from __future__ import annotations

import os


def fence(pid: int, cap: int):
    """Intention: a Windows job where there are job objects, else a looking fence; a fence that cannot be made looks."""
    if os.name == "nt":
        try:
            return WindowsJob(pid, cap)
        except OSError:  # fault: ok - an unfenced child is still measured
            pass
    return LookedPeak(pid)


class LookedPeak:
    """The most a child and its children were seen to hold, by looking."""

    capped = False

    def __init__(self, pid: int) -> None:
        """Intention: the child to look at; nothing seen yet."""
        self.pid = int(pid)
        self.most = 0

    def look(self) -> None:
        """Intention: the child's and its children's working sets now; the most kept."""
        import psutil
        try:
            proc = psutil.Process(self.pid)
            procs = [proc] + proc.children(recursive=True)
        except Exception:  # fault: ok - a child gone holds nothing now
            return
        now = 0
        for one in procs:
            try:
                now += int(one.memory_info().rss)
            except Exception:  # fault: ok - one gone mid-look holds nothing
                continue
        self.most = max(self.most, now)

    def peak(self) -> int:
        """Intention: the most seen."""
        return self.most

    def close(self) -> None:
        """Intention: nothing held."""


class WindowsJob:
    """A Windows job object around one child: its peak kept by Windows, and no limit set on it."""

    # Intention (BUILD_LOG 1491): nothing is capped, and whoever asks is told so.
    capped = False

    def __init__(self, pid: int, cap: int) -> None:
        """Intention: the job made, the child put in it; OSError when Windows refuses any part. `cap` is the room
        the child was given - kept for whoever reads it, never enforced."""
        import ctypes
        self.k = ctypes.WinDLL("kernel32", use_last_error=True)
        self.k.CreateJobObjectW.restype = ctypes.c_void_p
        self.k.OpenProcess.restype = ctypes.c_void_p
        self.job = self.k.CreateJobObjectW(None, None)
        if not self.job:
            raise OSError(ctypes.get_last_error(), "CreateJobObject")
        self.cap(cap)
        handle = self.k.OpenProcess(_SET_QUOTA | _TERMINATE, False, int(pid))
        if not handle:
            self.close()
            raise OSError(ctypes.get_last_error(), "OpenProcess")
        try:
            if not self.k.AssignProcessToJobObject(ctypes.c_void_p(self.job), ctypes.c_void_p(handle)):
                self.close()
                raise OSError(ctypes.get_last_error(), "AssignProcessToJobObject")
        finally:
            self.k.CloseHandle(ctypes.c_void_p(handle))

    def cap(self, cap: int) -> None:
        """Intention (BUILD_LOG 1491): the room the child was given is remembered and NO LIMIT IS SET. A job that
        was limited before is set free by this same call."""
        import ctypes
        self.room = int(cap)
        info = _extended()()
        # Intention (BUILD_LOG 1487): a process the child starts to outlive it (the model house) may leave the fence;
        # without this it would live for ever inside a dead child's room.
        info.BasicLimitInformation.LimitFlags = _BREAKAWAY_OK
        if not self.k.SetInformationJobObject(ctypes.c_void_p(self.job), _EXTENDED_INFO, ctypes.byref(info),
                                              ctypes.sizeof(info)):
            raise OSError(ctypes.get_last_error(), "SetInformationJobObject")

    def look(self) -> None:
        """Intention: nothing to do - Windows keeps the peak."""

    def peak(self) -> int:
        """Intention: the most the job ever used, as Windows counted it; nought when it cannot be read."""
        import ctypes
        if not self.job:
            return 0
        info = _extended()()
        if not self.k.QueryInformationJobObject(ctypes.c_void_p(self.job), _EXTENDED_INFO, ctypes.byref(info),
                                                ctypes.sizeof(info), None):
            return 0
        return int(info.PeakJobMemoryUsed)

    def close(self) -> None:
        """Intention: the job's handle given back; the child is not ended by it."""
        import ctypes
        if self.job:
            self.k.CloseHandle(ctypes.c_void_p(self.job))
            self.job = None


# Intention: the Windows names, from winnt.h.
_SET_QUOTA, _TERMINATE = 0x0100, 0x0001
_BREAKAWAY_OK = 0x00000800
_EXTENDED_INFO = 9


def _extended():
    """Intention: JOBOBJECT_EXTENDED_LIMIT_INFORMATION, built only where ctypes is asked for it."""
    import ctypes

    class Basic(ctypes.Structure):
        """Intention: JOBOBJECT_BASIC_LIMIT_INFORMATION."""
        _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                    ("LimitFlags", ctypes.c_uint32), ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", ctypes.c_uint32),
                    ("Affinity", ctypes.c_size_t), ("PriorityClass", ctypes.c_uint32),
                    ("SchedulingClass", ctypes.c_uint32)]

    class Io(ctypes.Structure):
        """Intention: IO_COUNTERS."""
        _fields_ = [(name, ctypes.c_uint64) for name in ("ReadOperationCount", "WriteOperationCount",
                                                         "OtherOperationCount", "ReadTransferCount",
                                                         "WriteTransferCount", "OtherTransferCount")]

    class Extended(ctypes.Structure):
        """Intention: JOBOBJECT_EXTENDED_LIMIT_INFORMATION."""
        _fields_ = [("BasicLimitInformation", Basic), ("IoInfo", Io), ("ProcessMemoryLimit", ctypes.c_size_t),
                    ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcessMemoryUsed", ctypes.c_size_t),
                    ("PeakJobMemoryUsed", ctypes.c_size_t)]

    return Extended
