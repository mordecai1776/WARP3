# WARP3/warp2/pieces_book/by_cut.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/pieces_book/by_cut.py
#  Used by   : warp2/pieces_book/run.py (the `any` and `backany` commands); tests/.
#  Uses      : warp2/pieces_book/{choose,cuts,turn,run,shelf,many,timing}.py; warp2/equation_book/kept_files.py (read); (stdlib) time, pathlib.
#  Description:
#    ANY FILE KEPT, EACH ON THE SHELF OF ITS OWN CUT. Under one root there is a
#    shelf for each cut (a folder of the cut's name, with its own editions and
#    book). A file's cut is proven on a stretch (choose.py) and the file is
#    given to that shelf's turn (turn.py), so it is kept, dug into, and kept
#    again like any other. A file already on a shelf is not tried again. A file
#    is given back from whichever shelf holds it. BUILD_LOG 1320a: each file
#    on these shelves is kept alone. 1400m: every file under a root given back
#    at once, side by side (many.py).
#  User intention (Andrew, 2026-11-18 17:45): "we need to make sure it also covers itself
#    and the kg it needs to work on all parts of the warp." BUILD_LOG 1800c.
# ============================================================================
"""Any file kept on the shelf of the cut that proves cheapest for it, and given back from there."""
from __future__ import annotations

import time
from pathlib import Path

from warp2.equation_book import kept_files
from warp2.pieces_book.choose import best_cut
from warp2.pieces_book.cuts import CUTS
from warp2.pieces_book.shelf import Shelf
from warp2.pieces_book.turn import current, edition, turn
from warp2.pieces_book.timing import phase


def held_by(root, name: str) -> str:
    """Intention: the cut whose shelf holds a file of this name, or "" when none does."""
    for cut in CUTS:
        folder = Path(root) / cut
        if folder.is_dir() and any(e["name"] == name for e in Shelf(edition(folder, current(folder))).entries()):
            return cut
    return ""


def keep_any(root, paths: list, seconds: float, say=print) -> list:
    """Intention: each file kept on its cut's shelf in an even share of the time - half to prove the cut, half to keep; what was done."""
    began, did = time.time(), []
    for at, path in enumerate(paths):
        share = max(seconds - (time.time() - began), 0) / (len(paths) - at)
        cut = held_by(root, Path(path).name)
        if not cut:
            say(f"{path}: which cut", flush=True)
            with phase("cut_selection", Path(path).name):
                cut, _ = best_cut(kept_files.read(path), share / 2, say)
            share /= 2
        # Intention (1320a): these shelves keep each file alone, so one file is given back without reading the rest.
        with phase("keep_on_shelf", Path(path).name):
            did += [f"{cut}: {line}" for line in turn(Path(root) / cut, [path], share, say, cut, True)]
    return did


def back_any(root, name: str, say=print) -> bytes:
    """Intention: a kept file's very bytes, from whichever cut's shelf holds it."""
    from warp2.pieces_book.run import give_back
    cut = held_by(root, name)
    if not cut:
        raise ValueError(f"{name} is on no shelf under {root}")
    folder = Path(root) / cut
    return give_back(edition(folder, current(folder)), name, say)


def back_all(root, say=print) -> dict:
    """Intention (1400m): every file kept under a root given back, each shelf's files read side by side; {name: bytes}."""
    from warp2.pieces_book.many import give_many
    back = {}
    for cut in CUTS:
        folder = Path(root) / cut
        if folder.is_dir():
            shelf_folder = edition(folder, current(folder))
            back.update(give_many(shelf_folder, [e["name"] for e in Shelf(shelf_folder).entries()], say))
    return back
