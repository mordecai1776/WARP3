# WARP3/warp2/pieces_book/compiled/door.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/pieces_book/compiled/door.py
#  Used by   : warp2/pieces_book/parts.py (walk_parts, _read_one);
#              warp2/pieces_book/tests/test_the_compiled_walk_keeps_the_same_bytes.py.
#  Uses      : warp2/pieces_book/compiled/{keys,coding,walking,offer_read,named_ways}.py;
#              warp2/pieces_book/{hashing,offers,named,mine_way,vault_way}.py; warp2/record/stop.py (runtime_dir);
#              numba (typed Dict and List); numpy; (stdlib) os, collections, hashlib, shutil, pathlib.
#  Description:
#    THE PYTHON SIDE OF THE COMPILED WALK. `walk_fast` does what
#    kept.walk_file does for a part begun with a fresh State (parts.py walks
#    every part so): every way's offer for every field at once (as before, in
#    numpy), then the compiled run; where a field no way has stops the run,
#    named.choices is asked here (it reads the number mine and the vault) and
#    the compiled side writes it. `read_fast` does what kept.read_file does
#    for a fresh part: the compiled run reads field after field; a field made
#    by the mine or the vault is made here from the parts it read. The
#    machine code numba makes is kept in the warp's runtime folder (not in
#    the synced tree), so it is made once. `ready()` says whether numba is
#    there; parts.py runs the Python walk when it is not.
#  User intention (Andrew, 2026-11-20 "do it all" - the pieces book compiled,
#    bit for bit; 2026-11-22 "Keep going").
# ============================================================================
"""The compiled walk run from Python: the same streams as kept.walk_file, the same fields as kept.read_file."""
from __future__ import annotations

import os
from collections import Counter

import numpy as np

# Intention: the room a table is begun with - only pace; a table grows when a run says it may fill past half.
FIRST_ROOM = 1 << 12  # fault: ok a first size that grows by itself; nothing kept depends on it


def _cache_home() -> None:
    """Intention: numba's machine code kept beside the warp's other runtime files, off the synced tree, in a folder
    named for these files as they are now. numba checks only a file's own time when it reuses machine code, so a
    change in one file could leave another's older code in use (it crashed the process when tried, 2026-11-22);
    a new folder for every change of any of them never can. Older folders are taken away - they are only a cache."""
    if "NUMBA_CACHE_DIR" in os.environ:
        return
    import hashlib
    import shutil
    from pathlib import Path
    from warp2.record.stop import runtime_dir
    here = Path(__file__).resolve().parent
    mark = hashlib.sha256(b"".join(p.read_bytes() for p in sorted(here.glob("*.py")))).hexdigest()[:16]
    home = runtime_dir() / "numba"
    for older in home.glob("*") if home.is_dir() else ():
        if older.name != mark:
            shutil.rmtree(older, ignore_errors=True)
    os.environ["NUMBA_CACHE_DIR"] = str(home / mark)


def ready() -> bool:
    """Intention: whether the compiled walk can run here (numba is there and the parts load)."""
    try:
        _cache_home()
        import numba  # noqa: F401
        from warp2.pieces_book.compiled import walking  # noqa: F401
    except ImportError:  # fault: ok - no numba here; the Python walk runs, as before
        return False
    return True


