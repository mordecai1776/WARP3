# WARP3/warp2/vault/mined/small.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/vault/mined/small.py
#  Used by   : warp2/vault/mined/points.py; tests/.
#  Uses      : warp2/vault/mined/rule.py (paying - a run made again); warp2/corpus/varint.py (pack, unpack);
#              warp2/corpus/kinds/framing.py (joined, apart); numpy; (stdlib) math, os, pathlib, time.
#  Description:
#    ONE PART OF THE VAULT'S POINTS, KEPT SMALL. Three files for part N.
#    runs-N.bin IS THE RECORD: every run (permutation, seed digits, starter)
#    that has a point in the part, once, with the rows it holds - enough to
#    make every number of the part again by the rule. look-N.bin and
#    blocks-N.bin are the look-up, made from the points and able to be made
#    again from the record alone (`remake`; a part whose look-up is missing
#    is remade when it is next wanted): the points in rising order of number
#    in blocks (a block is about the root of the part's count), each block
#    the steps from one number to the next, then which run, row and box of
#    each, every number written only as long as it is; look-N.bin says how
#    many points, the block length, each block's first number and its bytes.
#    A number is found by halving the first numbers and reading one block.
#    3001 - a look-up is checked as it is read: each block must hold just the
#    points the look-up says (a blocks file found all zeros on the PC after
#    2026-12-14 broke every read of its part). A block that does not raises
#    BrokenLook; `set_aside` moves that look-up into broken/ (never deleted)
#    so the part is made again from its record. Files are flushed to the disk
#    before they are moved into place, so a crash cannot leave one zeroed.
#  User intention (Andrew, 2026-11-20 05:38): "Look for ways to keep the vault small and still
#    hold where numbers are in the generation". (05:45): "Let's do 5 and 2" -
#    only the runs that pay written down as the record, and the look-up with
#    each run written once. BUILD_LOG 0600z.
# ============================================================================
"""A part of the vault's points: the runs that pay as the record, and a small look-up made from them."""
from __future__ import annotations

import math
import os
import time
from pathlib import Path

import numpy as np

from warp2.corpus.kinds.framing import apart, joined
from warp2.corpus.varint import pack, unpack
from warp2.vault.mined import rule

RUNS, LOOK, BLOCKS, NEW = "runs-%06d.bin", "look-%06d.bin", "blocks-%06d.bin", ".new"
# Intention: what a block holds for each of its points, in this order.
PER_POINT = ("step", "run", "row", "box")
# Intention: what the record holds for each run: where it is in the mine, and the first and one past the last row it has a point at.
RUN = ("setting", "digits", "starter", "from_row", "to_row")
# Intention: the folder, beside the parts, that a broken look-up is moved into so it is kept, not deleted.
BROKEN = "broken"


class BrokenLook(ValueError):
    """Intention: a part's look-up that does not hold what it says - the part can be made again from its record."""


def _put(path: Path, raw: bytes) -> None:
    """Intention: a file written whole under a new name, then moved into place."""
    with open(str(path) + NEW, "wb") as out:
        out.write(raw)
        out.flush()
        os.fsync(out.fileno())  # Intention (3001): the bytes are on the disk before the name points at them
    os.replace(str(path) + NEW, path)


def _runs_of(places: np.ndarray) -> tuple:
    """Intention: (the part's runs, each once, with the rows they hold; which run each point is of)."""
    keys = np.stack([places[name].astype(np.int64) for name in RUN[:3]], axis=1)
    runs, which = np.unique(keys, axis=0, return_inverse=True)
    which = which.reshape(-1)
    rows = places["row"].astype(np.int64)
    first, last = np.full(len(runs), np.iinfo(np.int64).max), np.zeros(len(runs), dtype=np.int64)
    np.minimum.at(first, which, rows)
    np.maximum.at(last, which, rows + 1)
    return np.column_stack((runs, first, last)), which


def _look(folder: Path, index: int, numbers: np.ndarray, places: np.ndarray, which: np.ndarray) -> None:
    """Intention: the look-up of a part written from its points (in rising order of number)."""
    count = int(numbers.size)
    length = max(math.isqrt(count), 1)
    blocks, firsts = [], []
    for at in range(0, count, length):
        cut = slice(at, at + length)
        steps = np.diff(numbers[cut], prepend=numbers[at])
        blocks.append(pack(np.concatenate((steps, which[cut], places["row"][cut].astype(np.int64), places["box"][cut].astype(np.int64)))))
        firsts.append(int(numbers[at]))
    _put(folder / (BLOCKS % index), b"".join(blocks))
    _put(folder / (LOOK % index), joined([pack([count, length]), pack(firsts), pack([len(block) for block in blocks])]))


