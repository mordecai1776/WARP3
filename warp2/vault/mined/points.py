# WARP3/warp2/vault/mined/points.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/vault/mined/points.py
#  Used by   : warp2/vault/mined/{dig,touch}.py; warp2/pieces_book/vault_way.py; tests/.
#  Uses      : warp2/vault/mined/small.py (a part kept small); warp2/corpus/convert/memory.py (free_bytes); numpy;
#              (stdlib) functools, os, pathlib.
#  Description:
#    THE POINTS THE MINE HAS FOUND, ON DISK IN THE VAULT. A point is a number
#    and the place that makes it. They are kept in parts: for each part one
#    file of the numbers in rising order (numbers-NNNNNN.npy) and one of
#    their places in the same order (places-NNNNNN.npy), both plain arrays -
#    nothing is packed, so a number is found by halving the open file and
#    only the few pages looked at are read. `add` writes a new part (a number
#    made at more than one place keeps its cheapest) and then settles the
#    parts: while the newest holds at least half as many points as the one
#    before it, and both fit the memory free now, the two are made one - so
#    the parts stay few however long the store grows. `find` gives the places
#    of the numbers asked for, the cheapest when several parts have one.
#    Nothing is ever taken out. 0510y - a place has room for any
#    permutation's number (the first form gave it one byte, and the first dig
#    over the new permutations stopped at number 259); a part written in the
#    first form is read as it is and takes the wider form when it is joined.
#    A starter has eight bytes: seeds up to six digits a box (`holds`).
#    0600z - a part is kept small (small.py): its record is the runs that
#    pay, each once, and its look-up is made from the points and can be made
#    again from the record (`remake`; done by itself when a look-up is
#    missing). The parts written before as plain arrays are still read, and
#    take the small form when they are joined. What is said above of plain
#    arrays is how a part is held in memory while it is written or joined.
#    0625a - a reader and a digger may be at the vault at once (06:05 on the
#    PC a reader listed the parts, the bring-in's dig joined two of them, and
#    the reader then found a file gone). A joined part is whole on disk
#    before the two it came from are taken away, record first; so whoever
#    reads and finds a part gone looks at the parts afresh and reads again
#    (`_steady`).
#    3001 - a part whose look-up reads broken (small.BrokenLook) has it set
#    aside and made again from its record, then is read again (`_mended`); a
#    stream of blocks goes on in the remade part past the last number it gave.
#  User intention (Andrew, 2026-11-18 02:18): the mine keeps every point it finds; when a needed
#    piece meets a mined point it becomes a special case in the book.
#    (2026-11-20 03:35): "It should be using the vault as storage for the
#    mine". BUILD_LOG 0345v.
# ============================================================================
"""The mined points in the vault: numbers in order with their places, in parts that are joined as they grow."""
from __future__ import annotations

import functools
import os
from pathlib import Path

import numpy as np

from warp2.corpus.convert.memory import free_bytes
from warp2.vault.mined import small

NUMBERS, PLACES, NEW = "numbers-%06d.npy", "places-%06d.npy", ".new"
# Intention: a place as it is kept - the five parts in the order rule.made takes them.
PARTS = ("setting", "digits", "starter", "row", "box")
PLACE = np.dtype([("setting", "<u4"), ("digits", "<u4"), ("starter", "<u8"), ("row", "<u8"), ("box", "u1")])
# Intention: one past the biggest starter a place has room for.
STARTER_ROOM = 1 << (8 * PLACE["starter"].itemsize)  # fault: ok eight bits to a byte


def _steady(read):
    """Intention (0625a): a reading done again from the start when a part it listed was joined away under it - the
    joined part is always whole before the old ones go, so the next look finds every point."""
    @functools.wraps(read)
    def reading(*given, **named):
        """Intention: read; a part gone while reading means the parts changed, so look afresh and read again."""
        while True:
            try:
                return read(*given, **named)
            except FileNotFoundError:  # fault: ok a digger joined this part away while it was being read; the reading starts again
                continue
    return reading


def holds(starters: int) -> bool:
    """Intention: whether a seed size with this many starters fits the room a place gives a starter."""
    return starters <= STARTER_ROOM


def _plain(home, index: int) -> bool:
    """Intention: whether this part is one written before parts were kept small (two plain arrays)."""
    return (Path(home) / (NUMBERS % index)).is_file() and (Path(home) / (PLACES % index)).is_file()


