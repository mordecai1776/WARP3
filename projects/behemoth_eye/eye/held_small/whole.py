# WARP2/projects/behemoth_eye/eye/held_small/whole.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/held_small/whole.py
#  Used by   : the command lane (run once over the Eye's saved pairs),
#              eye/held_small/tests/.
#  Uses      : eye/held_small/door.py (PairDoor - the same door the Eye
#              writes and reads through), same.py (parts); behemoth_eye/pairs/pop_source.py (so a pair
#              file can be read); warp2/record/kept_file.py (what was found
#              is kept through it); torch; (stdlib) time, pathlib.
#  Description:
#    EVERY SAVED PAIR HELD SMALL, READ BACK, COMPARED AND TIMED. For each
#    pair file: read it, keep it small (its tensors into the book, its
#    structure with tags into pairs_small/<same name>.tags, stamped for the
#    file as it is now - through the Eye's own door, BUILD_LOG 1547), then read it back
#    from the book and compare it with the file bit for bit. A second pass
#    times reading each pair from its file and from the book, both already
#    read once, so neither is helped by the disk's memory. The pair files
#    are only read - nothing of the Eye's is changed or replaced. Says its
#    progress as it goes and writes what it found to <small>/held.json.
#  User intention (Andrew, 2026-11-11 16:53): "yes and get something in for
#    when the other part is done". Rule: "long scripts show progress".
#    BUILD_LOG 1535.
# ============================================================================
"""Every saved pair held small against one tensor book, proven to read back the same, and timed."""
from __future__ import annotations

import time
from pathlib import Path

import torch

from .door import PairDoor
from .same import parts


def _read_file(path: Path):
    """Intention: a pair file read the way the Eye reads it (eye/keeping.py), onto the processor."""
    import behemoth_eye.pairs.pop_source  # noqa: F401 - a pair file names its classes from here
    return torch.load(path, weights_only=False, map_location="cpu")


class HeldSmall:
    """Intention: the Eye's pairs folder held small in the folder beside it, through the Eye's own door."""

    def __init__(self, pairs, read=_read_file, say=print) -> None:
        """Intention: the pair files, how a pair file is read, where progress is said."""
        self.pairs = Path(pairs)
        self.door = PairDoor(self.pairs)
        self.small = self.door.small
        self.read = read
        self.say = say

    def hold(self) -> dict:
        """Intention: every pair kept small and proven the same; what was found, also written to held.json."""
        files = sorted(self.pairs.glob("*.pt"))
        found = {"pairs": len(files), "same": 0, "parted": [], "unread": [], "not_kept": [], "file_bytes": 0,
                 "structure_bytes": 0}
        began = time.time()
        for at, path in enumerate(files, 1):
            try:
                saved = self.read(path)
            except Exception as err:  # fault: ok - a pair file that cannot be read is said and left as it is
                found["unread"].append({"pair": path.name, "why": f"{type(err).__name__}: {err}"})
                continue
            back = self.door.read(path) if self.door.keep(path, saved) else None
            if back is None:
                found["not_kept"].append(path.name)
                continue
            said = parts(saved, back)
            if said:
                found["parted"].append({"pair": path.name, "where": said})
            else:
                found["same"] += 1
            found["file_bytes"] += path.stat().st_size
            found["structure_bytes"] += (self.small / (path.stem + ".tags")).stat().st_size
            self.say(f"held {at} of {len(files)}  same {found['same']}  parted {len(found['parted'])}  "
                     f"not kept {len(found['not_kept'])}  {time.time() - began:.0f}s", flush=True)
        book = self.door._form().book
        found["tensors_kept"] = book.count()
        found["tensors_already_kept"] = book.kept_again
        found["book_bytes"] = book.size()
        found.update(self._timed(files))
        self.door.close()
        from warp2.record.kept_file import write_kept
        write_kept(self.small / "held.json", found)
        return found

    def _timed(self, files: list) -> dict:
        """Intention: seconds to read every pair from its file and from the book, each already read once."""
        from_file = from_book = 0.0
        slower = 0
        for at, path in enumerate(files, 1):
            start = time.perf_counter()
            self.read(path)
            middle = time.perf_counter()
            back = self.door.read(path)
            end = time.perf_counter()
            if back is None:
                continue
            from_file += middle - start
            from_book += end - middle
            slower += (end - middle) > (middle - start)
            self.say(f"timed {at} of {len(files)}  from files {from_file:.1f}s  from the book {from_book:.1f}s", flush=True)
        return {"seconds_from_files": from_file, "seconds_from_book": from_book, "pairs_slower_from_book": slower}
