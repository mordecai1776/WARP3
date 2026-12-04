# WARP3/warp2/pieces_book/turn.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/pieces_book/turn.py
#  Used by   : warp2/pieces_book/run.py (the `turn` command); warp2/pieces_book/by_cut.py; tests/.
#  Uses      : warp2/pieces_book/{run,shelf,holds,book,miner,cuts}.py; warp2/equation_book/kept_files.py (read); warp2/record/kept_file.py (read_kept, write_kept); (stdlib) math, time, pathlib.
#  Description:
#    ONE TURN OF THE PIECES BOOK: A LITTLE EACH RUN. In the time it is given:
#    (1) files not on the shelf yet are kept, and after each save the miner
#    digs a little further into that file (the next stretch along it) for ways
#    the first look missed; (2) with no new file, it tries to do better - when
#    ways have been found that the shelf's files were kept without, the next
#    EDITION of the shelf is built, every file kept again from its original
#    with all those ways known from the start, a file or two a turn, and taken
#    into use only when the whole edition is smaller and every file read back;
#    otherwise it digs into the file that has waited longest. Small files are
#    thus tried again with what was found in bigger ones. Editions are folders
#    edition-NNNN under the shelf's root; found.json holds the ways dug up and
#    how far along each file the digging is. An old edition is never deleted
#    here. (BUILD_LOG 2585) A kept file's source named under WARP2's state
#    folder, from before the move, is read from the same place in this one.
#    BUILD_LOG 1800c: a shelf is kept by one named cut (cuts.py); digging
#    and keeping again read a file by its shelf's cut. 1320a: a shelf may keep
#    each file alone (run.py); a new edition is kept the way the old one is.
#  User intention (Andrew, 2026-11-18 16:03): "have it mine a little each run and a little
#    each time it saves something ... keep track of what holds what fields or
#    parts of combinations of fields". (02:41): "cover as much of the
#    permutation space that we can at the start because we don't know what
#    will pay off." BUILD_LOG 1710p.
# ============================================================================
"""A turn: keep new files, dig a little after each save, keep the shelf again when the book has grown."""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

from warp2.equation_book import kept_files
from warp2.pieces_book.book import read_book
from warp2.pieces_book.cuts import alone_of, cut_of, fields_by
from warp2.pieces_book.holds import Holds
from warp2.pieces_book.miner import mine
from warp2.pieces_book.shelf import Shelf, way_back
from warp2.record.kept_file import read_kept, write_kept

CURRENT, FOUND = "current.json", "found.json"


def edition(root, number: int) -> Path:
    """Intention: the folder of one edition of the shelf."""
    return Path(root) / f"edition-{number:04d}"


def current(root) -> int:
    """Intention: the number of the edition in use (the first, when none has been taken into use yet)."""
    return int(read_kept(Path(root) / CURRENT, {"edition": 1})["edition"])


def _found(root) -> dict:
    """Intention: the ways dug up since the edition in use was begun, and how far along each file the digging is."""
    return read_kept(Path(root) / FOUND, {"ways": [], "cursor": {}})


def _book_ways(folder) -> list:
    """Intention: the ways of an edition's book, as the miner takes them."""
    return [way_back(json.loads(row["way"])) for row in read_book(folder)]


def _source(entry: dict, root) -> str:
    """Intention (BUILD_LOG 2585): the file a shelf entry was kept from. An entry kept before the move names its
    source under WARP2's state folder, which no longer runs; the same place under this shelf's own state folder is
    the same file (seen 2026-12-03 12:08 UTC: the next edition stopped on WARP2\\state\\store\\tags\\dehydrated\\
    book-0001.json, which is in WARP3's state). A source that is there, or that names no state folder, is as it was."""
    from warp2.tags.media.pictures import in_this_state
    source = str(entry["source"])
    try:
        if Path(source).exists():
            return source
    except OSError:  # fault: ok a path this machine cannot even look at is not there; its place here is tried
        pass
    state = next((up for up in Path(root).resolve().parents if up.name.lower() == "state"), None)
    return source if state is None else in_this_state(source, state)