def indexes(home) -> list:
    """Intention: the numbers of the parts that are whole on disk, oldest first - small ones by their record,
    ones from before by their two arrays."""
    found = {int(path.stem.split("-")[1]) for path in Path(home).glob("runs-*.bin")}
    found |= {int(path.stem.split("-")[1]) for path in Path(home).glob("numbers-*.npy") if _plain(home, int(path.stem.split("-")[1]))}
    return sorted(found)


def remake(home, index: int) -> int:
    """Intention: a small part's look-up made again from its record alone - every run of the record run by the
    rule; how many points it then holds."""
    numbers, places = _cheapest(*small.made_again(small.runs(home, index), PLACE))
    small.write(home, index, numbers, places)
    return int(numbers.size)


def _mended(read, home, index: int):
    """Intention (3001): a read of a small part; when its look-up is broken, the look-up is set aside, the part made
    again from its record and read once more (a second break is raised, not looped on)."""
    try:
        return read()
    except small.BrokenLook:
        small.set_aside(home, index)
        remake(home, index)
        return read()


def _ready(home, index: int) -> None:
    """Intention: a small part whose look-up is not on disk has it made again before it is read."""
    if not _plain(home, index) and not small.has_look(home, index):
        remake(home, index)


def _open(home, index: int) -> tuple:
    """Intention: one part's points - (numbers in rising order, their places)."""
    if _plain(home, index):
        return (np.load(Path(home) / (NUMBERS % index), mmap_mode="r"), np.load(Path(home) / (PLACES % index), mmap_mode="r"))
    _ready(home, index)
    return _mended(lambda: small.load(home, index, PLACE), home, index)


def _held(home, index: int) -> int:
    """Intention: how many points a part holds."""
    if _plain(home, index):
        return int(np.load(Path(home) / (NUMBERS % index), mmap_mode="r").shape[0])
    _ready(home, index)
    return small.held(home, index)


def _bits(values: np.ndarray) -> np.ndarray:
    """Intention: the exact size in bits of each whole number (no float64 rounding above 2^53)."""
    arr = np.asarray(values)
    x = arr.astype(np.uint64) if np.issubdtype(arr.dtype, np.unsignedinteger) else np.abs(arr.astype(np.int64)).astype(np.uint64)
    out = np.zeros(x.shape, dtype=np.int64)
    for shift in (32, 16, 8, 4, 2, 1):
        hi = x >= (np.uint64(1) << np.uint64(shift))
        out += hi.astype(np.int64) * shift
        x = np.where(hi, x >> np.uint64(shift), x)
    return out + (x > 0).astype(np.int64)


def place_cost(places: np.ndarray) -> np.ndarray:
    """Intention: the size in bits of each place's five parts."""
    return sum(_bits(places[name]) for name in PARTS)


def _cheapest(numbers: np.ndarray, places: np.ndarray) -> tuple:
    """Intention: the points in rising order of number, each number once - at the place that takes the least room."""
    cost = sum(_bits(places[name]) for name in PARTS)
    order = np.lexsort((cost, numbers))
    numbers, places = numbers[order], places[order]
    first = np.concatenate(([True], numbers[1:] != numbers[:-1])) if numbers.size else np.zeros(0, dtype=bool)
    return np.ascontiguousarray(numbers[first]), np.ascontiguousarray(places[first])


def _write(home, index: int, numbers: np.ndarray, places: np.ndarray) -> None:
    """Intention (0600z): one part written in the small form."""
    small.write(home, index, numbers, places)


def _files(home, index: int) -> list:
    """Intention: the files a part is kept in."""
    # Intention (0625a): the record is first, so a part being taken away stops counting before its look-up goes.
    names = (NUMBERS, PLACES) if _plain(home, index) else (small.RUNS, small.LOOK, small.BLOCKS)
    return [Path(home) / (name % index) for name in names]


def _joined(home, older: int, newer: int) -> bool:
    """Intention: two parts made one under a new number, the two then taken away; False when their files could not
    be taken away (another process has them open - the points are then held twice, which changes no answer)."""
    a, b = _open(home, older), _open(home, newer)
    # Intention (0510y): a part from before places were widened is taken into the form they have now.
    numbers, places = _cheapest(np.concatenate((a[0], b[0])), np.concatenate([np.asarray(x[1]).astype(PLACE) for x in (a, b)]))
    del a, b
    _write(home, newer + 1, numbers, places)
    try:
        for path in _files(home, older) + _files(home, newer):
            if path.is_file():
                os.remove(path)
    except OSError:  # fault: ok a part still open elsewhere stays; its points are in the joined part as well
        return False
    return True


