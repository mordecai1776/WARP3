# WARP3/warp2/work/background_room.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/background_room.py
#  Used by   : projects/behemoth_eye/eye/keeping.py (machine: the line
#              make_room keeps the machine within), warp2/work/memory_gate.py
#              (floor_bytes: the one floor the runner and the picture work
#              keep), and anything else that asks how much room the rest of
#              the machine needs. Kept in warp2 so every process and both
#              import names of the Eye share one room.
#  Uses      : psutil, projects/behemoth_eye/eye/save_pace.py (SavePace:
#              how often to look).
#  Description:
#    The room the rest of the machine needs. The WARP may run full tilt, but
#    the machine always has something else running beside it, and the WARP
#    must leave room for it. The room is measured, never set: the largest
#    program outside the WARP seen on this machine (its working set, the
#    memory it really uses), kept as the most seen so far. While the
#    machine's free memory is less than that, the WARP gives memory back.
#    The largest is found by size first; only the biggest few command lines are
#    read (BUILD_LOG 1480).
#    The model servers the WARP asks (Ollama's) are the WARP's own, not a
#    program beside it (BUILD_LOG 1481).
#    A program that runs a script or a module is that script, not the
#    interpreter - each keeps its own most (BUILD_LOG 2943).
#  User intention (Andrew, 2026-11-08 15:39): "we can't have the program
#    taking up the entire RAM of the device ... it needs to be an adaptive
#    system to where it can run full tilt, but it needs to ... at least leave
#    enough for a simple game like Oxygen Not Included to run in the
#    background." Measured that day: the runner held 10 GB private on a
#    16.8 GB machine, 8 GB of it pushed to the page file, and one step ran
#    five hours.
#    2026-11-08 17:10, Andrew: "It says its still not running fix it" - the
#    runner waited with Oxygen Not Included open: the room was asked for
#    again on top of the game already holding it (4 GB more free while the
#    game used 4 GB), which a machine with the game open never has. The room
#    still to keep is the most the program needed less what it holds now
#    (BUILD_LOG 1444).
#    2026-11-11 21:03, Andrew: "it should not hold water for things not
#    running to be adaptive it should adapt to the current state to adapt to
#    a future event isnt adaptive its cautious that is not the rule" - nothing
#    is kept for a program that is not running now (BUILD_LOG 1548).
# ============================================================================
"""How much memory the WARP leaves free for the rest of the machine."""
from __future__ import annotations

import os
import time
from pathlib import Path

from projects.behemoth_eye.eye.save_pace import SavePace

# Intention: memory the system itself keeps for its own book-keeping, shown as processes; they
# are not a program the person runs beside the WARP. Names, not sizes.
NOT_A_PROGRAM = frozenset({"system", "registry", "memcompression", "system idle process", "idle", "secure system"})

# Intention (BUILD_LOG 1481): the model servers the WARP asks (models.json) are its own, not a program the person
# runs beside it. Counted as outside (measured 2026-10-29 to 11-09: up to 12 GB of llama-server), the WARP kept room
# free for its own models on top of the models themselves. Names, not sizes.
WARP_SERVERS = frozenset({"ollama.exe", "ollama", "ollama app.exe", "llama-server.exe", "llama-server",
                          "ollama_llama_server.exe", "ollama_llama_server"})


def _warp_root() -> str:
    """Intention: the WARP3 folder, so its own processes (runner, children, tests, the window) are not counted as outside."""
    return str(Path(__file__).resolve().parents[2]).lower()