def dig(root, entry: dict, seconds: float, say=print) -> int:
    """Intention: the miner taken a stretch further along one kept file; ways it finds that the book does not have
    are put in found.json; how many were new."""
    f = fields_by(cut_of(edition(root, current(root))), kept_files.read(_source(entry, root)))
    found = _found(root)
    known = _book_ways(edition(root, current(root))) + [way_back(d) for d in found["ways"]]
    start = int(found["cursor"].get(entry["name"], 0))
    ways, _ = mine(f, known, say, seconds, start)
    new = [d for d in ways if d not in known]
    found["ways"] += [list(d) for d in new]
    found["cursor"][entry["name"]] = (start + max(f.size // max(math.isqrt(math.isqrt(f.size)), 1), 1)) % f.size
    write_kept(Path(root) / FOUND, found)
    say(f"   dug into {entry['name']} from field {start:,}: {len(new)} new ways", flush=True)
    return len(new)


def again(root, seconds: float, say=print) -> str:
    """Intention: the next edition built a file at a time - every file of the edition in use kept again from its
    original, with every way known from the start - and taken into use when it is whole and smaller. What happened."""
    from warp2.pieces_book.run import keep_folder
    began, now = time.time(), current(root)
    old, new = Shelf(edition(root, now)), Shelf(edition(root, now + 1))
    also = _book_ways(old.folder) + [way_back(d) for d in _found(root)["ways"]]
    done = {e["name"] for e in new.entries()}
    for entry in old.entries():
        if entry["name"] in done:
            continue
        if time.time() - began > seconds:
            return f"edition {now + 1}: {len(done)} of {len(old.entries())} files kept again so far"
        keep_folder(new.folder, [_source(entry, root)], say, seconds - (time.time() - began), also, cut_of(old.folder), alone_of(old.folder))
        done.add(entry["name"])
    was, is_now = sum(e["kept"] for e in old.entries()), sum(e["kept"] for e in new.entries()[-len(old.entries()):])
    write_kept(Path(root) / FOUND, {"ways": [], "cursor": _found(root)["cursor"]})
    if is_now < was:
        write_kept(Path(root) / CURRENT, {"edition": now + 1})
        return f"edition {now + 1} taken into use: {is_now:,} bytes against {was:,}"
    return f"edition {now + 1} is not smaller ({is_now:,} bytes against {was:,}): edition {now} stays in use"


def turn(root, paths: list, seconds: float, say=print, cut=None, alone=False) -> list:
    """Intention: one turn in the time given - new files kept (a little digging after each save); with none new, the
    shelf kept again when ways have been found since, else digging into the file that has waited longest. What was done.
    `cut` and `alone` are how a new shelf is kept (1800c, 1320a)."""
    from warp2.pieces_book.run import keep_folder
    began, did = time.time(), []
    folder = edition(root, current(root))
    have = {e["name"] for e in Shelf(folder).entries()}
    fresh = [p for p in paths if Path(p).name not in have]
    left = lambda: seconds - (time.time() - began)
    for at, path in enumerate(fresh):
        if left() <= 0:
            did.append(f"{len(fresh) - at} new files wait for the next turn")
            break
        share = left() / (len(fresh) - at)
        rows = keep_folder(folder, [path], say, share / 2, (), cut, alone)
        did.append(f"kept {Path(path).name}: {rows[0]['kept'] / rows[0]['plain'] * 100:.1f}%")
        entries = Shelf(folder).entries()
        if "note" not in rows[0] and left() > 0:
            dig(root, entries[-1], min(share / 2, left()), say)
    entries = Shelf(folder).entries()
    if fresh or not entries or left() <= 0:
        return did
    # Intention: the shelf is kept again when some file on it was kept before the book had all its ways (a small
    # thing tried again with what was found in bigger ones) or digging has found ways since - once for each size
    # the book has had, so an edition that came out no smaller is not built over and over.
    found = _found(root)
    size = len(read_book(folder)) + len(found["ways"])
    tried = read_kept(Path(root) / CURRENT, {}).get("tried", 0)
    building = edition(root, current(root) + 1).exists() and tried != size
    if building or ((found["ways"] or Holds(folder).waiting(len(read_book(folder)))) and tried != size):
        did.append(again(root, left(), say))
        if not did[-1].endswith("so far"):
            write_kept(Path(root) / CURRENT, {"edition": current(root), "tried": size})
    else:
        least = min(entries, key=lambda e: found["cursor"].get(e["name"], 0))
        did.append(f"dug into {least['name']}: {dig(root, least, left(), say)} new ways")
    return did