def write(folder, index: int, numbers: np.ndarray, places: np.ndarray) -> None:
    """Intention: one part written - its look-up first, its record last, since a part counts as there when its
    record is."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    runs, which = _runs_of(places)
    _look(folder, index, numbers, places, which)
    _put(folder / (RUNS % index), joined([pack(runs[:, k]) for k in range(len(RUN))]))


def runs(folder, index: int) -> np.ndarray:
    """Intention: a part's record - its runs, a row each."""
    columns = [unpack(piece) for piece in apart((Path(folder) / (RUNS % index)).read_bytes())]
    return np.column_stack(columns) if columns and columns[0].size else np.zeros((0, len(RUN)), dtype=np.int64)


def made_again(table: np.ndarray, place_type: np.dtype) -> tuple:
    """Intention: every paying number of these runs, made again by the rule over the rows the record says -
    (numbers, places), in no order and with numbers that more than one run makes more than once."""
    numbers, places = [], []
    for setting, digits, starter, first, last in table.tolist():
        for number, place in rule.paying(setting, digits, starter, (first, last)):
            numbers.append(number)
            places.append(place)
    return np.array(numbers, dtype=np.int64), np.array(places, dtype=place_type)


def _head(folder: Path, index: int) -> tuple:
    """Intention: a part's look-up as (how many points, block length, each block's first number, where each block
    begins in the blocks file - with the end of the last)."""
    head, firsts, sizes = apart((folder / (LOOK % index)).read_bytes())
    count, length = unpack(head).tolist()
    return count, length, unpack(firsts), np.concatenate(([0], np.cumsum(unpack(sizes))))


def has_look(folder, index: int) -> bool:
    """Intention: whether a part's look-up is on disk (it can be made again from the record when it is not)."""
    return (Path(folder) / (LOOK % index)).is_file() and (Path(folder) / (BLOCKS % index)).is_file()


def held(folder, index: int) -> int:
    """Intention: how many points a part holds."""
    return _head(Path(folder), index)[0]


def set_aside(folder, index: int) -> list:
    """Intention (3001): a broken look-up moved into broken/ under a stamped name (kept, never deleted), so the part
    has no look-up and is made again from its record when next wanted; the paths it went to."""
    folder = Path(folder)
    aside = folder / BROKEN
    aside.mkdir(parents=True, exist_ok=True)
    stamp, went = time.strftime("%Y%m%d-%H%M%S"), []
    for name in (LOOK, BLOCKS):
        path = folder / (name % index)
        if path.is_file():
            to = aside / f"{path.name}.{stamp}"
            os.replace(path, to)
            went.append(to)
    return went


def _points(count: int, length: int, k: int) -> int:
    """Intention (3001): how many points block k of a part holds, from its look-up."""
    return max(min(length, count - k * length), 0)


def _block(raw: bytes, first: int, table: np.ndarray, place_type: np.dtype, points: int) -> tuple:
    """Intention: one block's points from its bytes - (numbers, places); BrokenLook when the bytes do not hold the
    points the look-up says, or name a run the record does not have."""
    got = unpack(raw)
    if got.size != len(PER_POINT) * points:
        raise BrokenLook(f"a block holds {got.size} numbers, not {len(PER_POINT)} for each of {points} points")
    steps, which, rows, boxes = got.reshape(len(PER_POINT), -1)
    if which.size and (which.min() < 0 or which.max() >= len(table)):
        raise BrokenLook(f"a block names run {int(which.max())} of a record of {len(table)}")
    places = np.zeros(steps.size, dtype=place_type)
    for at, name in enumerate(RUN[:3]):
        places[name] = table[which, at]
    places["row"], places["box"] = rows, boxes
    return first + np.cumsum(steps), places


def load(folder, index: int, place_type: np.dtype) -> tuple:
    """Intention: a whole part read into memory - (numbers in rising order, their places)."""
    folder = Path(folder)
    count, length, firsts, begins = _head(folder, index)
    table, raw = runs(folder, index), (folder / (BLOCKS % index)).read_bytes()
    got = [_block(raw[begins[k]:begins[k + 1]], int(firsts[k]), table, place_type, _points(count, length, k)) for k in range(firsts.size)]
    return np.concatenate([g[0] for g in got]), np.concatenate([g[1] for g in got])