class OutsideLook:
    """One look at the machine: the largest program outside the WARP, and what is free now.

    Intention: the smallest thing that reads the processes once; a process that cannot be read
    is passed over, as it is not this look's to explain.
    """

    def __init__(self, root: str = "") -> None:
        """Intention: the WARP3 folder to tell the WARP's own processes by; the running WARP's own when not given."""
        self.root = (root or _warp_root()).lower()

    def _ours(self, proc) -> bool:
        """Intention: a process of the WARP itself - any whose command line names the WARP3 folder, or one of the model
        servers it asks."""
        name = str((getattr(proc, "info", None) or {}).get("name") or "").lower()
        if name in WARP_SERVERS:
            return True
        try:
            line = " ".join(proc.cmdline() or []).lower()
        except Exception:  # fault: ok - a process that will not show its command line is not ours to count
            return False
        return self.root in line

    def largest(self) -> tuple:
        """(working-set bytes, name) of the largest program outside the WARP right now.

        Intention (BUILD_LOG 1480, measured 2026-11-09: one look took 8 s in the window and stalled its health card):
        the sizes are read for every process, which is cheap, and the command line - the costly part - only for the
        largest, going down until one is not the WARP's own. Most looks read one command line, not dozens.
        """
        import psutil
        sized = []
        for proc in psutil.process_iter(["name", "memory_info"]):
            try:
                name = str(proc.info.get("name") or "")
                rss = int(getattr(proc.info.get("memory_info"), "rss", 0) or 0)
            except Exception:  # fault: ok - a process gone mid-look is skipped
                continue
            if rss > 0 and name.lower() not in NOT_A_PROGRAM and proc.pid != os.getpid():
                sized.append((rss, name, proc))
        sized.sort(key=lambda item: -item[0])
        self.seen = {}
        for rss, name, proc in sized:
            if not self._ours(proc):
                self.seen = self.who(proc)
                return rss, self.program(proc, name)
        return 0, ""

    @staticmethod
    def program(proc, name: str) -> str:
        """Which program a process is: its name, and for one that runs another thing what it runs.

        Intention (BUILD_LOG 2943; Andrew 2026-11-11 21:03: "it should not hold water for things not running ... it
        should adapt to the current state"): a program given a script or a module to run - `python diag.py`,
        `python -m some.server` - is that script, not the interpreter: the most one script ever held says nothing of
        another. The room was kept by the name alone, so every python on the machine was kept the room of the
        biggest python ever seen. Read live 2026-12-14: 4,288 MB kept for a new script holding about 500 MB because
        a different script had held 5,065 MB two hours before - and from 2026-12-13 04:40Z to 2026-12-14 21:22Z, 37
        refusals of the warp's steps named some python.exe. So: the name, then the first word after it on the
        command line that is not an option, without its folder. A program started with no such word (a game, a
        browser's own parts) is its name alone, as before; so is one whose command line will not show.
        """
        try:
            words = [str(word) for word in (proc.cmdline() or [])][1:]
        except Exception:  # fault: ok - a command line that will not show leaves the program its name alone
            words = []
        for word in words:
            if word and not word.startswith("-"):
                return f"{name} {Path(word.replace(chr(92), '/')).name}"
        return name

    @staticmethod
    def who(proc) -> dict:
        """{"pid", "parent_pid", "parent", "started"} of one process; a part that cannot be read is None (not shown).

        Intention (BUILD_LOG 2901; Muse 3645, 2026-12-12: "have owed_to carry ... the process id, the parent process id
        and parent name if seen, and the start time if seen. That makes the own-or-outside call checkable from the
        line itself"): whether the warp started the program is told by its parent, not its name. Read only for the
        one program found, so the look stays cheap (BUILD_LOG 1480). A parent gone or unreadable is filed as None,
        never guessed.
        """
        said = {"pid": getattr(proc, "pid", None), "parent_pid": None, "parent": None, "started": None}
        try:
            said["parent_pid"] = int(proc.ppid())
        except Exception:  # fault: ok - a parent id that cannot be read is filed as not shown
            pass
        try:
            parent = proc.parent()
            said["parent"] = str(parent.name()) if parent is not None else None
        except Exception:  # fault: ok - a parent gone or hidden is filed as not shown
            pass
        try:
            said["started"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(float(proc.create_time())))
        except Exception:  # fault: ok - a start time that cannot be read is filed as not shown
            pass
        said["chain"] = OutsideLook.chain(getattr(proc, "pid", None))
        return said

    @staticmethod
    def chain(pid, most: int = 8, parents=None, open_proc=None) -> list:
        """[{"pid", "name", "started"}, ...] from the program up through its parents, as seen; stops at the top, at
        `most` steps, or at the first step that cannot be read (that step filed with None, never jumped over).

        Intention (BUILD_LOG 2902; Muse 3648, 2026-12-12: "Show the grandparent chain up to the runner pid too ...
        File the whole chain as seen ... If a step cannot be read, file null there and stop"): a command line is
        words another copy can carry; the chain of pids with start times ties the program to who started it. The
        parent ids come from ONE snapshot of the machine (psutil's ppid_map) when it can be had, so the links are
        read at one moment; names and start times are read per step after it. A parent that started AFTER its
        child is a reused pid, not the parent: filed as None and the walk stops. `parents`/`open_proc` are given
        by tests."""
        import psutil
        if parents is None:
            try:
                parents = dict(psutil._psplatform.ppid_map())
            except Exception:  # fault: ok - without the one snapshot each parent id is read per step
                parents = None
        open_proc = open_proc or psutil.Process
        steps, child_started = [], None
        while pid and len(steps) < most:
            step = {"pid": int(pid), "name": None, "started": None}
            try:
                proc = open_proc(pid)
                started = float(proc.create_time())
                name = str(proc.name())
                up = parents.get(pid) if parents is not None else int(proc.ppid())
            except Exception:  # fault: ok - a step that cannot be read is filed as not shown and the walk stops
                steps.append(step)
                break
            if child_started is not None and started > child_started:
                steps.append(step)  # a pid reused after the real parent died - not this program's parent
                break
            step["name"] = name
            step["started"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(started))
            steps.append(step)
            if not up or int(up) == int(pid):
                break
            pid, child_started = int(up), started
        return steps

    @staticmethod
    def free() -> tuple:
        """(free bytes, total bytes) of the machine's memory now."""
        import psutil
        vm = psutil.virtual_memory()
        return int(vm.available), int(vm.total)


