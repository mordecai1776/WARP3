# WARP3/warp2/pieces_book/many.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/pieces_book/many.py
#  Used by   : warp2/pieces_book/by_cut.py (back_all); warp2/pieces_book/run.py (the `backall` command); tests/.
#  Uses      : warp2/pieces_book/{run,shelf}.py; (stdlib) concurrent.futures, os.
#  Description:
#    MANY KEPT FILES GIVEN BACK AT ONCE. On a shelf whose files are kept alone
#    no file waits on another, so each is read back in a process of its own,
#    as many at a time as the machine has cores (never more than there are
#    files). The biggest go first so the cores end together. Each file is
#    checked against what was kept, as give_back checks one.
#  User intention (Andrew, 2026-11-18 17:45): "When it gets fast enough on said parts it
#    needs to have the warp hold them in that form." (2026-11-19 13:55): "get
#    it done then". BUILD_LOG 1400m.
# ============================================================================
"""Many kept files read back at once, a process each."""
from __future__ import annotations

import os
from concurrent.futures import ProcessPoolExecutor

from warp2.pieces_book.shelf import Shelf


def _quiet(*said, **how) -> None:
    """Intention: a file read in its own process says nothing line by line; give_many says each as it is done."""


def _one(job: tuple) -> tuple:
    """Intention: one file given back in its own process - (its name, its very bytes)."""
    from warp2.pieces_book.run import give_back
    shelf_folder, name = job
    return name, give_back(shelf_folder, name, _quiet)


def give_many(shelf_folder, names: list, say=print) -> dict:
    """Intention: each named file's very bytes, read back side by side; {name: bytes}."""
    size = {e["name"]: e["plain"] for e in Shelf(shelf_folder).entries()}
    jobs = [(str(shelf_folder), name) for name in sorted(names, key=lambda n: -size[n])]
    back = {}
    # Intention (BUILD_LOG 2317): as many helpers as the free memory pays for; with room for none, read here.
    from warp2.room.helpers import helpers_that_fit
    fit = helpers_that_fit(len(jobs))
    if fit < 2:
        for job in jobs:
            name, raw = _one(job)
            back[name] = raw
            say(f"   read back {name} ({len(raw):,} bytes; {len(back)} of {len(jobs)})", flush=True)
        return back
    with ProcessPoolExecutor(max_workers=fit) as pool:
        for name, raw in pool.map(_one, jobs):
            back[name] = raw
            say(f"   read back {name} ({len(raw):,} bytes; {len(back)} of {len(jobs)})", flush=True)
    return back
