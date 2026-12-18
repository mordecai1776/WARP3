# WARP3/warp2/pieces_book/parts.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/pieces_book/parts.py
#  Used by   : warp2/pieces_book/run.py; tests/.
#  Uses      : warp2/pieces_book/{kept,named,state,timing,vault_way}.py, pieces_book/compiled/door.py (the compiled walk); numpy; (stdlib) concurrent.futures, math, multiprocessing, os, time.
#  Description:
#    A FILE KEPT IN PARTS THAT ARE READ SIDE BY SIDE. The file's ways are mined
#    once over the whole file; then the file is walked in parts, each with a
#    guesser of its own, so no part waits on another and the parts are read
#    back in processes of their own. How many parts follows from the file's
#    size the way the miner's stretch does (the fourth root of its fields), so
#    there is no set count; the count kept with a file is read from its kept
#    form. BUILD_LOG 1510q: that count is only where the trying starts - the
#    file is also walked in half as many parts, and half again, down to one,
#    and the form that takes the least room is the one kept (as many parts as
#    can be when two take the same). Measured 2026-11-19: big number files take
#    no more room in parts; small text files take far more, and are kept
#    whole. Reading: the first part is read here and timed; the rest go
#    to the other cores only when that would be quicker than reading on, by
#    what starting the processes was measured to take.
#  User intention (Andrew, 2026-11-18 17:45): "When it gets fast enough on said parts it
#    needs to have the warp hold them in that form." (2026-11-19 14:23): "then
#    get to it". BUILD_LOG 1440p.
# ============================================================================
"""A file walked in parts with a guesser each, and the parts read back side by side."""
from __future__ import annotations

import math
import multiprocessing
import os
import time
from contextlib import nullcontext
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from warp2.pieces_book.kept import read_file, walk_file
from warp2.pieces_book.state import State
from warp2.pieces_book.timing import first_observation, phase

# Intention: what starting the reading processes takes, in seconds - a first guess, put right by measuring the first
# time they are started. Only pace: the bytes given back are the same whichever way the parts are read.
_start = {"seconds": 1.0}  # fault: ok a first guess of pace, replaced by what is measured; nothing kept depends on it


def count_for(fields: int) -> int:
    """Intention: how many parts a file of this many fields is walked in - the fourth root, as the miner's stretch."""
    return max(math.isqrt(math.isqrt(fields)), 1)


def sizes(fields: int, count: int) -> list:
    """Intention: how many fields each of `count` parts holds - even, the first ones one more when it does not divide."""
    base, more = divmod(fields, count)
    return [base + (at < more) for at in range(count)]


def walk_parts(f: np.ndarray, ways: list, named: tuple, count: int) -> tuple:
    """Intention: the file walked in `count` parts - (each part's two streams in order, the counts of all parts
    added, a State holding the ways with every part's counts, for the book)."""
    streams, total, whole = [], {}, State(named)
    whole.add_ways(ways)
    at = 0
    for size in sizes(int(f.size), count):
        part = f[at:at + size]
        got = _walk_one(part, ways, named)
        streams += [got["coded"], got["tails"]]
        for key in ("tried", "first_right", "none"):
            total[key] = total.get(key, 0) + got[key]
        for key in ("credit", "by_way"):
            for name, n in got[key].items():
                total.setdefault(key, {})[name] = total.get(key, {}).get(name, 0) + n
        for mine, theirs in zip(whole.glob, got["ways_right"]):
            mine[0] += int(theirs[0])
            mine[1] += int(theirs[1])
        at += size
    return streams, total, whole


