# WARP3/warp2/pieces_book/run.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/pieces_book/run.py
#  Used by   : python -m warp2.pieces_book.run keep|back|holds|turn|any|backany|backall|hold|unhold ... (by hand or the command lane);
#              warp2/pieces_book/{turn,by_cut}.py; tests/.
#  Uses      : warp2/pieces_book/{cuts,kept,parts,miner,state,named,shelf,ledger,holds,book,timing}.py; warp2/equation_book/kept_files.py (read); warp2/util.py (sha256_hex, atomic_write_bytes); numpy; (stdlib) copy, json, lzma, sys, pathlib.
#  Description:
#    A FOLDER'S FILES KEPT ON A SHELF, GIVEN BACK, AND WHAT HOLDS WHAT. `keep
#    <shelf> <files>`: the shelf's earlier files are read back first (the book
#    learns as files go by, so that is how the book is where it was), then each
#    new file is written, read back from its kept bytes and checked, put on the
#    shelf, and noted in the ledger, the holds record and the book. `back
#    <shelf> <name> <to>`: a kept file written out again, checked against its
#    sha256. `holds <shelf>`: for each way, the files it keeps fields of; and
#    the files kept before the book grew, longest wait first. A file the cut
#    does not fit is said so and not put on the shelf. Originals are never
#    touched. Progress is printed as it goes. BUILD_LOG 1800c: a shelf is kept
#    by one named cut (cuts.py); `any <root> <seconds> <files>` keeps each file
#    on the shelf of the cut proven cheapest for it and `backany <root> <name>
#    <to>` gives one back (by_cut.py). BUILD_LOG 1320a: on a shelf whose files
#    are kept ALONE, a file is written with a fresh guesser from the book's
#    ways the miner finds use for, and is read back from its own kept form and
#    the book - no file before it is read. 1420b: a new shelf kept alone is
#    begun with the number mine's box saves among its named ways. 1440p: a file
#    kept alone is walked in parts that are read back side by side (parts.py).
#  User intention (Andrew, 2026-11-18 16:03): "have it mine a little each run and a little
#    each time it saves something ... keep track of what holds what fields or
#    parts of combinations of fields". (02:41): "cover as much of the
#    permutation space that we can at the start because we don't know what
#    will pay off." BUILD_LOG 1655p.
# ============================================================================
"""keep / back / holds for one shelf of the pieces book."""
from __future__ import annotations

import copy
import pickle
import json
import lzma
import sys
import time
from pathlib import Path

import numpy as np

from warp2.equation_book import kept_files
from warp2.pieces_book.book import add_to_book, read_book, write_book, written
from warp2.pieces_book.cuts import alone_of, bytes_by, cut_of, fields_by, named_of, set_cut
from warp2.pieces_book.holds import Holds
from warp2.pieces_book.kept import between, read_file, write_file
from warp2.pieces_book.ledger import Ledger
from warp2.pieces_book.miner import mine
from warp2.pieces_book.named import NAMES, ORDER, ORDER_NOW
from warp2.pieces_book.parts import read_parts, write_parts
from warp2.pieces_book.shelf import Shelf, way_back
from warp2.pieces_book.state import State
from warp2.pieces_book.timing import phase
from warp2.util import atomic_write_bytes, sha256_hex


class _Replay:
    """Intention: the reading side of a shelf - the fields so far, each file's fields, and the book as it was."""

    def __init__(self, shelf: Shelf) -> None:
        """Intention: nothing read yet."""
        self.shelf, self.st = shelf, State(ORDER)
        self.out, self.H, self.settings, self.files = [], [], {}, []

    def next(self, fields: int, ways: list, coded: bytes, tails: bytes) -> list:
        """Intention: the next file in the order read back from its kept form."""
        if self.files:
            between(self.out, self.H, self.settings, -len(self.files))
        back = read_file(fields, coded, tails, ways, self.out, self.H, self.settings, self.st)
        self.files.append(np.asarray(back, dtype=np.int64))
        return back

    def through(self, upto: int, say) -> None:
        """Intention: the shelf's files read back in order, up to and with place `upto`."""
        for entry in self.shelf.entries()[:upto]:
            say(f"   reading back {entry['name']} ({entry['place']})", flush=True)
            self.next(entry["fields"], *self.shelf.form(entry["place"]))


WHERE = "where.pickle"


def _where(shelf: Shelf, say) -> tuple:
    """Intention (1710p): the reading side and the writing side as they stood after the shelf's last file - taken
    from where.pickle when it is of this many files (written after every keeping, so a turn does not read the whole
    shelf back to carry on), else worked out by reading the shelf back."""
    count, path = len(shelf.entries()), shelf.folder / WHERE
    if count and path.is_file():
        with open(path, "rb") as kept:
            held = pickle.load(kept)
        if held["count"] == count:
            held["replay"].shelf = shelf
            return held["replay"], held["writing"]
    replay = _Replay(shelf)
    replay.through(count, say)
    return replay, copy.deepcopy(replay.st)


