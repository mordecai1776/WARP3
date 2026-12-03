# WARP3/warp2/number_mine/mine.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/number_mine/mine.py
#  Used by   : warp2/number_mine/run.py; tests.
#  Uses      : warp2/number_mine/{settings,generation,ways,known,kept}.py; numpy; stdlib time.
#  Description:
#    THE MINE FOR ONE COMBINATION OF SETTINGS AND ONE SEED SIZE. It maps the starters found to
#    the numbers they make. First every seed of that size is taken in order and run a short way,
#    while its boxes are small: a seed already made as a row by an earlier run is skipped and the
#    place it was made is kept, and the rows a run makes become known starter sets. Then, for
#    every seed left, the whole numbers it makes are written out row by row, for as many rows as
#    the room given to a seed holds: that is the list of numbers each starter is tagged to (the
#    starter of row r is the seed, the settings and r). Then every seed is run in full, out to
#    the blowout point (the full block as long as the biggest file in the warp), a few seeds to a
#    part, on as many workers as are given. Each full run is gone back through: every row is kept
#    with a 16-byte mark of the whole number it makes, so a number past the written-out rows can
#    still be looked up to its starter; each row is counted when its starter costs half or less
#    of the row's size; and from every row, every way of reading the boxes is checked for the
#    shortest read that costs half or less of the number it gives. One full run is as big as the
#    biggest file, so not every row of every seed can be written out whole; any row is made again
#    from its starter. Seeds whose boxes all fit a smaller seed size were done at that size and
#    are not done again.
#  User intention (Andrew, 2026-11-17 16:51, 17:55 and 19:05):
#    "go back through the run ... treat all the rows as a possible starter ... save the row as a
#    starter that is smaller for all it can find that is smaller than what was used to create it
#    by at least half." 17:55, on carrying each run to the size of the biggest file and the seed
#    sizes upward: "make it so".
#    19:05: "it should be saving starters it is finding with the number it makes ... That is the
#    main reason for its existence. To map out the numbers it is finding shortest path."
#    19:31: "What use does a starter set have if we don't know what data it turns into ... we just need
#    to map out what the starters make and tag that to a long list of numbers."
# ============================================================================
"""One combination of settings mined over every seed starter of one size, each run carried to the blowout point."""
from __future__ import annotations

import time

import numpy as np

from warp2.number_mine import kept
from warp2.number_mine.generation import profile, run, whole_rows
from warp2.number_mine.known import Known
from warp2.number_mine.settings import NAME_DIGITS, named
from warp2.number_mine.ways import ORDERS, PICKS, pay_stops

GAIN = 2
SMALL = 18                                                 # boxes this many digits or fewer: where a row could still come up as a seed
PART = 5                                                   # seeds to a part: each full run holds a table as big as its rows times its picks


def rows_that_pay(sizes: np.ndarray, seed_digits: int) -> np.ndarray:
    """Intention: for every row of a run, whether the seed, the settings and the row number are half the row's size or less."""
    r = np.arange(1, sizes.shape[0])
    cost = 3 * seed_digits + NAME_DIGITS + np.floor(np.log10(r)) + 1
    return np.concatenate([[False], GAIN * cost <= sizes[1:].sum(1)])


def _planned(setting: int, digits: int, known: Known) -> tuple:
    """Intention: every seed of this size in order: (the seeds to run in full, the seeds skipped with the place that made them)."""
    _, rule, hold, _ = named(setting)
    side, done_before = 10 ** digits, 10 ** (digits - 1) if digits > 1 else 0
    to_run, skipped = [], []
    for a in range(side):
        for b in range(side):
            for c in range(side):
                if max(a, b, c) < done_before:
                    continue
                made_at = known.where((a, b, c))
                if made_at is not None:
                    skipped.append((a, b, c) + made_at[0] + (made_at[1],))
                    continue
                known.add(run((a, b, c), rule, hold, SMALL)[0])
                to_run.append((a, b, c))
    return to_run, skipped


