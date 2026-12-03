# WARP3/warp2/record/bytecode.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/bytecode.py
#  Used by   : warp2/run.py (doctor, and the startup reading), and
#              warp2/record/tests/test_bytecode.py.
#  Uses      : stdlib only (importlib.util, marshal, struct, sys).
#  Description:
#    Whether the code that is RUNNING is the code that is written. Finds the
#    loaded modules whose bytecode cache sits beside their source inside this
#    tree, and the caches whose recorded source no longer matches the file.
#  User intention (Andrew, 2026-09-02):
#    "ok lets fix that" — after a mutation-test run reported a surviving mutant
#    that had never been loaded, because a cached .pyc on this OneDrive tree
#    shadowed the edited .py. The same hazard is on record from 2026-08-02
#    (126 stale files) and earlier still in APEX. A launcher line prevents it;
#    this says so when the launcher was bypassed.
# ============================================================================
"""Is the code that is running the code that is written.

THE HAZARD IS NOT THAT A CACHE EXISTS. It is that a cache beside the source, on
a filesystem whose timestamps cannot be relied on, can serve yesterday's
bytecode for today's file — and Python reports nothing, the test passes, and
the run is evidence for a version of the code nobody has.

Two questions are asked, and they are different. `stale()` compares each cache
against its own source and finds the ones that are provably wrong. `beside()`
finds caches sitting inside the tree at all — which is the condition that lets
the first one happen, and which is checkable even when the timestamps lie about
everything.

The second is the one that matters here, because a filesystem that misreports
mtimes will also make a stale cache look fresh. So the report a person acts on
is "the cache is in a place where it can lie", not "the cache has lied".

MEASURED HERE 2026-09-02, and it overturned what this project believed:

    source on disk says EDITEDXX, an existing cache holds ORIGINAL
      PYTHONDONTWRITEBYTECODE=1 ......... ran ORIGINAL   <- the WRONG code
      PYTHONPYCACHEPREFIX, EMPTY dir .... ran EDITEDXX
      PYTHONPYCACHEPREFIX, REUSED dir ... ran ORIGINAL   <- the WRONG code

Two things follow, and the second is the one that is easy to get wrong.

`PYTHONDONTWRITEBYTECODE` STOPS WRITES, NOT READS. It protects nothing. Two
places in this tree set it and believed they were safe — `gate/proof.py`, which
is where proof is decided, and `record/writes.py`, which asks whether a
candidate file imports before it is allowed to land. In `writes.py` the
consequence is precise and bad: the candidate is swapped in, and a stale cache
means the OLD module is imported and reported as surviving, so the check passes
on bytes nobody wrote.

AND MOVING THE CACHE IS NOT ENOUGH EITHER. A cache directory outside the tree
goes stale exactly the same way on its second use — the staleness was never
about WHERE the cache lives, it is about a cache that already holds an answer.
The only airtight thing is a cache directory that is EMPTY when the run starts.
So `fresh_cache` makes one, and every caller throws it away afterwards.
"""
from __future__ import annotations

import contextlib
import importlib.util
import shutil
import struct
import sys
import tempfile
from pathlib import Path

# Intention: on Windows / OneDrive, enforce that ANY process loading this module
# redirects its bytecode cache outside the source tree to prevent stale .pyc shadowing.
if sys.pycache_prefix is None:
    import os
    _external = Path(os.environ.get("LOCALAPPDATA", tempfile.gettempdir())) / "WARP3" / "pycache"
    try:
        _external.mkdir(parents=True, exist_ok=True)
        sys.pycache_prefix = str(_external)
        os.environ["PYTHONPYCACHEPREFIX"] = str(_external)
    except OSError:
        pass
sys.dont_write_bytecode = True

# The magic number this interpreter writes at the head of every .pyc. A cache
# written by a different Python is not read at all, so it is not the hazard.
MAGIC = importlib.util.MAGIC_NUMBER

# How many cache folders the tree is walked for before the walk stops. Measured
# on this tree 2026-09-02: the full walk took 3.0s and the full staleness scan
# 7.5s, on 416 python files, and `doctor` calls this before it prints anything.
# The number a person acts on is "there are caches in the tree" — the exact
# count past a couple of dozen changes nothing — so the walk stops once it has
# enough to say that, and says it stopped.
SCAN_LIMIT = 25

# Bytes of a timestamp-based pyc header: magic, flags, source mtime, source
# size. Hash-based pycs (PEP 552) set bit 0 of the flags and carry a hash where
# the mtime would be, which is exactly the format that CANNOT go stale.
HEADER = 16


# Intention: what a cache says about the source it was made from, or nothing
# when it will not answer. A short unreadable file is not a crisis and not a
# finding — it is a cache that this interpreter would rewrite anyway.
def recorded(cache: Path) -> dict:
    try:
        head = cache.read_bytes()[:HEADER]
    except OSError:
        return {}
    if len(head) < HEADER or head[:4] != MAGIC:
        return {}
    flags = struct.unpack("<I", head[4:8])[0]
    if flags & 0b1:
        return {"hashed": True}
    mtime, size = struct.unpack("<II", head[8:16])
    return {"hashed": False, "mtime": mtime, "size": size}