def counts_to_try(fields: int) -> list:
    """Intention (1510q): the part counts a file is tried in - the most first, then half, and half again, down to one."""
    counts = [count_for(fields)]
    while counts[-1] > 1:
        counts.append(counts[-1] // 2)
    return counts


def write_parts(f: np.ndarray, ways: list, named: tuple) -> tuple:
    """Intention (1510q): the file walked in each count to try; the walk that takes the least room is the one given
    back (the one in more parts when two take the same) - proven on the file, not chosen for it."""
    best = None
    found = _ask_vault_once(f, named)
    held = _vault_held(named)
    with held:
        for count in counts_to_try(int(f.size)):
            detail = {"count": count, "fields": int(f.size), "stream_bytes": None}
            with phase("part_count", detail):
                got = walk_parts(f, ways, named, count)
                room = sum(len(stream) for stream in got[0])
                detail["stream_bytes"] = room
            if best is None or room < best[0]:
                best = (room, got)
    _file_face(found, held, int(f.size))
    return best[1]


def _file_face(found, held, fields: int) -> None:
    """Intention (BUILD_LOG 3055, Muse 3963): the file's vault face on the turn's receipt - ways found when the file
    was asked, beside the vault's points then and after the walk - so "moved, not lost" can be checked, not trusted."""
    if not hasattr(held, "face"):
        return
    with phase("vault_file", dict(held.face(), ways_found_at_ask=found, fields=fields)):
        pass


def _vault_held(named: tuple):
    """Intention (BUILD_LOG 3052): the vault taken as it was when the file was asked, for all of the file's parts -
    so its growth during the walk does not make every part sweep it again. No hold when the vault is not named."""
    from warp2.pieces_book.named import VAULT
    if VAULT in named:
        from warp2.pieces_book.vault_way import HeldMark
        return HeldMark()
    return nullcontext()


def _ask_vault_once(f: np.ndarray, named: tuple):
    """Intention (BUILD_LOG 3030): the vault asked for the whole file's fields once, before any part is walked. Each
    part's walk asks the vault for its own fields, and when the vault is bigger than free RAM each ask streams the
    whole vault from disk (about 8 minutes on the live machine, whatever the ask's size) - so a file in 20 parts paid
    20 sweeps, near three hours of a step the whole loop waits on. Asked here once, every part's ask finds its
    fields already asked and sweeps nothing; the ways found are the same, because each value's cheapest way is
    weighed over the whole vault alone, not over the other values asked beside it. Gives how many ways the ask
    found (BUILD_LOG 3055), None when the vault is not named."""
    from warp2.pieces_book.named import VAULT
    if VAULT in named:
        from warp2.pieces_book import vault_way
        return vault_way.look(f)
    return None


def _walk_one(part: np.ndarray, ways: list, named: tuple) -> dict:
    """Intention (2026-11-22): one part walked with a guesser of its own - by the compiled walk when numba is here
    (the same streams, bit for bit, many times faster: pieces_book/compiled/), else by the Python walk. Gives the
    walk's counts and each way's right/tried counts."""
    observe = first_observation("walk")
    readiness = {"compiled_ready": None}
    with phase("first_walk_readiness", readiness) if observe else nullcontext():
        from warp2.pieces_book.compiled.door import ready, walk_fast
        compiled = ready()
        readiness["compiled_ready"] = compiled
    detail = {"backend": "compiled" if compiled else "python", "fields": int(part.size),
              "dispatchers_before": _compiled_snapshot() if observe and compiled else None,
              "dispatchers_after": None}
    with phase("first_walk_body", detail) if observe else nullcontext():
        if compiled:
            value = walk_fast(part, part, 0, list(ways), tuple(named))
        else:
            st = State(named)
            st.add_ways(ways)
            value = dict(walk_file(part, part, 0, st), ways_right=st.glob)
        if observe and compiled:
            detail["dispatchers_after"] = _compiled_snapshot()
        return value


def _dispatcher_stats(dispatcher):
    """Intention: installed Numba metadata as observed; unsupported metadata remains unknown, not zero."""
    signatures = getattr(dispatcher, "signatures", None)
    stats = getattr(dispatcher, "stats", None)
    hits = getattr(stats, "cache_hits", None)
    misses = getattr(stats, "cache_misses", None)
    return {"signatures": len(signatures) if signatures is not None else None,
            "cache_hits": sum(hits.values()) if hits is not None else None,
            "cache_misses": sum(misses.values()) if misses is not None else None}


def _compiled_snapshot():
    """Intention: record selected dispatchers already imported by readiness; never compile or clear their cache."""
    import numba
    from warp2.pieces_book.compiled import walking
    return {"numba_version": numba.__version__, "run_write": _dispatcher_stats(walking.run_write),
            "write_named": _dispatcher_stats(walking.write_named)}


def _read_one(job: tuple) -> list:
    """Intention: one part's fields read back from its two streams (a job is what a process of its own needs) - by
    the compiled walk when numba is here, else by the Python walk."""
    fields, coded, tails, ways, named = job
    from warp2.pieces_book.compiled.door import read_fast, ready
    if ready():
        return read_fast(fields, coded, tails, list(ways), tuple(named))
    return read_file(fields, coded, tails, list(ways), [], [], {}, State(named))


def read_parts(fields: int, streams: list, ways: list, named: tuple) -> list:
    """Intention: the file's fields from its parts' streams. The first part is read here and timed; the others are
    read side by side when that is quicker than reading on (never from inside a process that is itself a helper)."""
    counts = sizes(fields, len(streams) // 2)
    jobs = [(n, streams[2 * at], streams[2 * at + 1], ways, named) for at, n in enumerate(counts)]
    began = time.time()
    out = _read_one(jobs[0])
    pace = time.time() - began
    rest = jobs[1:]
    # Intention (BUILD_LOG 2317): helpers only when the free memory pays for at least two; else the parts are read on here.
    from warp2.room.helpers import helpers_that_fit
    fit = 0 if (pace * len(rest) <= _start["seconds"] or multiprocessing.parent_process() is not None) else helpers_that_fit(len(rest))
    if fit < 2:
        for job in rest:
            out += _read_one(job)
        return out
    began = time.time()
    with ProcessPoolExecutor(max_workers=fit) as pool:
        for at, got in enumerate(pool.map(_read_one, rest)):
            if at == 0:
                _start["seconds"] = max(time.time() - began - pace, 0.0)
            out += got
    return out