def numbers_part(job: tuple) -> int:
    """Intention: write out the whole numbers a part's starters make, for as many rows as each seed's room holds; returns the
    rows kept. This is the list of numbers each starter is tagged to."""
    home, setting, digits, index, seeds, keep_bytes = job
    _, rule, hold, _ = named(setting)
    boxes, sizes, rows = [], [], []
    for seed in seeds:
        raw, each = whole_rows(tuple(seed), rule, hold, keep_bytes)
        boxes.append(raw)
        sizes.extend(each)
        rows.append(len(each) // 3)
    kept.save_numbers(home, setting, digits, index, np.array(seeds, dtype=np.int64).reshape(-1, 3), np.array(rows, dtype=np.int64),
                      np.array(sizes, dtype=np.uint32), b"".join(boxes))
    return sum(rows)


def full_part(job: tuple) -> dict:
    """Intention: one part's seeds each run in full and gone back through; the part is kept and its counts returned."""
    home, setting, digits, index, seeds, block_digits = job
    _, rule, hold, _ = named(setting)
    out = {key: [] for key in ("seeds", "sizes", "stops", "marks", "small_rows")}
    count = {key: 0 for key in ("seeds_run", "seeds_crashed", "rows_made", "rows_kept_at_half_or_less", "starts_with_a_paying_read",
                                "paying_reads", "longest_run_rows", "biggest_box_digits", "digits_made")}
    for seed in seeds:
        sizes, marks, crashed = profile(seed, rule, hold, block_digits)
        rows = sizes.shape[0] - 1
        small = run(seed, rule, hold, SMALL)[0]            # the rows whose numbers are small enough to keep whole
        if crashed:                                        # nothing from a crashed run is kept as paying
            pays, stops = np.zeros(rows + 1, dtype=bool), np.zeros((rows + 1, PICKS), dtype=np.uint16)
        else:
            pays, stops = rows_that_pay(sizes, digits), pay_stops(sizes, digits, GAIN)
        out["seeds"].append(tuple(seed) + (rows, crashed, int(pays.sum()), len(small)))
        out["marks"].append(marks)
        out["small_rows"].append(np.array(small, dtype=np.int64).reshape(-1, 3))
        out["sizes"].append(sizes.astype(np.uint32))
        out["stops"].append(stops)
        after = rows + 1 - np.arange(rows + 1)             # rows from each start to the end of the run
        count["seeds_run"] += 1
        count["seeds_crashed"] += bool(crashed)
        count["rows_made"] += rows
        count["rows_kept_at_half_or_less"] += int(pays.sum())
        count["starts_with_a_paying_read"] += int((stops > 0).any(1).sum())
        count["paying_reads"] += int(np.where(stops > 0, after[:, None] - stops + 1, 0).sum()) * ORDERS
        count["longest_run_rows"] = max(count["longest_run_rows"], rows)
        count["biggest_box_digits"] = max(count["biggest_box_digits"], int(sizes.max()))
        count["digits_made"] += int(sizes[1:].sum())
    kept.save_part(home, setting, digits, index, {"seeds": np.array(out["seeds"], dtype=np.int64).reshape(-1, 7),
                                                    "sizes": np.concatenate(out["sizes"]), "stops": np.concatenate(out["stops"]),
                                                    "marks": np.concatenate(out["marks"]), "small_rows": np.concatenate(out["small_rows"]),
                                                    "counts": np.array([count[key] for key in sorted(count)], dtype=np.int64)})
    return count


def _kept_counts(home, setting: int, digits: int, index: int):
    """Intention: the counts of a part already kept, or None if it has not been done."""
    part = kept.part(home, setting, digits, index)
    if part is None:
        return None
    names = sorted(("seeds_run", "seeds_crashed", "rows_made", "rows_kept_at_half_or_less", "starts_with_a_paying_read",
                    "paying_reads", "longest_run_rows", "biggest_box_digits", "digits_made"))
    return {key: int(value) for key, value in zip(names, part["counts"])}


def mine_size(setting: int, digits: int, block_digits: int, keep_bytes: int, home, known: Known, say, stop, spread) -> dict:
    """Intention: mine every seed of this size for one combination; returns its summary, or None if `stop()` said to end.
    `spread(function, jobs)` runs the parts and gives their results as they finish (a pool of workers, or plain map)."""
    name = named(setting)[0]
    began = time.time()
    to_run, skipped = _planned(setting, digits, known)
    kept.save_skipped(home, setting, digits, np.array(skipped, dtype=np.int64).reshape(-1, 7))
    parts = [to_run[at: at + PART] for at in range(0, len(to_run), PART)]
    total = {"seeds_skipped_as_known": len(skipped)}
    jobs = []
    for index, seeds in enumerate(parts):
        counts = _kept_counts(home, setting, digits, index)
        if counts is None:
            jobs.append((home, setting, digits, index, seeds, block_digits))
        else:
            _added(total, counts)
    owed = [(home, setting, digits, index, seeds, keep_bytes) for index, seeds in enumerate(parts) if not kept.has_numbers(home, setting, digits, index)]
    for at, _ in enumerate(spread(numbers_part, owed), 1):  # the whole numbers first: they are quick, and they are what the starters are for
        say("   %s | %d-digit seeds: whole numbers written for part %d of %d" % (name, digits, at, len(owed)))
    done = len(parts) - len(jobs)
    for counts in spread(full_part, jobs):
        _added(total, counts)
        done += 1
        spent = time.time() - began
        left = spent / max(1, done - (len(parts) - len(jobs))) * (len(parts) - done)
        say("   %s | %d-digit seeds: part %d of %d | %d min gone, about %d min left" % (name, digits, done, len(parts), spent / 60, left / 60))
        if stop():
            return None
    summary = dict(total, setting=setting, name=name, seed_digits=digits, block_digits=block_digits, bytes_of_whole_numbers_a_seed=keep_bytes, gain=GAIN,
                   picks_of_boxes=PICKS, orders=ORDERS, seconds=int(time.time() - began))
    kept.save_summary(home, setting, digits, summary)
    return summary


def _added(total: dict, counts: dict) -> None:
    """Intention: add one part's counts to the totals of the seed size (the longest and the biggest are kept, not summed)."""
    for key, value in counts.items():
        total[key] = max(total.get(key, 0), value) if key in ("longest_run_rows", "biggest_box_digits") else total.get(key, 0) + value