def find(folder, index: int, values: np.ndarray, place_type: np.dtype) -> tuple:
    """Intention: of these numbers (in rising order), the ones the part holds and their places - only the blocks
    a number could be in are read."""
    folder = Path(folder)
    count, length, firsts, begins = _head(folder, index)
    at = np.searchsorted(firsts, values, side="right") - 1
    table, numbers, places = runs(folder, index), [], []
    with open(folder / (BLOCKS % index), "rb") as blocks:
        for k in np.unique(at[at >= 0]).tolist():
            blocks.seek(int(begins[k]))
            held_numbers, held_places = _block(blocks.read(int(begins[k + 1] - begins[k])), int(firsts[k]), table, place_type,
                                               _points(count, length, k))
            hit = np.isin(held_numbers, values[at == k])
            numbers.append(held_numbers[hit])
            places.append(held_places[hit])
    if not numbers:
        return np.zeros(0, dtype=np.int64), np.zeros(0, dtype=place_type)
    return np.concatenate(numbers), np.concatenate(places)


def nearest(folder, index: int, values: np.ndarray, place_type: np.dtype) -> tuple:
    """Intention: for each number in `values`, the nearest numbers on either side (<= and >=) that this part holds
    with their places - reading only the blocks each value could touch, never the whole part."""
    folder = Path(folder)
    count, length, firsts, begins = _head(folder, index)
    m = int(values.size)
    b_num, a_num = np.zeros(m, dtype=np.int64), np.zeros(m, dtype=np.int64)
    b_plc, a_plc = np.zeros(m, dtype=place_type), np.zeros(m, dtype=place_type)
    b_ok, a_ok = np.zeros(m, dtype=bool), np.zeros(m, dtype=bool)
    if not count or not m:
        return b_num, b_plc, b_ok, a_num, a_plc, a_ok
    at = np.searchsorted(firsts, values, side="right") - 1
    table = runs(folder, index)
    need_first: dict = {}
    cache: dict = {}
    with open(folder / (BLOCKS % index), "rb") as blocks:
        def _read(k: int) -> tuple:
            """Intention: read block k once from disk."""
            if k not in cache:
                blocks.seek(int(begins[k]))
                cache[k] = _block(blocks.read(int(begins[k + 1] - begins[k])), int(firsts[k]), table, place_type,
                                  _points(count, length, k))
            return cache[k]

        if np.any(at < 0):
            need_first[0] = np.flatnonzero(at < 0).tolist()
        for k in np.unique(at[at >= 0]).tolist():
            idx = np.flatnonzero(at == k)
            hn, hp = _read(k)
            pos = np.searchsorted(hn, values[idx])
            has_a = pos < hn.size
            if np.any(has_a):
                ia, pa = idx[has_a], pos[has_a]
                a_num[ia], a_plc[ia], a_ok[ia] = hn[pa], hp[pa], True
                eq = hn[pa] == values[ia]
                if np.any(eq):
                    b_num[ia[eq]], b_plc[ia[eq]], b_ok[ia[eq]] = hn[pa[eq]], hp[pa[eq]], True
            prev = np.where(has_a & (hn[np.minimum(pos, hn.size - 1)] == values[idx]), pos, pos - 1)
            has_b = prev >= 0
            if np.any(has_b):
                ib, pb = idx[has_b], prev[has_b]
                b_num[ib], b_plc[ib], b_ok[ib] = hn[pb], hp[pb], True
            past = ~has_a
            if np.any(past) and k + 1 < firsts.size:
                need_first.setdefault(k + 1, []).extend(idx[past].tolist())
        for k, idxs in need_first.items():
            hn, hp = _read(k)
            ii = np.asarray(idxs, dtype=np.int64)
            a_num[ii], a_plc[ii], a_ok[ii] = hn[0], hp[0], True
    return b_num, b_plc, b_ok, a_num, a_plc, a_ok


def iter_blocks(folder, index: int, place_type: np.dtype):
    """Intention: stream one compressed block of a part at a time - (numbers, places) - so only one block is
    unpacked into memory at once."""
    folder = Path(folder)
    count, length, firsts, begins = _head(folder, index)
    if not count:
        return
    table = runs(folder, index)
    with open(folder / (BLOCKS % index), "rb") as blocks:
        for k in range(firsts.size):
            blocks.seek(int(begins[k]))
            yield _block(blocks.read(int(begins[k + 1] - begins[k])), int(firsts[k]), table, place_type, _points(count, length, k))