# Intention: the caches that are PROVABLY wrong — the source has changed since
# the cache was written and the cache is still there. This is the strong
# finding, and on a filesystem that reports mtimes honestly it is the whole
# story. Here it is only half of it, which is why `beside` exists.
def stale(root) -> list:
    home = Path(root).resolve()
    found = []
    for cache in home.rglob("__pycache__/*.pyc"):
        source = cache.parent.parent / (cache.name.split(".")[0] + ".py")
        if not source.is_file():
            found.append({"cache": str(cache), "source": str(source),
                          "why": "the source it was made from is gone"})
            continue
        said = recorded(cache)
        if not said or said.get("hashed"):
            continue
        try:
            stat = source.stat()
        except OSError:
            continue
        if int(stat.st_mtime) != said["mtime"] or stat.st_size != said["size"]:
            found.append({"cache": str(cache), "source": str(source),
                          "why": "the source has changed since this was written"})
    return found


# Intention: caches sitting INSIDE the tree, which is the condition that lets a
# stale one be believed. Reported per folder rather than per file, because a
# person acts on "this folder should not have a cache" and cannot act on four
# hundred individual .pyc paths.
def beside(root, limit: int = 0) -> list:
    home = Path(root).resolve()
    found = []
    for one in home.rglob("__pycache__"):
        if one.is_dir():
            found.append(str(one))
            if limit and len(found) >= int(limit):
                break
    return sorted(found)


# Intention: THE ONE THAT IS ABOUT THIS PROCESS RATHER THAN THE DISK. Every
# question above reads files; this reads what the interpreter actually loaded.
# A module whose `__cached__` is inside the tree was served from a cache that
# this tree's filesystem is responsible for, and that is the exact shape of the
# hazard — not a file somewhere, but the code executing right now.
def loaded_from_cache_in(root, prefix: str = "warp2") -> list:
    home = Path(root).resolve()
    found = []
    for name, module in sorted(sys.modules.items()):
        if not name.startswith(str(prefix)):
            continue
        cached = getattr(module, "__cached__", None)
        source = getattr(module, "__file__", None)
        if not cached or not source:
            continue
        try:
            where = Path(cached).resolve()
            came_from = Path(source).resolve()
        except (OSError, ValueError):
            continue
        # Intention: BESIDE THE SOURCE, not merely under the tree, and the
        # difference is not pedantry. With PYTHONPYCACHEPREFIX set — which is
        # the fix — the cache path is the prefix with the source's whole path
        # appended, so it CONTAINS the tree's path and an "is it under the
        # tree" test calls the fixed case broken. A check that fires loudest
        # once the repair is in place is worse than no check.
        beside_it = (where.parent.name == "__pycache__"
                     and where.parent.parent == came_from.parent)
        if beside_it and (home == came_from or home in came_from.parents):
            found.append({"module": name, "cache": str(where)})
    return found


# Intention: the reading, and it says which of the two findings it is. A person
# who is told "3 caches are stale" fixes three files; a person who is told the
# cache is in a place where it can lie deletes the folder and sets the prefix,
# which is the fix that holds. The `why` is written for the second person.
def standing(root, prefix: str = "warp2", deep: bool = False) -> dict:
    # Intention: THE CHEAP DECISIVE QUESTION FIRST. Whether THIS process was
    # served from a cache beside the source is 8ms and is the one that settles
    # whether anything else here can be believed. The disk walks are seconds,
    # and `stale` is the weaker of the two — it cannot see the failure that has
    # actually bitten this tree — so it is asked only when somebody asks for it.
    running = loaded_from_cache_in(root, prefix)
    folders = beside(root, limit=SCAN_LIMIT)
    more = len(folders) >= SCAN_LIMIT
    wrong = stale(root) if deep else []
    count = f"at least {len(folders)}" if more else str(len(folders))
    if running:
        why = (f"{len(running)} loaded module(s) were served from a bytecode "
               f"cache inside this tree. On this filesystem a cache beside the "
               f"source has been seen to shadow an edited file, so what is "
               f"running may not be what is written. Set PYTHONPYCACHEPREFIX "
               f"outside the tree and delete the {count} __pycache__ "
               f"folder(s) — WARP3.bat does both.")
    elif wrong:
        why = (f"{len(wrong)} cache(s) disagree with their own source and are "
               f"still on disk. Nothing loaded from them this run, but the "
               f"next run may.")
    elif folders:
        why = (f"{count} __pycache__ folder(s) are in the tree. Nothing was "
               f"served from them this run; they are still a place a stale "
               f"cache can live.")
    else:
        why = "no bytecode cache is inside the tree; what runs is what is written"
    return {"folders": len(folders), "counted_them_all": not more,
            "stale": len(wrong) if deep else None,
            "running_from_cache": len(running), "where": folders[:5],
            "modules": [one["module"] for one in running[:5]],
            "trustworthy": not running, "why": why}


# Intention: THE ONE OWNER OF "how to run Python so it cannot be lied to". Both
# places that launch a child had `PYTHONDONTWRITEBYTECODE` and believed that was
# enough; it was measured not to be, and so was the obvious repair of pointing
# the cache somewhere else and leaving it there. Putting the whole answer in one
# context manager means a third call site cannot acquire the old wrong belief by
# copying a neighbour, and cannot forget the part that makes it work.
@contextlib.contextmanager
def honest_cache(env: dict):
    scratch = tempfile.mkdtemp(prefix="warp2-pyc-")
    made = dict(env)
    made["PYTHONPYCACHEPREFIX"] = scratch
    # Intention: kept alongside, though it is not what makes this work. It stops
    # the child leaving bytecode anywhere at all, which keeps the scratch empty
    # and makes the guarantee cheap to see rather than merely true.
    made["PYTHONDONTWRITEBYTECODE"] = "1"
    try:
        yield made
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
