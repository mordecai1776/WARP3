# WARP3/warp2/record/evidence_take_out.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/evidence_take_out.py
#  Used by   : warp2/room/odd_jobs.py (TakeOutEvidence - done in spare memory); by hand:
#              python -m warp2.record.evidence_take_out <state> <seconds>   (one stretch, said as it ends); tests.
#  Uses      : warp2/record/evidence_behind.py (Behind - a payload read from the state's corpus),
#              warp2/record/kept_file.py, warp2/util.py (sha256_hex); stdlib os, sys, time, zlib, pathlib.
#  Description:
#    THE OLD ZLIB EVIDENCE FILES TAKEN OUT, ONE BY ONE, ONLY WHEN PROVED. The dehydrate step keeps the evidence
#    files in shared parts of the state's corpus. An old file (<digest>.z) is taken out here only when all three
#    hold: the corpus gives a payload back for it; that payload's sha256 is the digest the file is named by; and
#    the payload is byte for byte what the file itself opens to. Then the file is removed - the corpus is the one
#    copy, and the evidence door reads it from there (BUILD_LOG 2387). A file the corpus does not hold yet is left
#    and counted; it is looked at again once the corpus has grown. The work goes a folder of the fan-out at a
#    time, carried from turn to turn (state/work/evidence_take_out.json), and stops when told or when the time is
#    up - never in the middle of a file. Both evidence homes are done: state/evidence and state/store/evidence.
#    Measured before building (command behind_measure_1, 2026-11-28): state/evidence 106,889 old files, 47 of 60
#    held, every one the same; store/evidence 17,684, 54 of 60 held, every one the same. A read from the corpus
#    takes 659 ms (state/evidence) and 76 ms (store/evidence) at the median, against 12 ms from the file.
#  User intention (Andrew, 2026-11-28 18:58): "1yes" - to taking the old zlib evidence files out once the corpus
#    holds them and has given each one back exactly. 14:43: "Everything in the kg should be dehydrated".
#    2026-11-19 22:31: "we should not be using zip anywhere". BUILD_LOG 2391.
# ============================================================================
"""Old zlib evidence files removed once the corpus gives each payload back exactly; carried from turn to turn."""
from __future__ import annotations

import os
import sys
import time
import zlib
from pathlib import Path

from warp2.record.kept_file import read_kept, write_kept
from warp2.util import sha256_hex

KEPT = ("work", "evidence_take_out.json")
OLD = ".z"
HOMES = (("evidence",), ("store", "evidence"))


def homes(state) -> list:
    """Intention: the evidence folders of a state that are there - its own and the KG's."""
    return [Path(state).joinpath(*parts) for parts in HOMES if Path(state).joinpath(*parts).is_dir()]


def corpus_stamp(state, root) -> int:
    """Intention: when the corpus behind an evidence folder last gained a part (its folder's write time) - the
    same number while the corpus holds nothing new; nought when there is no corpus for it yet."""
    folder = Path(state) / "corpus" / "text" / Path(root).relative_to(state).parts[0]
    return int(folder.stat().st_mtime_ns) if folder.is_dir() else 0


def proved(behind, path: Path) -> bool:
    """Intention: whether an old file may be taken out - the corpus gives its payload back, that payload has the
    digest the file is named by, and it is byte for byte what the file itself opens to."""
    digest = path.name[:-len(OLD)]
    held = behind.payload(digest)
    return held is not None and sha256_hex(held) == digest and zlib.decompress(path.read_bytes()) == held


def _fresh() -> dict:
    """Intention: a sweep of one evidence folder not begun."""
    return {"pending": None, "taken": 0, "bytes": 0, "not_held": 0}


def one_home(state, root, stop, until) -> dict:
    """Intention: one evidence folder gone on with from where it was left - a folder of the fan-out at a time, each
    old file in it taken out when proved; what the sweep has come to, and whether it reached its end. A sweep that
    ends keeps the corpus's stamp, so the folder is not gone through again until the corpus has grown."""
    from warp2.record.evidence_behind import Behind
    state, root = Path(state), Path(root)
    file, key = state.joinpath(*KEPT), root.relative_to(state).as_posix()
    kept = read_kept(file, dict) or {}
    sweep = kept.get(key) or _fresh()
    if sweep.get("pending") is None:
        sweep = dict(_fresh(), pending=sorted(e.name for e in os.scandir(root) if e.is_dir()))
    behind, halted = Behind(root), False
    while sweep["pending"] and not halted:
        folder, left_here = root / sweep["pending"][-1], 0
        for path in sorted(folder.glob(f"*{OLD}")):
            if stop() or (until is not None and time.monotonic() >= until):
                halted = True
                break
            if proved(behind, path):
                size = path.stat().st_size
                path.unlink()
                sweep["taken"], sweep["bytes"] = sweep["taken"] + 1, sweep["bytes"] + int(size)
            else:
                left_here += 1
        if not halted:
            # Intention: a folder's files left where they are are counted once, when the folder is finished (a
            # folder stopped part way is gone through again from its start).
            sweep["not_held"] += left_here
            sweep["pending"].pop()
    ended = not sweep["pending"] and not halted
    said = {"home": key, "taken": sweep["taken"], "bytes": sweep["bytes"], "not_held": sweep["not_held"], "ended": ended}
    kept[key] = ({"pending": None, "taken": 0, "bytes": 0, "not_held": 0, "last": said,
                  "corpus_stamp": corpus_stamp(state, root)} if ended else sweep)
    write_kept(file, kept)
    return said


def has_work(state) -> bool:
    """Intention: whether any evidence folder has old files to go through - a sweep part way, one never made, or
    a corpus that has grown since the last whole sweep (it may hold more of them now)."""
    kept = read_kept(Path(state).joinpath(*KEPT), dict) or {}
    for root in homes(state):
        row = kept.get(root.relative_to(state).as_posix())
        if row is None or row.get("pending") is not None or row.get("corpus_stamp") != corpus_stamp(state, root):
            return True
    return False


def take_out(state, stop=lambda: False, seconds: float | None = None) -> list:
    """Intention: every evidence folder gone on with in turn, until told to stop or the seconds are used; what each
    came to."""
    until = None if seconds is None else time.monotonic() + max(0.0, float(seconds))
    done = []
    for root in homes(state):
        if stop() or (until is not None and time.monotonic() >= until):
            break
        done.append(one_home(state, root, stop, until))
    return done


def main(args: list) -> None:
    """Intention: started by hand - `<state> <seconds>`; one stretch, said as it ends."""
    for said in take_out(Path(args[0]), seconds=float(args[1])):
        print(time.strftime("%H:%M:%S"), said, flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