def _book_parts(ways: list, named: tuple) -> dict:
    """Intention: everything the compiled walk keeps for one part - the ways as numbers, the book's counts, empty."""
    from numba import types
    from numba.typed import Dict
    from warp2.pieces_book.compiled.coding import FULL
    from warp2.pieces_book.compiled.keys import KIND_ROOM, SHIFT
    from warp2.pieces_book.compiled.offer_read import KINDS
    from warp2.pieces_book.compiled.table import new_table
    from warp2.pieces_book.compiled.walking import BOOK, O1, O2
    from warp2.pieces_book.named import LIT, MINE, VAULT_PARTS
    from warp2.pieces_book.state import START
    if len(ways) + SHIFT >= KIND_ROOM:
        raise ValueError("more ways than the compiled walk's keys have room for")
    masks = sorted({d[1] for d in ways if d[0] not in ("bk", "ln")})
    place = {m: at for at, m in enumerate(masks)}
    n = len(ways)
    kinds, backs = np.zeros(n, np.int64), np.zeros(n, np.int64)
    firsts, seconds = np.zeros(n, np.int64), np.zeros(n, np.int64)
    for w, d in enumerate(ways):
        kinds[w] = KINDS[d[0]]
        backs[w] = d[1] if d[0] in ("bk", "ln") else place[d[1]]
        firsts[w] = d[2] if len(d) > 2 else 0
        seconds[w] = d[3] if len(d) > 3 else 0
    made_parts = np.zeros(16, np.int64)
    made_parts[-MINE] = 4  # fault: ok a place in the mine has four parts (named.named_field)
    for kind, many in VAULT_PARTS.items():
        made_parts[-kind] = many
    book = np.zeros(BOOK, np.int64)
    book[1] = FULL
    book[O1] = book[O2] = START
    return {
        "book": book,
        "guess": new_table(FIRST_ROOM, 2), "counts": new_table(FIRST_ROOM, 2), "seen": new_table(FIRST_ROOM, 2),
        "orders": Dict.empty(types.int64, types.int64[:]), "ways_right": np.zeros((n, 2), np.int64),
        "named_most": named_most(named, made_parts),
        "sizes_last": np.zeros(16, np.int64), "asked": np.array([k for k in named if k != LIT], np.int64),
        "made_parts": made_parts, "kinds": kinds, "backs": backs, "firsts": firsts, "seconds": seconds,
        "masks": masks, "walked_ways": np.zeros(n + 1, np.int64), "walked_right": np.zeros(n + 1, np.int64),
        "turned": np.zeros(n + 1, np.int64), "walk_order": np.zeros(n + 1, np.int64),
        "trusts": np.zeros(n + 1, np.float64)}


def named_most(named: tuple, made_parts: np.ndarray) -> int:
    """Intention: the most guesser settings one field kept by a named way can add - two for each named way asked,
    two for the sign, and fourteen for each number it may write (six size answers and the lowest bit, two settings
    each; the most numbers is the most parts a named way has, two for round and power)."""
    return 2 * len(named) + 2 + 14 * max(int(made_parts.max()), 2)


def _grown(p: dict) -> None:
    """Intention: every table given twice the room it needs - a run stopped because one might fill past half."""
    from warp2.pieces_book.compiled.table import grown
    ways = p["ways_right"].shape[0]
    p["guess"] = grown(p["guess"], 3 * (ways + 1) + p["named_most"])
    p["counts"] = grown(p["counts"], ways + 1)
    p["seen"] = grown(p["seen"], len(p["masks"]))


def _as_array(values):
    """Intention: a typed list of whole numbers as an array (compiled, so it is quick)."""
    from warp2.pieces_book.compiled.coding import listed
    return listed(values)


def walk_fast(f: np.ndarray, G: np.ndarray, off: int, ways: list, named: tuple) -> dict:
    """Intention: kept.walk_file for a part begun with a fresh State holding `named` and `ways` - the same streams,
    the same counts, and the ways' right/tried counts (for parts.walk_parts' book)."""
    _cache_home()
    from numba import types
    from numba.typed import List
    from warp2.pieces_book.compiled.walking import ENDED, GROW, run_write, write_named
    from warp2.pieces_book.hashing import earlier_same, field_hashes, last_two
    from warp2.pieces_book.named import (MINE, NAMES, VAULT, VAULT_JOIN, VAULT_NEAR, VAULT_PART,
                                         VAULT_SHIFT_PART, choices)
    from warp2.pieces_book.offers import FAMILY, vec_offer
    from warp2.pieces_book import vault_way
    if VAULT in named:
        vault_way.look(f)
    # Intention (BUILD_LOG 2234): the ways a value is named by are worked out once in this walk (named.py _of_value).
    from warp2.pieces_book.named import forget_same
    forget_same()
    n = int(f.size)
    p = _book_parts(ways, named)
    H = field_hashes(G)
    T = np.arange(off, off + n)
    twos = {m: last_two(H, m) for m in {d[1] for d in ways if d[0] not in ("bk", "ln")}}
    rows = (np.stack([vec_offer(d, G, T, twos) for d in ways]) if ways else np.zeros((0, n))).astype(np.int64)
    rows = np.ascontiguousarray(rows)
    prev = earlier_same(H)[off:off + n]
    far = np.where(prev >= 0, T - prev, 0).tolist()
    fields = np.ascontiguousarray(f, dtype=np.int64)
    fl = f.tolist()
    flags = tuple(k in named for k in (MINE, VAULT, VAULT_NEAR, VAULT_PART, VAULT_SHIFT_PART, VAULT_JOIN))
    out, tails = List.empty_list(types.int64), List.empty_list(types.int64)
    kinds_kept, walks, firsts_kept = np.zeros(n, np.int64), np.zeros(n, np.int64), np.zeros(n, np.int64)
    at = 0
    while at < n:
        at, why = run_write(p["book"], out, tails, p["guess"], p["orders"], p["ways_right"], p["counts"], p["seen"],
                            p["named_most"], rows, fields, at, kinds_kept, walks, firsts_kept, p["walked_ways"],
                            p["walked_right"], p["turned"], p["walk_order"], p["trusts"])
        if why == GROW:
            _grown(p)
            continue
        if why == ENDED:
            break
        first = int(firsts_kept[at])
        kind, parts = choices(fl[at], first, far[at], *flags)
        write_named(p["book"], out, tails, p["guess"], p["sizes_last"], p["asked"], p["made_parts"], at,
                    fields[at], first, kind, np.array(parts, np.int64), kinds_kept)
        at += 1
    coded = _as_array(out).astype(np.uint8).tobytes() + int(p["book"][0]).to_bytes(4, "big")
    tail_bytes = np.packbits(_as_array(tails).astype(np.uint8)).tobytes()
    by_way = Counter(kinds_kept.tolist())
    credit = Counter()
    for kind, many in by_way.items():
        credit[FAMILY[ways[kind][0]] if kind >= 0 else NAMES[kind]] += many
    return {"coded": coded, "tails": tail_bytes, "credit": dict(credit), "by_way": dict(by_way),
            "tried": int(walks.sum()), "first_right": int(((kinds_kept >= 0) & (walks == 1)).sum()),
            "none": int((kinds_kept < 0).sum()), "spent": {}, "ways_right": p["ways_right"]}


