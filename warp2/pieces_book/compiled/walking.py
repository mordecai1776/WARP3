# WARP3/warp2/pieces_book/compiled/walking.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/pieces_book/compiled/walking.py
#  Used by   : warp2/pieces_book/compiled/door.py.
#  Uses      : warp2/pieces_book/compiled/{keys,coding,learned,offer_read,named_ways,table}.py; numba; numpy.
#  Description:
#    ONE FIELD WALKED, AND RUNS OF FIELDS, COMPILED. The same steps as walk.py
#    (the ways walked best first until one has it, each answer at the guess
#    of its depth, how sure the way is and the last kind), then a named way
#    when none has it. A run goes on field after field until the end, or
#    until a step that stays in Python: on the writing side, choosing the
#    named way (named.choices asks the number mine and the vault); on the
#    reading side, making a field from the mine's or the vault's parts. It
#    then says where it stopped, and door.py does that step and goes on.
#    `book` holds the book's numbers in one array - the last two kinds (O1,
#    O2) beside the coder's - so a run can stop and go on.
#  User intention (Andrew, 2026-11-20 "do it all" - the pieces book compiled,
#    bit for bit).
# ============================================================================
"""Fields walked over the ways, writing or reading, in runs - walk.py and kept.py's loops as machine code."""
from __future__ import annotations

import numpy as np
from numba import njit, types
from numba.typed import List

from warp2.pieces_book.compiled import keys
from warp2.pieces_book.compiled.coding import ask3
from warp2.pieces_book.compiled.learned import learn, order_for, trust
from warp2.pieces_book.compiled.named_ways import named_field
from warp2.pieces_book.compiled.offer_read import NONE, look, offer, one_hash, push
from warp2.pieces_book.compiled.table import roomy

# Intention: walk.py's DEEP and STEPS - answers past six down share a setting; trust read in eighths.
DEEP, STEPS = 6, 8
# Intention: the book's last two kinds, kept after the coder's numbers in the same array.
O1, O2 = 5, 6
BOOK = 7
# Intention: what a run says when it stops.
ENDED, NAMED, MADE, GROW = 0, 1, 2, 3


@njit(cache=True)
def walk(writing, book, out, coded, guess, orders, ways_right, counts, v: int, row, read_at: int,
         kinds, backs, firsts, seconds, done, t1s, t2s, walked_ways, walked_right, turned, walk_order, trusts) -> tuple:
    """Intention: the ways walked best first until one has the field (walk.field) - (the way that had it or -1, its
    value, the first value offered, how many ways were walked)."""
    o1, o2 = book[O1], book[O2]
    ctx = keys.setting(o2, o1)
    stored = order_for(orders, ways_right, counts, o2, o1)
    order = walk_order[:stored.size]
    order[:] = stored
    walked = turned_n = asked = 0
    first, found, found_v = NONE, -1, 0
    for idx in range(order.size):
        w = order[idx]
        val = row[w] if writing else offer(w, kinds, backs, firsts, seconds, done, read_at, t1s, t2s)
        if val < 0:
            continue
        down = False
        for j in range(turned_n):
            if turned[j] == val:
                down = True
                break
        if down:
            walked_ways[walked], walked_right[walked] = w, 0
            walked += 1
            continue
        if first == NONE:
            first = val
        depth = min(asked, DEEP)
        sure = int(trust(ways_right, counts, ctx, w) * STEPS)
        k1, k2, k3 = keys.r1(depth), keys.r2(depth, sure), keys.r3(depth, sure, o1)
        bit = ask3(writing, book, out, coded, guess, k1, k2, k3, 1 if writing and val == v else 0)
        asked += 1
        walked_ways[walked], walked_right[walked] = w, bit
        walked += 1
        if bit:
            found, found_v = w, val
            break
        turned[turned_n] = val
        turned_n += 1
    learn(orders, ways_right, counts, o2, o1, walked_ways, walked_right, walked, trusts)
    return found, found_v, first, walked


@njit(cache=True)
def roomy_for_a_field(guess, counts, seen, ways: int, masks: int, named_most: int) -> bool:
    """Intention: whether every table keeps room for the most one field can add - each walked way's three guesser
    settings and its (setting, way) count, a named way's settings (named_most, door.named_most), each mask's
    setting."""
    return roomy(guess, 3 * (ways + 1) + named_most) and roomy(counts, ways + 1) and roomy(seen, masks)


