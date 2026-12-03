# WARP3/warp2/vault/mined/dig.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/vault/mined/dig.py
#  Used by   : warp2/vault/mined/touch.py; tests/.
#  Uses      : warp2/vault/mined/{depth,frontier,points,rule}.py; warp2/record/locks.py (Lock, Held); numpy; (stdlib) itertools, shutil, time.
#  Description:
#    THE MINE CARRIED A LITTLE FURTHER. From where the mining has got
#    (frontier.py), starters are run by the mine's own rule for the seconds
#    given; every number a row makes that takes more room than its place is a
#    point, and the points are put in the vault (points.py) with how far the
#    mining now is. One digger at a time: a second one finds the lock held
#    and says so. The points on disk are never let take more room than the
#    disk has free beside them: when they would, the dig stops and says there
#    is no room. A dig always moves on one starter at least, so the mining
#    moves on however little time it is given. It says how long it took in all,
#    how much of that was running starters, and what it took whatever its
#    length (taking the lock, reading where the mining is, writing that down).
#    0430w - the room on the disk is looked at before each writing, not
#    before each starter (measured on the first dig: looking each time took
#    more than the digging did).
#    0445x - the mining goes no deeper than twice the length of the longest
#    file (depth.py). A run is carried only through the rows of its pass and
#    only while all it has made is inside the limit. A group (a seed size on
#    a pass) the limit does not allow is passed over - after the limit is
#    measured afresh; when a whole level has none allowed, the dig stops and
#    says the limit is reached.
#    0650c - `few` is what a touch does: a few rows of the run the mining is
#    at (the next rows of its starter, from where the last touch left it),
#    their paying numbers put in the vault; when the run is through, the
#    next starter is begun. `dig` is the long form, by hand.
#  User intention (Andrew, 2026-11-18 16:03): "have it mine a little each run and a little each
#    time it saves something". (2026-11-17 20:09): the mine maps every starter
#    to the numbers it can make. BUILD_LOG 0345v.
# ============================================================================
"""A dig: the next starters run for the time given, their paying numbers put in the vault."""
from __future__ import annotations

import shutil
import time
from itertools import islice
from pathlib import Path

import numpy as np

from warp2.record.locks import Held, Lock
from warp2.vault.mined import depth, frontier, points, rule, yields

# Intention: how many points are gathered in memory before they are written as a part - memory only; what is kept
# is the same whatever it is.
GATHERED = 1 << 20  # fault: ok a pace setting for memory, nothing kept depends on it
LOCK = "digging"


# Intention (0600z): the paying numbers of a run are found in one place (rule.paying), for the dig and for a part
# made again alike; the name is kept here for those who ask the dig for it.
paying = rule.paying


def _put(home, numbers: list, places: list) -> int:
    """Intention: the gathered points written to the vault; how many went in."""
    got = points.add(home, np.array(numbers, dtype=np.int64), np.array(places, dtype=points.PLACE))
    numbers.clear()
    places.clear()
    return got


def _has_room(home) -> bool:
    """Intention: whether the disk still has more free than the points already take."""
    return shutil.disk_usage(home).free > points.room(home)


def _warp(home: Path) -> Path:
    """Intention: the warp's own folder, from the mine's folder in its state (state/vault/mined)."""
    return home.resolve().parents[2]  # fault: ok the mine's folder is three folders down from the warp


def _inside(home: Path, limit: dict, at: dict) -> tuple:
    """Intention: (the limit, the first place of work it allows from `at` on) - a group it does not allow is passed
    over, after the limit is measured afresh; the place is None when a whole level has no group it allows.
    (0510y) A seed size whose starters do not fit the room a place gives a starter is passed over the same way."""
    fresh, passed_over = False, 0
    while not (depth.allows(limit, at["digits"], frontier.pass_of(at)) and points.holds(rule.starters(at["digits"]))):
        if not fresh:
            limit, fresh = depth.measure(home, _warp(home)), True
            continue
        at, passed_over = frontier.next_group(at, home), passed_over + 1
        if passed_over > at["level"] + 1:
            return limit, None
    return limit, at