def read_fast(n: int, coded: bytes, tails: bytes, ways: list, named: tuple) -> list:
    """Intention: kept.read_file for a fresh part - its n fields read back from the two kept streams."""
    _cache_home()
    from warp2.pieces_book.compiled.walking import ENDED, GROW, finish_read, run_read
    from warp2.pieces_book.mine_way import made as mine_made
    from warp2.pieces_book.named import MINE, VAULT_MADE, VAULT_PARTS
    p = _book_parts(ways, named)
    book = p["book"]
    book[3] = 4
    book[2] = int.from_bytes(bytes(coded[:4]).ljust(4, b"\0"), "big")
    coded_arr = np.frombuffer(bytes(coded), dtype=np.uint8)
    bits = np.unpackbits(np.frombuffer(bytes(tails), dtype=np.uint8)) if tails else np.zeros(0, np.uint8)
    masks = p["masks"]
    offsets = np.array([o for m in masks for o in m], np.int64)
    sizes = np.array([len(m) for m in masks], np.int64)
    starts = np.concatenate([[0], np.cumsum(sizes)[:-1]]).astype(np.int64) if masks else np.zeros(0, np.int64)
    tops = np.array([max(m) for m in masks], np.int64)
    m = len(masks)
    mkeys, valid = np.zeros(m, np.int64), np.zeros(m, np.int64)
    t1s, t2s = np.zeros(m, np.int64), np.zeros(m, np.int64)
    done, hashes = np.zeros(n, np.int64), np.zeros(n, np.uint64)
    made = np.zeros(int(p["made_parts"].max()) or 1, np.int64)
    at = 0
    while at < n:
        at, why, kind = run_read(book, coded_arr, bits, p["guess"], p["orders"], p["ways_right"], p["counts"],
                                 p["named_most"], p["sizes_last"], p["asked"], p["made_parts"], p["kinds"], p["backs"],
                                 p["firsts"], p["seconds"], done, hashes, at, offsets, starts, sizes, tops, p["seen"],
                                 mkeys, valid, t1s, t2s, made, p["walked_ways"], p["walked_right"], p["turned"],
                                 p["walk_order"], p["trusts"])
        if why == GROW:
            _grown(p)
            continue
        if why == ENDED:
            break
        parts = [int(x) for x in made[:p["made_parts"][-kind]]]
        v = mine_made(*parts) if kind == MINE else VAULT_MADE[kind](*parts[:VAULT_PARTS[kind]])
        finish_read(book, done, hashes, at, v, kind, p["seen"], mkeys, valid, t1s)
        at += 1
    return done.tolist()