@njit(cache=True)
def run_write(book, out, tails, guess, orders, ways_right, counts, seen, named_most: int, rows, fields, start: int,
              kinds_kept, walks, firsts_kept, walked_ways, walked_right, turned, walk_order, trusts) -> tuple:
    """Intention: fields written from `start` until the end, a field no way has (NAMED: door.py chooses its named
    way; the first value offered is in firsts_kept), or a field a table may not have room for (GROW) - (the place it
    stopped, why). A walked field's way and walk length go in kinds_kept and walks."""
    empty_u8 = np.zeros(0, dtype=np.uint8)
    empty_i = np.zeros(0, dtype=np.int64)
    ways = ways_right.shape[0]
    for i in range(start, fields.size):
        if not roomy_for_a_field(guess, counts, seen, ways, 0, named_most):
            return i, GROW
        found, _, first, walked = walk(True, book, out, empty_u8, guess, orders, ways_right, counts,
                                       fields[i], rows[:, i], i, empty_i, empty_i, empty_i, empty_i, empty_i,
                                       empty_i, empty_i, walked_ways, walked_right, turned, walk_order, trusts)
        walks[i] = walked
        if found < 0:
            firsts_kept[i] = first
            return i, NAMED
        kinds_kept[i] = found
        book[O2], book[O1] = book[O1], found
    return fields.size, ENDED


@njit(cache=True)
def write_named(book, out, tails, guess, sizes_last, asked, made_parts, i: int, v: int, first: int, kind: int,
                parts, kinds_kept) -> None:
    """Intention: field i written by the named way door.py chose (named.named_field, writing side)."""
    empty_u8 = np.zeros(0, dtype=np.uint8)
    empty_i = np.zeros(0, dtype=np.int64)
    made = np.zeros(max(parts.size, 1), dtype=np.int64)
    _, got = named_field(True, book, out, empty_u8, tails, empty_u8, guess, sizes_last, asked, made_parts,
                         book[O1], first, kind, parts, v, empty_i, i, made)
    kinds_kept[i] = got
    book[O2], book[O1] = book[O1], got


@njit(cache=True)
def run_read(book, coded, bits, guess, orders, ways_right, counts, named_most: int, sizes_last, asked, made_parts,
             kinds, backs, firsts, seconds, done, hashes, start: int, offsets, starts, sizes, tops, seen,
             mkeys, valid, t1s, t2s, made, walked_ways, walked_right, turned, walk_order, trusts) -> tuple:
    """Intention: fields read from `start` until the end, a field made by the mine or the vault (MADE: its parts are
    in `made`), or a field a table may not have room for (GROW) - (where it stopped, why, the way). Each field read
    is put in `done` with its number in `hashes`, and every mask's last two places moved on (kept.read_file)."""
    out = List.empty_list(types.int64)
    tails = List.empty_list(types.int64)
    empty_i = np.zeros(0, dtype=np.int64)
    ways = ways_right.shape[0]
    for t in range(start, done.size):
        if not roomy_for_a_field(guess, counts, seen, ways, starts.size, named_most):
            return t, GROW, 0
        look(hashes, t, offsets, starts, sizes, tops, seen, mkeys, valid, t1s, t2s)
        found, val, first, _ = walk(False, book, out, coded, guess, orders, ways_right, counts, 0, empty_i,
                                    t, kinds, backs, firsts, seconds, done, t1s, t2s, walked_ways, walked_right,
                                    turned, walk_order, trusts)
        if found >= 0:
            v, kind = val, found
        else:
            v, kind = named_field(False, book, out, coded, tails, bits, guess, sizes_last, asked, made_parts,
                                  book[O1], first, 0, empty_i, 0, done, t, made)
            if made_parts[-kind]:
                return t, MADE, kind
        finish_read(book, done, hashes, t, v, kind, seen, mkeys, valid, t1s)
    return done.size, ENDED, 0


@njit(cache=True)
def finish_read(book, done, hashes, t: int, v: int, kind: int, seen, mkeys, valid, t1s) -> None:
    """Intention: field t is v, kept by `kind` - put in place, given its number, every mask moved on."""
    done[t] = v
    hashes[t] = one_hash(v)
    push(t, seen, mkeys, valid, t1s)
    book[O2], book[O1] = book[O1], kind
