# WARP3/projects/behemoth_eye/eye/held_small/only_small.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/only_small.py
#  Used by   : the command lane (run once on the PC over the live Eye's
#              folder), eye/held_small/tests/test_old_files_go_into_the_book.py.
#  Uses      : eye/held_small/door.py (door_of, keep_only - the same door the
#              running Eye keeps through, which reads each small form back and
#              compares it bit for bit before a file is taken away);
#              behemoth_eye/pairs/pop_source.py (so a pair file can be read);
#              warp2/record/kept_file.py (what was done is kept through it);
#              torch; (stdlib) time, pathlib.
#  Description:
#    THE EYE'S OLD .pt FILES MOVED INTO ITS BOOK. Since 2026-11-21 the Eye
#    keeps every pair and its own files only as small forms, but a pair that
#    has not been saved again since still has its old file. This goes over
#    every .pt file in the Eye's pairs folder and beside it, reads it, and
#    keeps it only small through the Eye's own door. The door reads the
#    small form back and compares it with what the file held, bit for bit;
#    only then is the file taken away. A file that does not read back the
#    same is kept as a whole file - nothing is lost. The retired pairs folder
#    is left as it is: missing_pair.py brings pairs back from those files.
#    Says its progress as it goes and writes what it did to
#    <eye>/pairs_small/only_small.json.
#  User intention (Andrew, 2026-11-21 19:10): "then do so" - the Eye run from
#    its dehydrated book alone. "Keep making improvements". Rule: long
#    scripts show progress.
# ============================================================================
"""Every old .pt file of the Eye kept only in its tensor book, each proven to read back the same before it goes."""
from __future__ import annotations

import sys
import time
from pathlib import Path

import torch

from .door import PAIRS_FOLDER, SMALL, door_of


def _read_file(path: Path):
    """Intention: a .pt file read the way the Eye reads it (eye/keeping.py), onto the processor."""
    import behemoth_eye.pairs.pop_source  # noqa: F401 - a pair file names its classes from here
    return torch.load(path, weights_only=False, map_location="cpu")


class OnlySmall:
    """Intention: one Eye folder's old .pt files moved into its book, through the Eye's own door."""

    def __init__(self, home, read=_read_file, say=print) -> None:
        """Intention: the Eye's folder (where eye.pt would be), how a file is read, where progress is said."""
        self.home = Path(home)
        self.pairs = self.home / PAIRS_FOLDER
        self.read = read
        self.say = say

    def files(self) -> list:
        """Intention: every .pt file the Eye still has - its pairs and its own beside them - smallest first, so the
        most files are done soonest."""
        found = list(self.pairs.glob("*.pt")) + list(self.home.glob("*.pt"))
        return sorted(found, key=lambda p: p.stat().st_size)

    def move(self) -> dict:
        """Intention: every file kept only small and proven; what was done, also written to only_small.json."""
        files = self.files()
        done = {"files": len(files), "moved": 0, "bytes_given_back": 0, "kept_as_files": [], "unread": []}
        began = time.time()
        for at, path in enumerate(files, 1):
            size = path.stat().st_size
            try:
                saved = self.read(path)
            except Exception as err:  # fault: ok - a file that cannot be read is said and left as it is
                done["unread"].append({"file": str(path.relative_to(self.home)), "why": f"{type(err).__name__}: {err}"})
                continue
            door_of(self.pairs).keep_only(path, saved)   # the Eye's own files share its pairs' book
            if path.exists():
                done["kept_as_files"].append(str(path.relative_to(self.home)))
            else:
                done["moved"] += 1
                done["bytes_given_back"] += size
            self.say(f"{at} of {len(files)}  moved {done['moved']}  kept as files {len(done['kept_as_files'])}  "
                     f"unread {len(done['unread'])}  {done['bytes_given_back'] / 1e9:.2f} GB given back  "
                     f"{time.time() - began:.0f}s", flush=True)
        from warp2.record.kept_file import write_kept
        write_kept(self.home / SMALL / "only_small.json", done)
        return done


def main(args: list) -> int:
    """Intention: from the command lane - `only_small.py <eye folder>`; 0 when every file read was moved."""
    home = Path(args[0]) if args else Path("state") / "models" / "eye"
    done = OnlySmall(home).move()
    print(f"done: {done['moved']} of {done['files']} moved, {done['bytes_given_back'] / 1e9:.2f} GB given back, "
          f"{len(done['kept_as_files'])} kept as files, {len(done['unread'])} unread", flush=True)
    return 0 if not done["kept_as_files"] and not done["unread"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
