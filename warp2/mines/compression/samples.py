# WARP3/warp2/mines/compression/samples.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/mines/compression/samples.py
#  Used by   : warp2/mines/compression/dig.py; the tests.
#  Uses      : warp2/mines/compression/home.py; warp2/record/kept_file.py
#              (read_kept, write_kept); (stdlib) random, pathlib.
#  Description:
#    THE REAL FILES THE MINE READS ON. A setting is only better if it is better
#    on what the warp actually writes, so the mine's readings are taken on real
#    files of the state - one of each size it can find, from the smallest to
#    the biggest it can lift in the room it has. The ones chosen are kept
#    (samples.json) with the time each was written, so every reading of every
#    knob is taken on THE SAME bytes and the readings can be set beside each
#    other; a sample that is gone or has been written since is chosen again.
#    Nothing is copied: a sample is a path and a stamp.
#  User intention (Andrew, 2026-11-29 15:19): "There should also be a mine for
#    the internal compression." His standing rule: measure on the real thing.
#    BUILD_LOG 2427.
# ============================================================================
"""The real files of the state that the compression mine takes its readings on."""
from __future__ import annotations

import random
from pathlib import Path

from warp2.mines.compression.home import SAMPLES, mine_home
from warp2.record.kept_file import read_kept, write_kept

# Intention: where samples are looked for - the warp's own writings, not a person's files. Each is looked at only
# as far as the room allows (dig.py reads them).
WHERE = (("record", ("journals",)), ("facts", ("store", "facts")), ("book", ("store", "tags", "dehydrated")),
         ("models", ("models",)), ("work", ("work",)))
# Intention: how many samples one kind keeps - enough for a reading to mean something, few enough that a whole
# round of readings is quick. Not a limit on the mine: it is how wide one reading is.
HOW_MANY = 3   # fault: ok how many files a kind is read on


def _biggest(folder: Path, how_many: int, rng) -> list:
    """Intention: files of this folder worth reading on - the biggest ones, and one taken at random, so a knob is
    read on both ends of what the warp writes. (BUILD_LOG 2432) How much OF a sample is read is the reading's own
    business: it reads as much as its measured pace allows in the seconds a reading may take, so a big file is a
    good sample, not an impossible one."""
    found = []
    for path in folder.rglob("*"):
        if not path.is_file() or path.suffix in (".pyc", ".lock"):
            continue
        try:
            size = path.stat().st_size
        except OSError:  # fault: ok a file in use or gone now is not a sample
            continue
        if size > 0:
            found.append((size, path))
    if not found:
        return []
    found.sort(reverse=True)
    picked = found[:max(1, how_many - 1)]
    picked.append(rng.choice(found))
    out, seen = [], set()
    for size, path in picked:
        if path not in seen:
            seen.add(path)
            out.append((size, path))
    return out


def chosen(state, ceiling: int | None = None, rng=None) -> list:
    """Intention: the samples to read on - the ones kept, while they are still there and unwritten since;
    otherwise chosen again from the real files of the state. [(name, path, size, stamp)], the size being the
    file's own; how much of it a reading reads is the reading's business (BUILD_LOG 2432). `ceiling` is taken for
    callers that still pass one and is not used to choose."""
    state = Path(state)
    home = mine_home(state)
    rng = rng or random.Random(0)
    held = read_kept(home / SAMPLES, dict) or {}
    out, keep = [], {}
    for name, row in (held.get("samples") or {}).items():
        path = Path(row.get("path", ""))
        try:
            stat = path.stat()
        except OSError:  # fault: ok the sample is gone; its kind is chosen again below
            continue
        if int(stat.st_mtime_ns) == int(row.get("stamp", -1)):
            out.append((name, path, int(stat.st_size), int(stat.st_mtime_ns)))
            keep[name] = row
    kinds_held = {name.split("#", 1)[0] for name in keep}
    for kind, parts in WHERE:
        if kind in kinds_held:
            continue
        folder = state
        for part in parts:
            folder = folder / part
        if not folder.is_dir():
            continue
        for at, (size, path) in enumerate(_biggest(folder, HOW_MANY, rng)):
            name = f"{kind}#{at}"
            stamp = int(path.stat().st_mtime_ns)
            keep[name] = {"path": str(path), "stamp": stamp, "size": int(size)}
            out.append((name, path, int(size), stamp))
    write_kept(home / SAMPLES, {"samples": keep}, indent=1)
    return sorted(out)