def _book_ways(shelf_folder) -> list:
    """Intention: the ways of a shelf's book, in the places they hold."""
    return [way_back(json.loads(row["way"])) for row in read_book(shelf_folder)]


def _keep_alone(shelf_folder, f, raw: bytes, cut: str, say, seconds, also, named: tuple) -> tuple:
    """Intention (1320a, 1440p): one file kept alone - the book's ways (and `also`) offered to the miner over the
    whole file, the file then walked in parts with a guesser each (parts.py), the ways named by their places in the
    book; read back from that alone and checked. (what was got, its kept ways, the counts for the book, how many of
    its ways the book had, the parts' streams)."""
    began, known = time.time(), _book_ways(shelf_folder)
    with phase("file_mining"):
        ways, mined = mine(f, known + [d for d in also if d not in known], say, seconds)
    with phase("file_write_parts"):
        streams, got, whole = write_parts(f, ways, named)
    with phase("file_read_back"):
        if bytes_by(cut, read_parts(int(f.size), streams, ways, named)) != raw:
            raise ValueError("the file did not come back the same from its kept form - not put on the shelf")
    got.update(ways=ways, mined=mined, seconds=time.time() - began)
    return got, add_to_book(shelf_folder, whole), whole, sum(d in known for d in ways), streams


def _keep_chained(replay, writing, f, raw: bytes, cut: str, say, seconds, also) -> tuple:
    """Intention: one file kept after the shelf's earlier files (they are read first to read it back); the same four."""
    marks = [np.concatenate((b, [-(k + 1)])) for k, b in enumerate(replay.files)]
    G = np.concatenate(marks + [f]).astype(np.int64)
    known = len(writing.ways)
    got = write_file(f, G, G.size - f.size, writing, say, seconds, also)
    if bytes_by(cut, replay.next(f.size, got["ways"], got["coded"], got["tails"])) != raw:
        raise ValueError("the file did not come back the same from its kept form - not put on the shelf")
    return got, got["ways"], writing, known, [got["coded"], got["tails"]]


def keep_folder(shelf_folder, paths: list, say=print, seconds=None, also=(), cut=None, alone=False) -> list:
    """Intention: each file kept on the shelf, checked, and written down; a row each. `seconds` is the time the miner
    may take on each file; `also` are ways to try from the start; `cut` and `alone` are how a new shelf is kept
    (1800c, 1320a) - a shelf with files keeps the cut and the way it has."""
    shelf, ledger, holds = Shelf(shelf_folder), Ledger(shelf_folder), Holds(shelf_folder)
    if shelf.entries() or not cut:
        cut, alone = cut_of(shelf_folder), alone_of(shelf_folder) if shelf.entries() else alone
    # Intention (1420b): a new shelf kept alone is begun with every named way there is now; a shelf with files keeps its own.
    asked = named_of(shelf_folder) if shelf.entries() or not alone else ORDER_NOW
    replay, writing = (None, None) if alone else _where(shelf, say)
    rows = []
    for path in paths:
        raw = kept_files.read(path)
        f = fields_by(cut, raw)
        xz = len(lzma.compress(raw, preset=lzma.PRESET_EXTREME | lzma.PRESET_DEFAULT))
        say(f"{path}: {len(raw):,} bytes", flush=True)
        if f is None:
            rows.append({"file": str(path), "plain": len(raw), "kept": len(raw), "xz": xz, "note": f"the {cut} cut does not fit"})
            continue
        if alone:
            got, kept_ways, st, known, streams = _keep_alone(shelf_folder, f, raw, cut, say, seconds, also, asked)
        else:
            got, kept_ways, st, known, streams = _keep_chained(replay, writing, f, raw, cut, say, seconds, also)
        set_cut(shelf_folder, cut, alone, asked)
        line = shelf.add_pieces(Path(path).name, raw, int(f.size), kept_ways, streams, str(path))
        named = {(written(st.ways[k]) if k >= 0 else NAMES[k]): c for k, c in got["by_way"].items()}
        holds.note(line["name"], named, len(read_book(shelf_folder)) if alone else len(st.ways))
        if not alone:
            write_book(shelf_folder, st)
            with open(shelf.folder / WHERE, "wb") as kept:
                pickle.dump({"count": line["place"], "replay": replay, "writing": writing}, kept)
        row = ledger.add({"file": line["name"], "plain": len(raw), "kept": line["kept"], "xz": xz, "fields": int(f.size),
                          "from_book": known, "new": len(got["ways"]) - known if alone else len(got["ways"]), "mined": got["mined"],
                          "first_right": got["first_right"] / f.size, "none": got["none"] / f.size,
                          "tried_a_field": got["tried"] / f.size, "seconds": got["seconds"],
                          "by_ways": {k: v / f.size for k, v in sorted(got["credit"].items(), key=lambda kv: -kv[1])}})
        rows.append(row)
        say(f"   kept {row['kept']:,} bytes = {row['kept'] / row['plain'] * 100:.2f}% (xz {xz / len(raw) * 100:.2f}%), read back the"
            f" same; first guess right {row['first_right'] * 100:.1f}%, ways tried a field {row['tried_a_field']:.2f}", flush=True)
    return rows


