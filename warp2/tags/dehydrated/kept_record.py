# WARP3/warp2/tags/dehydrated/kept_record.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/dehydrated/kept_record.py
#  Used by   : warp2/work/side/keep_kg_small.py (started each turn when a file
#              of the record is waiting), and run by hand:
#              python -m warp2.tags.dehydrated.kept_record <state folder>.
#  Uses      : warp2/equation_book/{kept_files,keep}.py, warp2/record/
#              detached.py (started outside the turn); (stdlib)
#              concurrent.futures.
#  Description:
#    EVERY FILE OF THE KG STORED THROUGH COMPRESSION BY FUNCTION. The KG is the
#    record held small: the book's pages (book-NNNN.json, .signatures,
#    .web_tags), each segment's entries (entries-NNNN.bin) and the corpus they
#    are kept in (corpus/part-NNNN.bin), and the record of what is done
#    (done.json, last.json). Each of these not kept yet is taken as its binary,
#    as numbers, and kept as the function book's recipe for them, in chunks,
#    the chunks kept at once by several processes; each file is read back from
#    its kept form and checked before it replaces the file. A file another
#    process has open cannot be replaced on Windows - it is left and tried
#    again the next time. Every reader unfolds a kept file as it reads it
#    (warp2/equation_book/kept_files.py). Progress is said as it goes.
#  User intention (Andrew, 2026-11-15 13:59): "The KG should be the dehydrated
#    tag one. All of its files should be stored through ... compression by
#    function." (13:25): "taking the raw binaries of the files ... then turning
#    them into numbers, then storing that number with a function."
# ============================================================================
"""Keep every small file of the KG's record by function, in place, a chunk at a time in several processes."""
from __future__ import annotations

import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from warp2.equation_book import kept_files
from warp2.equation_book.keep import keep_bytes

# Intention: the record's small files, by the shape of their names (the small KG's own files are kept as written).
SHAPES = ("book-*.json", "book-*.signatures", "book-*.web_tags", "entries-*.bin", "corpus/part-*.bin", "done.json",
          "last.json")


def waiting(record_home) -> list:
    """Intention: the record's small files not kept by function yet, smallest first."""
    home, found = Path(record_home), []
    for shape in SHAPES:
        for path in home.glob(shape):
            with open(path, "rb") as handle:  # fault: ok a file that cannot be opened is left to the next look
                if not kept_files.is_kept(handle.read(8)):
                    found.append(path)
    return sorted(found, key=lambda path: path.stat().st_size)


def keep_record(record_home, say=print, workers: int | None = None) -> dict:
    """Intention: every waiting file kept by function in place; what it came to."""
    files = waiting(record_home)
    began, was, now, kept, left = time.time(), 0, 0, 0, []
    say(f"{len(files)} file(s) of the record to keep by function")
    # Intention (BUILD_LOG 2317): as many helpers as the free memory pays for (one at the least - the keeping is theirs).
    from warp2.room.helpers import helpers_that_fit
    with ProcessPoolExecutor(workers or max(1, helpers_that_fit(max(1, (os.cpu_count() or 2) - 2)))) as pool:
        for count, path in enumerate(files, 1):
            raw = path.read_bytes()
            try:
                size = kept_files.write(path, raw, keep_each=lambda pieces: pool.map(keep_bytes, pieces))
            except PermissionError:  # fault: ok another process has the file open; it is kept the next time
                left.append(path.name)
                continue
            was, now, kept = was + len(raw), now + size, kept + 1
            say(f"[{count}/{len(files)}] {path.relative_to(record_home)}: {len(raw):,} -> {size:,} bytes "
                f"({time.time() - began:.0f} s)")
    said = {"kept": kept, "bytes_were": was, "bytes_now": now, "left_in_use": left,
            "seconds": round(time.time() - began, 1)}
    say(f"kept {kept} file(s): {was / 2**20:.1f} MB as {now / 2**20:.1f} MB; {len(left)} in use, left for next time")
    return said


def start_keeping(root, state) -> dict:
    """Intention: the keeping started outside the turn when a file of the record is waiting and none is running."""
    from warp2.record.detached import start_once
    from warp2.store.small_kg.layout import record_home
    from warp2.store.store import store_home
    files = waiting(record_home(store_home(Path(state))))
    if not files:
        return {"started": False, "why": "every file of the record is kept by function", "waiting": 0}
    return {**start_once("kept_record", "warp2.tags.dehydrated.kept_record", [Path(state)], root, state),
            "waiting": len(files)}


def main(argv: list) -> int:
    """Intention: keep the record of the state folder given (the working folder's state/ when none is)."""
    from warp2.store.small_kg.layout import record_home
    from warp2.store.store import store_home
    state = Path(argv[1]) if len(argv) > 1 else Path.cwd() / "state"
    keep_record(record_home(store_home(state)), say=lambda text: print(text, flush=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