class BackgroundRoom:
    """The room kept free for the rest of the machine: what the largest outside program seen so far may still grow
    by, while it is running.

    Intention: kept in a small file beside the Eye, so the most it ever needed is remembered across
    restarts; nothing is kept for it while it is not running (BUILD_LOG 1548). The processes are looked at only as often
    as the look is worth its own measured cost (SavePace), so asking is cheap.
    """

    def __init__(self, path: Path | None = None, look: OutsideLook | None = None) -> None:
        """Intention: the room remembered from its file (none kept when no file), and how the machine is looked at."""
        self.path = Path(path) if path is not None else None
        self.look = look or OutsideLook()
        self.pace = SavePace()
        self.peaks: dict = {}
        self.most, self.by = self._read()
        self.now = (0, "")
        self.now_who: dict = {}

    def _read(self) -> tuple:
        """Intention: the most seen and by which program, from the record beside the Eye; nothing kept is a fresh start."""
        if self.path is None:
            return 0, ""
        from warp2.record.kept_file import UnreadableKept, read_kept
        try:
            kept = read_kept(self.path, {})
        except UnreadableKept:  # fault: ok - an unreadable record is left as it is; the room is measured again
            return 0, ""
        raw_peaks = kept.get("peaks")
        if isinstance(raw_peaks, dict):
            self.peaks = {str(k).lower(): int(v) for k, v in raw_peaks.items()
                          if str(k).lower() not in WARP_SERVERS and int(v or 0) > 0}
        by = str(kept.get("by", ""))
        # Intention (BUILD_LOG 1481): a most kept for one of the WARP's own model servers was never room for the rest
        # of the machine; it is measured again.
        if by.lower() in WARP_SERVERS:
            return 0, ""
        most = int(kept.get("most", 0))
        if by and most > 0:
            self.peaks[by.lower()] = max(most, self.peaks.get(by.lower(), 0))
        return most, by

    def _write(self) -> None:
        """Intention: the most seen kept whole beside the Eye, so a restart remembers it."""
        if self.path is None:
            return
        from warp2.record.kept_file import write_kept
        try:
            write_kept(self.path, {"most": self.most, "by": self.by, "peaks": dict(self.peaks),
                                   "when": time.strftime("%Y-%m-%d %H:%M:%S")})
        except OSError:  # fault: ok - the room is still kept in memory; the file is only its memory across restarts
            pass

    def measured(self) -> bool:
        """Intention: whether this room has seen any outside program on the machine (now or before)."""
        return self.most > 0 or self.now[0] > 0 or bool(self.peaks)

    def needed(self) -> int:
        """The bytes still to keep free for the rest of the machine, looking again when a look is due."""
        self._look_when_due()
        return self.owed()

    def owed(self) -> int:
        """The room not yet taken by the program that is running now: its most, less what it holds now.

        Intention (2026-11-08 17:10, BUILD_LOG 1444): while the game runs it already holds its memory, and that is
        counted in what the machine uses; asking for its whole room again on top of it is counting it twice, and the
        WARP waited for memory it could never have. Room for it to grow back to its most is still kept while it runs.
        Intention (Andrew, 2026-11-11 21:03; BUILD_LOG 1548): "it should not hold water for things not running to be
        adaptive it should adapt to the current state to adapt to a future event isnt adaptive its cautious that is
        not the rule" - when the program is not running now, nothing is kept for it. (Before this, all of its room
        was kept so it could open again: measured that night, 5.7 GB kept for a game that was closed, with 4.6 GB
        free, so nothing of the warp ran.)
        """
        size, name = self.now
        if name and name == self.by:
            return max(0, self.most - size)
        if name:
            return max(0, self.peaks.get(name.lower(), 0) - size)
        return 0

    def _look_when_due(self) -> None:
        """Intention: one look at the machine, only as often as it is worth its cost; the largest kept as the most."""
        if self.pace.due():
            started = self.pace.began()
            try:
                size, name = self.look.largest()
            except Exception:  # fault: ok - without a look the last room stands
                size, name = 0, ""
            self.pace.ended(started)
            self.now = (size, name)
            self.now_who = dict(getattr(self.look, "seen", None) or {})
            wrote = False
            if name and size > self.peaks.get(name.lower(), 0):
                self.peaks[name.lower()] = size
                wrote = True
            if size > self.most:
                self.most, self.by = size, name
                wrote = True
            if wrote:
                self._write()

    def owed_to(self) -> dict:
        """{"name", "most", "now"}: which program the room is kept for, the most it was seen to hold and what it
        holds now, in bytes - from the last look, with no new look.

        Intention (BUILD_LOG 2900; Muse 3640, 2026-12-12: "File the owed breakdown once - what parts, how each part
        is sized - so the reserve itself can be graded, not just obeyed"): ten refusals on 2026-12-12 carried owed
        3102-6236 MB and nothing said whom it was kept for. The same rule as owed(), said by its parts.
        Intention (BUILD_LOG 2901; Muse 3645): beside them, who the program is - its pid, its parent's pid and name,
        and when it started, from the same look (None where not shown) - so own-or-outside is checked by parent.
        """
        size, name = self.now
        who = {key: self.now_who.get(key) for key in ("pid", "parent_pid", "parent", "started", "chain")}
        if name and name == self.by:
            return {"name": name, "most": int(self.most), "now": int(size), **who}
        if name:
            return {"name": name, "most": int(self.peaks.get(name.lower(), 0)), "now": int(size), **who}
        return {"name": "", "most": 0, "now": 0, **who}

    def line(self) -> tuple:
        """(in use plus the room kept, the machine's size) in bytes - over the size means give memory back.

        Intention: the same shape keeping.room gives make_room (held, size), so the one rule lets a
        pair go: what the machine uses, plus what the rest of it needs kept free, must fit the machine.
        """
        free, total = self.look.free()
        return (total - free) + self.needed(), total


_ROOM: dict = {}


def background_room(folder: Path | None = None) -> BackgroundRoom:
    """Intention: one room per process (and per record file), so its look's pace and most-seen are shared; asked
    without a folder, the room already kept beside the Eye, when there is one."""
    if folder is None and _ROOM:
        return next(iter(_ROOM.values()))
    key = str(folder) if folder is not None else ""
    if key not in _ROOM:
        _ROOM[key] = BackgroundRoom(Path(folder) / "background_room.json" if folder is not None else None)
    return _ROOM[key]