def few(home, rows: int) -> dict:
    """Intention (0650c): the next `rows` rows of the run the mining is at, their paying numbers put in the vault;
    what was done - or that another digger is at it, the disk has no room, or the limit is reached."""
    home = Path(home)
    home.mkdir(parents=True, exist_ok=True)
    try:
        with Lock(home / LOCK, seconds=0):
            limit, at = _inside(home, depth.kept(home, _warp(home)), frontier.read(home))
            if at is None or not _has_room(home):
                return {"rows": 0, "points": 0, "stopped": "the limit is reached: twice the length of the longest file"
                        if at is None else "the disk has no room for more points"}
            while rule.done_smaller(at["digits"], at["starter"]):
                limit, at = _inside(home, limit, frontier.after(at, home))
                if at is None:
                    return {"rows": 0, "points": 0, "stopped": "the limit is reached: twice the length of the longest file"}
            first, last = depth.rows_from_to(frontier.pass_of(at))
            begin = max(first, at["row"])
            # Intention (0930d): the run's rows are counted no further than the pass goes - a run whose boxes grow
            # by the row number does not end by itself (07:49 on the PC a touch counted one to its end and never came back).
            through = sum(1 for _ in islice(rule.rows(at["setting"], at["digits"], at["starter"]), last))
            end = min(begin + rows, through)
            found = list(paying(at["setting"], at["digits"], at["starter"], (begin, end), depth.bits_allowed(limit)))
            added = _put(home, [number for number, _ in found], [place for _, place in found]) if found else 0
            was = dict(at)
            done_run = end >= through
            if added or done_run:
                yields.record_mined(home, was["setting"], added, 1 if done_run else 0)
            at = dict(at, row=end) if not done_run else frontier.after(at, home)
            frontier.write(home, at)
            return {"rows": max(end - begin, 0), "points": added, "ran": was, "at": at, "stopped": ""}
    except Held:
        return {"rows": 0, "points": 0, "stopped": "another digger is at it"}


def dig(home, seconds: float) -> dict:
    """Intention: starters run from where the mining has got for `seconds`; what was done - or that another digger
    is at it, or that the disk has no room."""
    home = Path(home)
    home.mkdir(parents=True, exist_ok=True)
    began = time.monotonic()
    try:
        with Lock(home / LOCK, seconds=0):
            at, numbers, places, ran, added, running, moved = frontier.read(home), [], [], 0, 0, 0.0, False
            mined_by: dict = {}
            limit, allowed = depth.kept(home, _warp(home)), {}
            room, fixed = _has_room(home), time.monotonic() - began
            while room:
                limit, allowed = _inside(home, limit, at)
                if allowed is None:
                    break
                at = allowed
                if not rule.done_smaller(at["digits"], at["starter"]):
                    start = time.monotonic()
                    rows, bits = depth.rows_from_to(frontier.pass_of(at)), depth.bits_allowed(limit)
                    before_len = len(numbers)
                    for number, place in paying(at["setting"], at["digits"], at["starter"], rows, bits):
                        numbers.append(number)
                        places.append(place)
                    got_n = len(numbers) - before_len
                    prev_p, prev_r = mined_by.get(at["setting"], (0, 0))
                    mined_by[at["setting"]] = (prev_p + got_n, prev_r + 1)
                    ran += 1
                    running += time.monotonic() - start
                at, moved = frontier.after(at, home), True
                if len(numbers) >= GATHERED:
                    added += _put(home, numbers, places)
                    frontier.write(home, at)
                    room = _has_room(home)
                # Intention (0445x): a dig moves on at least one starter; starters passed over as done at a smaller
                # seed size count as moving on, so a dig that meets only those still ends in its time.
                if moved and time.monotonic() - began >= seconds:
                    break
            added += _put(home, numbers, places) if numbers else 0
            noting = time.monotonic()
            for setting, (pts, runs_n) in mined_by.items():
                yields.record_mined(home, setting, pts, runs_n)
            frontier.write(home, at)
            return {"starters": ran, "points": added, "at": at, "seconds": time.monotonic() - began, "running": running,
                    "fixed": fixed + time.monotonic() - noting,
                    "stopped": ("the limit is reached: twice the length of the longest file" if allowed is None else
                                "the time given was used" if room else "the disk has no room for more points")}
    except Held:
        return {"starters": 0, "points": 0, "seconds": time.monotonic() - began, "running": 0.0, "fixed": 0.0,
                "stopped": "another digger is at it"}