def give_back(shelf_folder, name: str, say=print) -> bytes:
    """Intention: a kept file's very bytes, checked - read from its own kept form and the book when the shelf's files
    are kept alone (1320a), else from the shelf with the files before it read first."""
    shelf = Shelf(shelf_folder)
    entry = [e for e in shelf.entries() if e["name"] == name][-1]
    if alone_of(shelf_folder):
        places, streams = shelf.pieces(entry["place"])
        book = _book_ways(shelf_folder)
        fields = read_parts(entry["fields"], streams, [book[k] for k in places], named_of(shelf_folder))
    else:
        replay = _Replay(shelf)
        replay.through(entry["place"], say)
        fields = replay.files[-1]
    raw = bytes_by(cut_of(shelf_folder), fields)
    if sha256_hex(raw) != entry["sha256"]:
        raise ValueError(f"{name} read from the shelf is not the file that was kept")
    return raw


def said_holds(shelf_folder) -> list:
    """Intention: what holds what, in lines to print - each way's files, then the files waiting to be kept again."""
    holds, book = Holds(shelf_folder), read_book(shelf_folder)
    lines = [f"{row['way']} right {row['right']:,} of {row['tried']:,}: "
             + ", ".join(f"{n} {c:,}" for n, c in holds.holding(row["way"])) for row in book]
    lines += [f"waiting: {n} (kept {behind} ways ago)" for n, behind in holds.waiting(len(book))]
    return lines


def main(argv: list) -> int:
    """Intention: keep <shelf> <files...> | back <shelf> <name> <to> | holds <shelf> | turn <shelf> <seconds> <files...>
    - each on the shelf's edition in use (turn.py); any <root> <seconds> <files...> | backany <root> <name> <to> - each
    file on the shelf of its own cut (by_cut.py); backall <root> <to folder> - every file under a root, read side by side; hold <seconds> <small|fast> <files...> | unhold <files...> - a file held in the book's form under
    its own name (one_file.py)."""
    from warp2.pieces_book.by_cut import back_all, back_any, keep_any
    from warp2.pieces_book.one_file import hold, unhold
    from warp2.pieces_book.turn import current, edition, turn
    what = argv[0]
    if what == "hold":
        # Intention (1520d): hold <seconds> <small|fast> <files...> - each file held in the book's form in place of itself.
        for path in argv[3:]:
            plain, now = hold(path, float(argv[1]), argv[2] == "fast", print)
            print(f"{path}: {plain:,} bytes plain, {now:,} on disk now")
        return 0
    if what == "unhold":
        for path in argv[1:]:
            print(f"{path}: {unhold(path):,} bytes, plain again")
        return 0
    if what == "any":
        print("\n".join(keep_any(argv[1], argv[3:], float(argv[2]))))
        return 0
    if what == "backall":
        for name, raw in back_all(argv[1]).items():
            atomic_write_bytes(Path(argv[2]) / name, raw)
        print(f"every file under {argv[1]} written to {argv[2]}, the same as was kept")
        return 0
    if what == "backany":
        atomic_write_bytes(Path(argv[3]), back_any(argv[1], argv[2]))
        print(f"{argv[2]} written to {argv[3]}, the same as was kept")
        return 0
    shelf_folder = edition(argv[1], current(argv[1]))
    if what == "turn":
        print("\n".join(turn(argv[1], argv[3:], float(argv[2]))))
    elif what == "back":
        atomic_write_bytes(Path(argv[3]), give_back(shelf_folder, argv[2]))
        print(f"{argv[2]} written to {argv[3]}, the same as was kept")
    elif what == "holds":
        print("\n".join(said_holds(shelf_folder)))
    else:
        print("data | plain size | kept size | percent | xz | by which ways")
        for r in keep_folder(shelf_folder, argv[2:]):
            ways = r.get("note") or ", ".join(f"{k} {v * 100:.1f}%" for k, v in r["by_ways"].items())
            print(f"{r['file']} | {r['plain']:,} | {r['kept']:,} | {r['kept'] / r['plain'] * 100:.1f}% | {r['xz'] / r['plain'] * 100:.1f}% | {ways}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
