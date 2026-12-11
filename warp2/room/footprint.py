# WARP3/warp2/room/footprint.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/footprint.py
#  Used by   : projects/behemoth_eye/eye/held_small/upkeep.py (one_turn: `steer` once a turn, at most once an
#              hour), anything that wants to know whether the warp is over its disk limit (`over_limit`).
#  Uses      : warp2/record/kept_file.py (footprint.json read and written whole); (stdlib) ctypes, os,
#              subprocess, time, pathlib.
#  Description:
#    THE WARP'S WHOLE DISK FOOTPRINT, AND A LIMIT IT TRIES TO STAY AT. The footprint is everything the warp keeps
#    on the disk: its own folder (WARP3, state included), its seed folder beside it (WARP3_SEED), its folder in
#    the machine's local app data (%LOCALAPPDATA%\WARP3) and the spill folders in the temporary folder. It is
#    measured as the disk really holds it (a compressed file counts at its compressed size).
#    When the footprint is over the limit, the warp steers back under it WITHOUT LOSING ANYTHING: the folders that
#    are kept but seldom read - the kept-back books, the seed's copy of the Eye, Eyes set aside - are put under the
#    disk's own compression (NTFS; every byte reads back exactly as it was, and files written there later are
#    compressed as they are written). Spill folders left by processes that ended are swept. Nothing is deleted,
#    nothing is moved off the machine, and the seed still carries the whole Eye - only kept smaller on the disk.
#    If it is still over after that, it says so (`over_limit`, `reading`), so the person can choose what to let go.
#    Measured 2026-12-10: a kept-back page compressed 137 to 1 and a seed page 3.4 to 1, both reading back the same.
#  User intention (Andrew, 2026-12-10 22:07: "The warp should have a 200 gb limit it trys to stay at"; 21:57: "This
#    is why we build in safeguards find out why it filled up my computer fix it and then get better things in
#    place"; earlier: "I have never said to limit the eye nor not the kg" - so the limit never limits what is kept).
# ============================================================================
"""The warp's whole disk footprint, and the 200 GB limit it steers back to without losing anything."""
from __future__ import annotations

import os
import subprocess
import tempfile
import time
from pathlib import Path

from warp2.record.kept_file import read_kept, write_kept

LIMIT_SETTING = "WARP3_DISK_LIMIT_GB"
DEFAULT_LIMIT_GB = 200.0
STEER_EVERY_SECONDS = 3600.0
# Intention: folders kept but seldom read, relative to the warp's state folder or to the seed folder.
COLD_IN_STATE = ("models/eye/pairs_small/book_kept_back", "models/eye_set_aside", "house/models_small/book_kept_back",
                 "store/media_small/book_kept_back", "archive", "models_backup")
COLD_IN_SEED = ("eye",)
NOTE = "footprint.json"


def limit_bytes() -> int:
    """Intention: the limit the warp tries to stay at - the setting, else 200 GB."""
    try:
        gb = float(os.environ.get(LIMIT_SETTING, DEFAULT_LIMIT_GB))
    except ValueError:
        gb = DEFAULT_LIMIT_GB
    return int(gb * 2**30)


def on_disk(path: Path) -> int:
    """Intention: the bytes a file really takes on the disk (its compressed size where it is compressed)."""
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes
        get = ctypes.windll.kernel32.GetCompressedFileSizeW
        get.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(wintypes.DWORD)]
        get.restype = wintypes.DWORD
        high = wintypes.DWORD(0)
        low = get(str(path), ctypes.byref(high))
        if low != 0xFFFFFFFF or ctypes.GetLastError() == 0:
            return (int(high.value) << 32) + int(low)
    try:
        st = path.stat()
    except FileNotFoundError:  # fault: ok - a file removed between the listing and the stat takes no room now
        return 0
    return int(getattr(st, "st_blocks", 0) * 512) or int(st.st_size)