def _settle(home) -> None:
    """Intention: the parts joined from the newest back while the newer of two is at least half the older one and
    both fit the memory free now."""
    while True:
        have = indexes(home)
        if len(have) < 2:
            return
        older, newer = _held(home, have[-2]), _held(home, have[-1])
        room = (older + newer) * (PLACE.itemsize + np.dtype(np.int64).itemsize)
        # Intention: joining holds the two parts and the joined one in memory at once, and sorts them.
        if newer * 2 < older or room * len(PARTS) > free_bytes() or not _joined(home, have[-2], have[-1]):
            return


def add(home, numbers, places) -> int:
    """Intention: new points put in the vault as a part of their own, then the parts settled; how many went in."""
    numbers, places = _cheapest(np.asarray(numbers, dtype=np.int64), np.asarray(places, dtype=PLACE))
    if not numbers.size:
        return 0
    have = indexes(home)
    _write(home, have[-1] + 1 if have else 1, numbers, places)
    _settle(home)
    return int(numbers.size)


@_steady
def find(home, values) -> dict:
    """Intention: {number: its place} for each of these numbers the vault holds - the cheapest place when more than
    one part has it."""
    values = np.unique(np.asarray(values, dtype=np.int64))
    found: dict = {}
    for index in indexes(home) if values.size else []:
        if _plain(home, index):
            numbers, places = _open(home, index)
            at = np.minimum(np.searchsorted(numbers, values), numbers.shape[0] - 1)
            hit = np.flatnonzero(np.asarray(numbers[at]) == values)
            got = values[hit], np.asarray(places[at[hit]]).astype(PLACE)
        else:
            _ready(home, index)
            got = _mended(lambda: small.find(home, index, values, PLACE), home, index)
        for number, row in zip(got[0].tolist(), got[1].tolist()):
            place = tuple(int(part) for part in row)
            if number not in found or _room(place) < _room(found[number]):
                found[number] = place
    return found


def _room(place: tuple) -> int:
    """Intention: the room a place takes, by the size of its parts."""
    return sum(part.bit_length() for part in place)


@_steady
def everything(home):
    """Intention (0600z): every point of the vault in memory at once - (numbers in rising order, each once; their
    cheapest places; the room each place takes) - or None when that would not fit the memory free now."""
    have = indexes(home)
    if not have or count(home) * (PLACE.itemsize + np.dtype(np.int64).itemsize) * len(PARTS) > free_bytes():
        return None
    parts = [_open(home, index) for index in have]
    numbers, places = _cheapest(np.concatenate([np.asarray(part[0]) for part in parts]),
                                np.concatenate([np.asarray(part[1]).astype(PLACE) for part in parts]))
    return numbers, places, sum(_bits(places[name]) for name in PARTS)


@_steady
def count(home) -> int:
    """Intention: how many points the vault holds, over all its parts."""
    return sum(_held(home, index) for index in indexes(home))


@_steady
def room(home) -> int:
    """Intention: the bytes the points take on disk."""
    return sum(path.stat().st_size for index in indexes(home) for path in _files(home, index) if path.is_file())


def _plain_nearest(numbers: np.ndarray, places: np.ndarray, values: np.ndarray) -> tuple:
    """Intention: nearest <= and >= neighbors in a plain mmap'd part, touching only the searched pages."""
    m, n = int(values.size), int(numbers.shape[0])
    b_num, a_num = np.zeros(m, dtype=np.int64), np.zeros(m, dtype=np.int64)
    b_plc, a_plc = np.zeros(m, dtype=PLACE), np.zeros(m, dtype=PLACE)
    b_ok, a_ok = np.zeros(m, dtype=bool), np.zeros(m, dtype=bool)
    if not n or not m:
        return b_num, b_plc, b_ok, a_num, a_plc, a_ok
    pos = np.searchsorted(numbers, values)
    has_a = pos < n
    if np.any(has_a):
        pa = pos[has_a]
        a_num[has_a] = np.asarray(numbers[pa], dtype=np.int64)
        a_plc[has_a] = np.asarray(places[pa]).astype(PLACE)
        a_ok[has_a] = True
    prev = np.where(has_a & (a_num == values), pos, pos - 1)
    has_b = prev >= 0
    if np.any(has_b):
        pb = prev[has_b]
        b_num[has_b] = np.asarray(numbers[pb], dtype=np.int64)
        b_plc[has_b] = np.asarray(places[pb]).astype(PLACE)
        b_ok[has_b] = True
    return b_num, b_plc, b_ok, a_num, a_plc, a_ok


