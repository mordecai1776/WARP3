# WARP3/warp2/number_mine/run.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/number_mine/run.py
#  Used by   : started by hand: python -m warp2.number_mine.run [biggest seed digits] [first setting] [last setting] [workers] [block bytes]
#  Uses      : warp2/number_mine/{settings,mine,known,kept,biggest}.py; stdlib multiprocessing, os, shutil, sys.
#  Description:
#    THE MINE, STARTED BY HAND. It finds the biggest file in the warp and carries every run until
#    its full block is twice that long (or to the block size given; Andrew 2026-11-20 04:35: "The
#    limit should be 2 times the length of the longest file", BUILD_LOG 0445x). The whole numbers the starters
#    make are written out for as much of each run as the disk has room for: a share of the free
#    disk, divided over every seed to be run. It works through one combination of settings at a
#    time: every seed size from one digit up to the biggest asked for, then the next combination.
#    Parts and sizes already kept are not done again. Progress and the time left are shown as it
#    goes. A file named stop in the mine's folder ends it after the parts in hand; started again,
#    it picks up where it stopped.
#  User intention (Andrew, 2026-11-17 16:51 and 17:55):
#    "It should do this for one combination of settings at a time out to a point of starter size
#    and then move onto the next combination of settings." 17:55: "make it so".
# ============================================================================
"""Start the mine: one combination of settings at a time, each run carried to the size of the biggest file."""
from __future__ import annotations

import multiprocessing
import os
import shutil
import sys

from warp2.number_mine import kept, mine
from warp2.number_mine.biggest import biggest_file, digits_of
from warp2.number_mine.known import Known
from warp2.number_mine.settings import COUNT, named

DEEP = 2                                                   # fault: ok Andrew 2026-11-20 04:35: runs go to 2 times the length of the longest file
DISK_SHARE = 0.6                                           # how much of the free disk the whole numbers may take in all


def _say(line: str) -> None:
    """Intention: one progress line, drawn over the last."""
    print("\r" + line.ljust(118), end="", flush=True)


def main(biggest: int, first: int, last: int, block_digits: int, keep_bytes: int, home, spread) -> list:
    """Intention: mine combinations `first` to `last`, each out to `biggest` seed digits; returns the summaries."""
    done = []
    for setting in range(first, last + 1):
        known = Known(10 ** biggest, named(setting)[3])
        for digits in range(1, biggest + 1):
            summary = kept.summary(home, setting, digits) or mine.mine_size(setting, digits, block_digits, keep_bytes, home, known, _say, (home / "stop").exists, spread)
            if summary is None:
                print("\nstop seen: ended. Start again to carry on from here.", flush=True)
                return done
            print("\r%s | %d-digit seeds: run %d, crashed %d, skipped as known %d | rows made %d, at half or less %d | longest run %d rows, biggest box %d digits"
                  % (summary["name"], digits, summary["seeds_run"], summary["seeds_crashed"], summary["seeds_skipped_as_known"],
                     summary["rows_made"], summary["rows_kept_at_half_or_less"], summary["longest_run_rows"], summary["biggest_box_digits"]), flush=True)
            done.append(summary)
    return done


if __name__ == "__main__":
    numbers = [int(v) for v in sys.argv[1:6]]
    biggest, first, last, workers, block_bytes = (numbers + [1, 0, COUNT - 1, max(1, (os.cpu_count() or 2) // 2), 0][len(numbers):])
    kept.HOME.mkdir(parents=True, exist_ok=True)
    if not block_bytes:
        print("finding the biggest file in the warp ...", flush=True)
        block_bytes, where = biggest_file(kept.HOME.parents[3])  # fault: ok the mine's folder is four folders down from the warp (state/vault/mined/number_mine)
        print("   %d bytes: %s; runs go to %d times that" % (block_bytes, where, DEEP), flush=True)
        block_bytes *= DEEP
    seeds_in_all = COUNT * 10 ** (3 * biggest)
    keep_bytes = int(shutil.disk_usage(kept.HOME).free * DISK_SHARE / seeds_in_all)
    print("every run is carried to a block of %d digits | seeds up to %d digits | %d workers" % (digits_of(block_bytes), biggest, workers), flush=True)
    print("whole numbers are written out for the first %d bytes a seed makes (the free disk shared over %d seeds)" % (keep_bytes, seeds_in_all), flush=True)
    with multiprocessing.Pool(workers) as pool:
        main(biggest, first, last, digits_of(block_bytes), keep_bytes, kept.HOME, pool.imap_unordered)
    input("done. press Enter to close")