class Footprint:
    """Intention: where the warp keeps things, how much the disk holds for it, and steering back under the limit."""

    def __init__(self, root, state=None) -> None:
        """Intention: the warp's folder, its state folder, the seed folder beside it, its local app data folder."""
        self.root = Path(root).resolve()
        self.state = Path(state) if state else self.root / "state"
        self.seed = Path(os.environ.get("WARP3_SEED_DIR") or (self.root.parent / "WARP3_SEED"))
        local = os.environ.get("LOCALAPPDATA")
        self.local = Path(local) / "WARP3" if local else None

    def places(self) -> list:
        """Intention: every folder the warp keeps things in, as (name, folder)."""
        found = [("warp", self.root), ("seed", self.seed)]
        if self.local is not None:
            found.append(("local app data", self.local))
        found += [("spill", p) for p in Path(tempfile.gettempdir()).glob("warp_spilled_*")]
        return [(name, p) for name, p in found if p.exists()]

    def measure(self) -> dict:
        """Intention: {total, limit, over, by_place} in bytes, as the disk holds them now."""
        by = {}
        for name, folder in self.places():
            size = 0
            for dirpath, _, files in os.walk(folder):
                for one in files:
                    size += on_disk(Path(dirpath) / one)
            by[name] = by.get(name, 0) + size
        total = sum(by.values())
        return {"total": total, "limit": limit_bytes(), "over": max(0, total - limit_bytes()), "by_place": by,
                "at": time.time()}

    def cold(self) -> list:
        """Intention: the seldom-read folders that are there."""
        folders = [self.state / rel for rel in COLD_IN_STATE] + [self.seed / rel for rel in COLD_IN_SEED]
        return [f for f in folders if f.is_dir()]

    @staticmethod
    def compress(folder: Path) -> bool:
        """Intention: the folder and everything in it put under the disk's own compression, and the folder marked so
        what is written there later is compressed too. Every byte reads back the same. Windows only."""
        if os.name != "nt":
            return False
        done = subprocess.run(["compact", "/c", "/s:" + str(folder), "/i", "/q"], capture_output=True, text=True)
        # Intention: /s marks the folders under it, not the folder named; marked too, so what is written there later
        # is compressed as it is written.
        mark = subprocess.run(["compact", "/c", str(folder)], capture_output=True, text=True)
        return done.returncode == 0 and mark.returncode == 0

    def steer(self, say=lambda line: None) -> dict:
        """Intention: over the limit - the cold folders compressed and orphaned spills swept, then measured again.
        Under it - nothing done. Said and kept in the state folder's footprint.json."""
        before = self.measure()
        done = {"before": before["total"], "limit": before["limit"], "compressed": [], "spill_swept": 0}
        if before["over"] > 0:
            try:
                from behemoth_eye.eye.relations.spilled import sweep_orphaned_spills
                done["spill_swept"] = int(sweep_orphaned_spills())
            except Exception:  # fault: ok - a warp without the Eye's spill folders has none to sweep
                pass
            for folder in self.cold():
                if self.compress(folder):
                    done["compressed"].append(str(folder))
            after = self.measure()
        else:
            after = before
        done.update({"after": after["total"], "over": after["over"], "by_place": after["by_place"], "at": time.time()})
        gb = 2**30
        say(f"Disk footprint {after['total'] / gb:.1f} GB of the {after['limit'] / gb:.0f} GB limit"
            + (f" - still {after['over'] / gb:.1f} GB over after compressing what is kept but seldom read;"
               " what to let go is the person's choice" if after["over"] > 0 else ""))
        # Intention (BUILD_LOG 2873): written whole through kept_file; a failed write is raised, not swallowed.
        write_kept(self.state / NOTE, done, indent=1)
        return done


def over_limit(state) -> bool:
    """Intention: was the warp over its limit when last measured (from footprint.json; False when never measured)."""
    # Intention (BUILD_LOG 2873): only a missing footprint.json means never measured; an unreadable one stops.
    return int(read_kept(Path(state) / NOTE, {}).get("over", 0)) > 0


def due(state) -> bool:
    """Intention: is it time to steer again (never more than once an hour)."""
    # Intention (BUILD_LOG 2873): only a missing footprint.json means never measured; an unreadable one stops.
    return time.time() - float(read_kept(Path(state) / NOTE, {}).get("at", 0)) >= STEER_EVERY_SECONDS