@_steady
def nearest(home, values: np.ndarray) -> tuple:
    """Intention: for each number in `values`, the nearest numbers on either side (<= and >=) across all parts on
    disk, with their cheapest places and costs - reading only the compressed blocks touched, never the whole vault."""
    values = np.asarray(values, dtype=np.int64)
    m = int(values.size)
    b_num, a_num = np.zeros(m, dtype=np.int64), np.zeros(m, dtype=np.int64)
    b_plc, a_plc = np.zeros(m, dtype=PLACE), np.zeros(m, dtype=PLACE)
    b_cost, a_cost = np.full(m, np.iinfo(np.int64).max, dtype=np.int64), np.full(m, np.iinfo(np.int64).max, dtype=np.int64)
    b_ok, a_ok = np.zeros(m, dtype=bool), np.zeros(m, dtype=bool)
    if not m:
        return b_num, b_plc, b_cost, b_ok, a_num, a_plc, a_cost, a_ok
    for index in indexes(home):
        if _plain(home, index):
            bn, bp, bok, an, ap, aok = _plain_nearest(*_open(home, index), values)
        else:
            _ready(home, index)
            bn, bp, bok, an, ap, aok = _mended(lambda: small.nearest(home, index, values, PLACE), home, index)
        bc = np.where(bok, place_cost(bp), np.iinfo(np.int64).max)
        ac = np.where(aok, place_cost(ap), np.iinfo(np.int64).max)
        take_b = bok & (~b_ok | (bn > b_num) | ((bn == b_num) & (bc < b_cost)))
        if np.any(take_b):
            b_num[take_b], b_plc[take_b], b_cost[take_b], b_ok[take_b] = bn[take_b], bp[take_b], bc[take_b], True
        take_a = aok & (~a_ok | (an < a_num) | ((an == a_num) & (ac < a_cost)))
        if np.any(take_a):
            a_num[take_a], a_plc[take_a], a_cost[take_a], a_ok[take_a] = an[take_a], ap[take_a], ac[take_a], True
    return b_num, b_plc, b_cost, b_ok, a_num, a_plc, a_cost, a_ok


def _small_blocks(home, index: int):
    """Intention (3001): a small part's blocks as (numbers, places, cost); when its look-up reads broken part way,
    it is set aside and made again, and the stream goes on in the remade part past the last number already given."""
    last = None
    try:
        for ns, ps in small.iter_blocks(home, index, PLACE):
            if ns.size:
                last = int(ns[-1])
            yield ns, ps, place_cost(ps)
        return
    except small.BrokenLook:
        small.set_aside(home, index)
        remake(home, index)
    for ns, ps in small.iter_blocks(home, index, PLACE):
        keep = ns > last if last is not None else np.ones(ns.size, dtype=bool)
        if np.any(keep):
            yield ns[keep], ps[keep], place_cost(ps[keep])


def iter_blocks(home, chunk: int = 1 << 16):
    """Intention: stream (numbers, places, cost) one compressed block (or bounded slice) at a time across all
    parts on disk, so callers never need to unpack the whole vault into memory."""
    for index in indexes(home):
        try:
            if _plain(home, index):
                numbers, places = _open(home, index)
                for at in range(0, int(numbers.shape[0]), chunk):
                    ns = np.asarray(numbers[at:at + chunk], dtype=np.int64)
                    ps = np.asarray(places[at:at + chunk]).astype(PLACE)
                    yield ns, ps, place_cost(ps)
            else:
                _ready(home, index)
                yield from _small_blocks(home, index)
        except FileNotFoundError:  # fault: ok a digger joined this part away mid-stream; remaining parts still stream
            continue


@_steady
def mark(home) -> tuple:
    """Intention: what says the store has changed since it was last looked at - its parts and how many points."""
    return tuple(indexes(home)), count(home)
