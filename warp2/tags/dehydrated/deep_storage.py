# WARP3/warp2/tags/dehydrated/deep_storage.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/dehydrated/deep_storage.py
#  Used by   : warp2/work/side/keep_kg_small.py (each turn, after the closed
#              segments are written small), tests/.
#  Uses      : warp2/tags/dehydrated/lane_source.py (which segments are held
#              small, and each one's sha256), warp2/record/kept_file.py;
#              stdlib hashlib, shutil, time, pathlib.
#  Description:
#    THE ORIGINAL TEXT OF A SEGMENT HELD SMALL GOES TO DEEP STORAGE. Where
#    deep storage is, is kept in <lane>/dehydrated/deep_storage.json
#    ({"folder": ...}); with none kept, nothing is sent. A closed segment
#    that is held small is copied there, the copy is checked against the
#    sha256 the small form kept of the original, and only then is the
#    original taken out of the lane's archive folder - so the small form is
#    the only thing there. A copy that is not the same, or a deep storage
#    that cannot be reached (a drive not plugged in), leaves the original
#    where it is and says so; it is tried again next turn.
#    1653c (Andrew 2026-11-15 00:56: "if we have the old files ... in exact
#    forms we can free up at least disk space removing the originals"): an
#    original whose small form gives back its very bytes (the sha256 kept of
#    it, worked out again from the small form now) is taken out with no copy
#    (deep storage is on the same disk; a copy frees nothing), and `free`
#    takes such originals out of deep storage too.
#  User intention (Andrew, 2026-11-12 09:38): "The small form of the kg should
#    be the only thing there and not in deep storage". Asked where the
#    originals go as deep storage: C:\WARP2_deep_storage, a folder on this
#    machine outside the warp and outside OneDrive. (BUILD_LOG 1569.)
# ============================================================================
"""A held segment's original text sent to deep storage, checked there before it leaves the lane."""
from __future__ import annotations

import hashlib
import shutil
import time
from pathlib import Path

PLACE = "deep_storage.json"


def sha256_of(path) -> str:
    """Intention: a file's sha256, read a piece at a time."""
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(2 ** 20), b""):
            digest.update(block)
    return digest.hexdigest()


class DeepStorage:
    """Intention: for one lane folder, where its originals go and the sending of them."""

    def __init__(self, lane_folder) -> None:
        """Intention: the folder the lane's live file sits in."""
        self.lane = Path(lane_folder)
        self.place = self.lane / "dehydrated" / PLACE

    def folder(self):
        """Intention: where deep storage is, or None when none has been said."""
        from warp2.record.kept_file import read_kept
        kept = read_kept(self.place, {})
        said = str((kept if isinstance(kept, dict) else {}).get("folder") or "")
        return Path(said) if said else None

    def set(self, folder) -> None:
        """Intention: where deep storage is, kept."""
        from warp2.record.kept_file import write_kept
        write_kept(self.place, {"folder": str(folder)})

    def send(self, stem: str = "tags") -> dict:
        """Intention: {"sent", "left", "why"} - every original in the archive folder that is held small against web
        tags taken out of the lane. (1653c) When its small form gives back its very bytes (the sha256 kept of the
        original, worked out again from the small form now), it is taken out with no copy - nothing is lost and the
        disk is freed (Andrew 2026-11-15 00:56); otherwise it is copied to deep storage and checked there first, as
        before."""
        from warp2.tags.dehydrated.lane_source import LaneSource
        source = LaneSource(self.lane)
        held = source._tagged.record() if source._tagged is not None else {}
        waiting = [path for path in sorted((self.lane / "archive").glob(f"{stem}-*.jsonl")) if path.name in held]
        folder = self.folder()
        done = {"sent": 0, "left": len(waiting), "why": "", "removed": 0}
        if not waiting:
            return done
        for path in waiting:
            if gives_back(source, path.name, held[path.name]["sha256_of_original"]):
                path.unlink()
                done["removed"] += 1
                done["left"] -= 1
                continue
            if folder is None:
                return {**done, "why": "no deep storage has been said"}
            try:
                folder.mkdir(parents=True, exist_ok=True)
            except OSError as err:
                return {**done, "why": f"deep storage {folder} cannot be reached ({type(err).__name__}: {err})"}
            to = folder / path.name
            try:
                shutil.copyfile(path, to)
                same = sha256_of(to) == held[path.name]["sha256_of_original"]
            except OSError as err:
                return {**done, "why": f"{path.name} could not be copied to deep storage ({type(err).__name__}: {err})"}
            if not same:
                return {**done, "why": f"{path.name} in deep storage is not the same as the original; it stays in the lane"}
            path.unlink()
            done["sent"] += 1
            done["left"] -= 1
        return done

    def free(self, seconds: float | None = None, clock=time.monotonic) -> dict:
        """Intention (1653c; Andrew 2026-11-15 00:56: "if we have the old files ... in exact forms we can free up at
        least disk space removing the originals"): {"removed", "bytes", "left", "why"} - the originals sent to deep
        storage before whose small form gives back their very bytes, taken out of deep storage; one that does not
        stays. As far as the seconds go; the next call carries on."""
        from warp2.tags.dehydrated.lane_source import LaneSource
        folder = self.folder()
        done = {"removed": 0, "bytes": 0, "left": 0, "why": ""}
        if folder is None or not folder.is_dir():
            return {**done, "why": "no deep storage has been said"}
        source = LaneSource(self.lane)
        held = source._tagged.record() if source._tagged is not None else {}
        there = sorted(path for path in folder.glob("*.jsonl") if path.name in held)
        began = clock()
        for at, path in enumerate(there):
            if seconds is not None and clock() - began >= float(seconds):
                done["left"] = len(there) - at
                break
            if not gives_back(source, path.name, held[path.name]["sha256_of_original"]):
                done["why"] = f"{path.name}: its small form does not give back its very bytes; it stays"
                continue
            size = path.stat().st_size
            path.unlink()
            done["removed"] += 1
            done["bytes"] += size
        return done


def gives_back(source, name: str, sha: str) -> bool:
    """Intention (1653c): whether a segment's small form gives back its original's very bytes - every line, as it was
    written, run through sha256 and compared with the sha256 kept when it was made small."""
    digest = hashlib.sha256()
    try:
        for line in source._which(name)._reader(name).lines():
            digest.update(line)
    except (KeyError, OSError, ValueError):  # fault: ok a segment that cannot be read whole is not shown to come back, so its original stays
        return False
    return digest.hexdigest() == sha
