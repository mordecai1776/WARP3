# WARP3/warp2/pieces_book/vault_way.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/pieces_book/vault_way.py
#  Used by   : warp2/pieces_book/{named,kept,parts,warp_turn}.py; tests/.
#  Uses      : warp2/vault/mined/{points,rule,shifts,yields}.py; numpy; (stdlib) math.
#  Description:
#    A FIELD KEPT AS A PLACE IN THE VAULT'S MINE. The writer's side: `use`
#    says which vault this process keeps files against; `look` takes a file's
#    fields before it is walked and asks the vault for all of them at once
#    (each number is asked once - again only after the vault has grown);
#    `where`, `near`, `part`, `shift_part` and `join` say the cheapest way
#    found, or None. Only the writer reads the vault; the reader regenerates
#    every number by formula with no vault at hand.
#    OUT-OF-CORE / ON-DEMAND: `near`, `part`, `shift_part` and `join` never
#    require the whole vault or a giant substring table to fit in memory.
#    When the vault does not fit free RAM, `_nearest` queries only the
#    compressed blocks touched on disk (`points.nearest`), and `_pieces`
#    streams one compressed block at a time (`points.iter_blocks`), checking
#    only the digit lengths actually needed by the queried fields.
#    ALL REVERSIBLE SHIFTS & MULTI-PART JOINS: `_pieces` inverts every
#    reversible shift in `shifts.py` (`SAME`, `TURN`, `BACK`, `UP`, `TIMES`,
#    `FROM_TEN`) plus a one-digit adjustment on the queried fields, and also
#    checks two-part decimal joins (`left * 10**pad + right`) against the
#    same on-demand sub-part matches. Winning hits feed back into `yields.py`
#    so the mining frontier prioritizes high-value permutations.
#  User intention (Andrew, 2026-11-18 02:18): when a needed piece meets a
#    mined point it becomes a special case in the book. (2026-11-20 03:35):
#    "It should be using the vault as storage for the mine". (05:45): "all
#    ways a number can be created to include the adjustments and shifts that
#    can be done". (14:25): "It should be able to use any smaller part of any
#    number created to build parts of the data and that is after alterations
#    and shifts as well". (15:20): "a compression system that continualy
#    improves by the mapping of a mathmatical space", keeping only what is
#    needed out of storage as needed.
# ============================================================================
"""A field kept by its place in the vault's mine - exact, near, shifted sub-part, or two-part join."""
from __future__ import annotations

import math

import numpy as np

from warp2.vault.mined import points, shifts, yields
from warp2.vault.mined.rule import made  # the reader's side, used by named.py and to check exact hits
from warp2.pieces_book.timing import phase

# Intention: the vault in use, what it was when last asked, and optional in-memory cache when small enough.
_now: dict = {"home": None, "mark": None, "all": None}
_asked: set = set()
_found: dict = {}
_near: dict = {}
_part: dict = {}
_shift_part: dict = {}
_join: dict = {}
# Intention (BUILD_LOG 3003): vault hits dropped because the rule did not make their number again, by way.
_dropped: dict = {"exact": 0}
# Intention (BUILD_LOG 3052): while one file's parts are walked, the vault's growth does not make every part ask again.
_hold: dict = {"on": False}
# Intention: extra fields added to a place by each vault way.
NEAR_EXTRA = 4  # fault: ok shift kind, shift distance, before adjustment, after adjustment
PART_EXTRA = 4  # fault: ok digits off end, digits taken, backwards or not, after adjustment
SHIFT_PART_EXTRA = 5  # fault: ok digits off end, digits taken, shift kind, shift distance, after adjustment
JOIN_EXTRA = 3  # fault: ok packed spec for each of two parts, plus right-side digit pad
SPEC_SPAN = 20  # fault: ok max taken digits (<= 18) fits cleanly under 20
TEN = 10
AFTER = tuple(range(-(TEN - 1), TEN))
PLACE_PARTS = len(points.PARTS)
# Intention: minimum digits for a half in a two-part join (shorter halves cannot beat raw bit length).
MIN_JOIN_DIGITS = 4  # fault: ok 4 digits (~13 bits) is the floor below which a vault place cannot save bits
# Intention: minimum bit length a field must exceed before any 9-part vault way can possibly beat raw bits.
MIN_VAULT_WAY_BITS = PLACE_PARTS + NEAR_EXTRA + 3  # fault: ok 9 parts + at least 3 place bits = 12 bits floor


def use(home) -> None:
    """Intention: the vault this process keeps files against from here on (None: none)."""
    if home != _now["home"]:
        _now.update(home=home, mark=None, all=None)
        _asked.clear()
        _found.clear()
        _near.clear()
        _part.clear()
        _shift_part.clear()
        _join.clear()


def zig(k: int) -> int:
    """Intention: an adjustment either way as one whole number not below nought."""
    return 2 * abs(k) + (k < 0)


def unzig(z: int) -> int:
    """Intention: the adjustment a zig number stands for."""
    return -(z // 2) if z % 2 else z // 2


def made_near(setting: int, digits: int, starter: int, row: int, read: int, kind: int, far: int, before: int, after: int) -> int:
    """Intention: the reader's side - the number at the place, adjusted, shifted, adjusted again."""
    return shifts.shifted(kind, far, made(setting, digits, starter, row, read) + unzig(before)) + unzig(after)


def made_part(setting: int, digits: int, starter: int, row: int, read: int, off: int, taken: int, back: int, after: int) -> int:
    """Intention: the reader's side - `taken` digits of the number at the place, with `off` digits left off its
    end; backwards when asked; then the adjustment."""
    piece = made(setting, digits, starter, row, read) // TEN ** off % TEN ** taken
    return (int(str(piece)[::-1]) if back else piece) + unzig(after)


def made_shift_part(setting: int, digits: int, starter: int, row: int, read: int,
                    off: int, taken: int, kind: int, far: int, after: int) -> int:
    """Intention: the reader's side - `taken` digits of the number at the place (with `off` left off its end),
    then any reversible shift from shifts.py, then the adjustment."""
    piece = made(setting, digits, starter, row, read) // TEN ** off % TEN ** taken
    return shifts.shifted(kind, far, piece) + unzig(after)


def pack_spec(off: int, taken: int, back: int) -> int:
    """Intention: pack (off, taken, back) into one compact integer for VAULT_JOIN."""
    return ((off * SPEC_SPAN + taken) << 1) | int(bool(back))


def unpack_spec(spec: int) -> tuple:
    """Intention: unpack (off, taken, back) from a VAULT_JOIN spec integer."""
    back = spec & 1
    rest = spec >> 1
    return rest // SPEC_SPAN, rest % SPEC_SPAN, back


def made_join(sa: int, da: int, sta: int, ra: int, rda: int, spec_a: int,
              sb: int, db: int, stb: int, rb: int, rdb: int, spec_b: int, pad: int) -> int:
    """Intention: the reader's side - two sub-parts from the vault joined as `left * 10**pad + right`."""
    off_a, taken_a, back_a = unpack_spec(spec_a)
    pa = made(sa, da, sta, ra, rda) // TEN ** off_a % TEN ** taken_a
    if back_a:
        pa = int(str(pa)[::-1])
    off_b, taken_b, back_b = unpack_spec(spec_b)
    pb = made(sb, db, stb, rb, rdb) // TEN ** off_b % TEN ** taken_b
    if back_b:
        pb = int(str(pb)[::-1])
    return pa * TEN ** pad + pb


def room_of(parts: tuple) -> int:
    """Intention: the room a way of several parts takes - the size of each part, and a bit for each to say its
    size (a way of many parts is not chosen for a gain that saying its parts would eat)."""
    return sum(part.bit_length() for part in parts) + len(parts)


def _bits(values: np.ndarray) -> np.ndarray:
    """Intention: exact bit length of each whole number (delegates to points._bits, no float64 rounding)."""
    return points._bits(values)


def _nearest(values: np.ndarray) -> None:
    """Intention: for each field in `values`, the cheapest way to make it from a vault number via shift and
    adjustments - using in-memory `all` when present, or a single batched out-of-core `points.nearest` call when
    the vault exceeds RAM."""
    in_mem = _now["all"]
    best = _bits(values).astype(np.int64)
    best_plc = np.zeros((values.size, PLACE_PARTS), dtype=np.int64)
    how = np.zeros((values.size, 4), dtype=np.int64)  # fault: ok shift kind, shift distance, before, after
    took = np.zeros(values.size, dtype=bool)
    overhead = PLACE_PARTS + NEAR_EXTRA
    queries = []
    for kind, far in shifts.every():
        for after in AFTER:
            wanted = values - after
            traced, ok = shifts.undone(kind, far, np.where(wanted > 0, wanted, 1))
            ok &= wanted > 0
            if np.any(ok):
                idx = np.flatnonzero(ok)
                queries.append((kind, far, after, idx, traced[idx]))
    if not queries:
        return
    ooc = None
    if in_mem is None:
        uniq = np.unique(np.concatenate([q[4] for q in queries]))
        ooc = (uniq,) + points.nearest(_now["home"], uniq)
    for kind, far, after, idx, t_ok in queries:
        kf_bits = int(kind).bit_length() + int(far).bit_length()
        a_bits = zig(after).bit_length()
        if in_mem is not None:
            numbers, places, cost = in_mem
            above = np.searchsorted(numbers, t_ok)
            sides = [
                (numbers[p], places[p], cost[p], np.ones(idx.size, dtype=bool))
                for p in (np.clip(above - 1, 0, numbers.size - 1), np.clip(above, 0, numbers.size - 1))
            ]
        else:
            uniq, bn, bp, bc, bok, an, ap, ac, aok = ooc
            pos = np.searchsorted(uniq, t_ok)
            sides = [(bn[pos], bp[pos], bc[pos], bok[pos]), (an[pos], ap[pos], ac[pos], aok[pos])]
        for base_num, base_plc, base_cost, side_ok in sides:
            before = t_ok - base_num
            room = base_cost + kf_bits + _bits(2 * np.abs(before) + (before < 0)) + a_bits + overhead
            better = side_ok & (room < best[idx]) & ~((kind == shifts.SAME) & (before == 0) & (after == 0))
            if not np.any(better):
                continue
            wi = idx[better]
            best[wi] = room[better]
            for col, name in enumerate(points.PARTS):
                best_plc[wi, col] = base_plc[name][better]
            how[wi, 0], how[wi, 1], how[wi, 2], how[wi, 3] = kind, far, before[better], after
            took[wi] = True
    for v, plc, (kind, far, before, after) in zip(values[took].tolist(), best_plc[took].tolist(), how[took].tolist()):
        parts = tuple(int(x) for x in plc) + (int(kind), int(far), zig(int(before)), zig(int(after)))
        if made_near(*parts) == v and room_of(parts) < v.bit_length():
            _near[v] = parts


def _stream_sources():
    """Intention: yield (numbers, places, cost) either from the in-memory vault or one compressed block at a time
    from disk so sub-part search never shuts off when the vault exceeds free RAM."""
    if _now["all"] is not None:
        yield _now["all"]
    else:
        yield from points.iter_blocks(_now["home"])


def _cheapest_first(scratch: np.ndarray, si: np.ndarray, cs: np.ndarray, src: np.ndarray) -> np.ndarray:
    """Intention (BUILD_LOG 2855): among candidate hits (sought index `si`, cost `cs`, vault row `src`) give, for
    each hit, the key of the cheapest candidate for its sought value - the lowest row on a tie, as the old
    one-at-a-time loop did - in one numpy pass, not one Python step per hit (that loop was half of each 2-minute
    sweep). Key: cost in the high bits, row in the low 32. `scratch` (one slot per sought value, all at the int64 top)
    is borrowed and left as it was found, so a streamed vault of thousands of blocks never re-fills it."""
    np.minimum.at(scratch, si, (cs.astype(np.int64) << 32) | src.astype(np.int64))
    key = scratch[si]
    scratch[si] = np.iinfo(np.int64).max
    return key


def _find_subparts(sought: np.ndarray) -> dict:
    """Intention: on-demand lookup of `sought` (sorted unique positive int64 values) as runs of digits inside vault
    numbers - indexing only the digit lengths present in `sought`, streaming one block at a time when needed, never
    materializing an all-substrings table in RAM. Returns `{value: (cost_of_part, place_tuple, off, taken)}`.
    The best so far is kept in arrays beside `sought` (BUILD_LOG 2855), so each batch of hits is weighed whole."""
    if not sought.size:
        return {}
    sought_lens = np.unique(shifts._digits(sought)).tolist()
    needed_lens = [int(d) for d in sought_lens if 1 <= d <= shifts.DIGITS]
    if not needed_lens:
        return {}
    none = np.iinfo(np.int64).max
    best_c = np.full(sought.size, none, dtype=np.int64)
    best_plc = np.zeros((sought.size, len(points.PARTS)), dtype=np.uint64)  # every place part is unsigned, up to u8
    best_off = np.zeros(sought.size, dtype=np.int64)
    best_taken = np.zeros(sought.size, dtype=np.int64)
    scratch = np.full(sought.size, none, dtype=np.int64)
    for numbers, places, cost in _stream_sources():
        if not numbers.size:
            continue
        cost = np.asarray(cost).astype(np.int64, copy=False)
        have = shifts._digits(numbers)
        max_have = int(have.max())
        # Intention: rows longest first, so the rows long enough for a run are a slice (a view), not a gather.
        rows = np.argsort(-have, kind="stable")
        long_first = numbers[rows]
        fall = -have[rows]
        for taken in needed_lens:
            if taken > max_have:
                continue
            pow_t = TEN ** taken
            min_full = TEN ** (taken - 1)
            for off in range(0, max_have - taken + 1):
                n = int(np.searchsorted(fall, -(off + taken), side="right"))
                if not n:
                    break
                ok = rows[:n]
                piece = long_first[:n] // (TEN ** off) % pow_t
                full = piece >= min_full
                if not np.any(full):
                    continue
                pf, okf = piece[full], ok[full]
                pos = np.searchsorted(sought, pf)
                in_rng = pos < sought.size
                if not np.any(in_rng):
                    continue
                pi, oi, pfi = pos[in_rng], okf[in_rng], pf[in_rng]
                hit = sought[pi] == pfi
                if not np.any(hit):
                    continue
                extra_bits = int(off).bit_length() + int(taken).bit_length()
                si, src = pi[hit], oi[hit]
                cs = cost[src] + extra_bits
                key = _cheapest_first(scratch, si, cs, src)
                cs, src = key >> 32, key & 0xFFFFFFFF  # a sought value hit twice gets the same pick twice
                better = cs < best_c[si]
                if not np.any(better):
                    continue
                si, src = si[better], src[better]
                best_c[si] = cs[better]
                for k, name in enumerate(points.PARTS):
                    best_plc[si, k] = np.asarray(places[name])[src].astype(np.uint64)
                best_off[si] = off
                best_taken[si] = taken
    got = np.flatnonzero(best_c != none)
    return {
        int(sought[i]): (int(best_c[i]), tuple(int(x) for x in best_plc[i]), int(best_off[i]), int(best_taken[i]))
        for i in got.tolist()
    }


def _pieces(values: np.ndarray) -> None:
    """Intention: find the cheapest sub-part (any reversible shift + adjustment) and/or two-part join for each field
    in `values`, using a single on-demand pass over only the needed digit lengths."""
    if not values.size:
        return
    # 1. Gather all candidate sub-part values needed by shifts (for VAULT_PART / VAULT_SHIFT_PART) and splits (for VAULT_JOIN).
    want_set: set = set()
    shift_queries = []
    min_part_val = TEN ** (MIN_JOIN_DIGITS - 1)
    for kind, far in shifts.every():
        for after in AFTER:
            wanted = values - after
            sought, ok = shifts.undone(kind, far, np.where(wanted > 0, wanted, 1))
            ok &= (wanted > 0) & (sought >= min_part_val)
            if np.any(ok):
                idx = np.flatnonzero(ok)
                sv = sought[idx]
                want_set.update(sv.tolist())
                shift_queries.append((kind, far, after, idx, sv))
    split_queries = []
    for i, v in enumerate(values.tolist()):
        text = str(v)
        n_dig = len(text)
        if n_dig >= 2 * MIN_JOIN_DIGITS:
            for pad in range(MIN_JOIN_DIGITS, n_dig - MIN_JOIN_DIGITS + 1):
                left, right = v // (TEN ** pad), v % (TEN ** pad)
                if left > 0 and right > 0 and len(str(right)) >= MIN_JOIN_DIGITS:
                    want_set.add(left)
                    want_set.add(right)
                    l_back = int(str(left)[::-1]) if left % TEN else 0
                    r_back = int(str(right)[::-1]) if right % TEN else 0
                    if l_back:
                        want_set.add(l_back)
                    if r_back:
                        want_set.add(r_back)
                    split_queries.append((i, v, pad, left, right, l_back, r_back))
    if not want_set:
        return
    # Intention (BUILD_LOG 2630): each sweep of the vault for sub-parts leaves its size and time in the turn's receipt.
    sweep = {"values": int(values.size), "sought": len(want_set), "streamed": _now["all"] is None, "hits": None}
    with phase("vault_subparts", sweep):
        hits = _find_subparts(np.array(sorted(want_set), dtype=np.int64))
        sweep["hits"] = len(hits)
    if not hits:
        return
    # 2. Evaluate single sub-parts (VAULT_PART for SAME/BACK; VAULT_SHIFT_PART for TURN/UP/TIMES/FROM_TEN).
    best_part: dict = {}
    best_shift: dict = {}
    for kind, far, after, idx, sv in shift_queries:
        za = zig(after)
        for vi, s in zip(idx.tolist(), sv.tolist()):
            got = hits.get(s)
            if got is None:
                continue
            _, plc, off, taken = got
            v = int(values[vi])
            if kind in (shifts.SAME, shifts.BACK):
                parts = plc + (off, taken, 1 if kind == shifts.BACK else 0, za)
                r = room_of(parts)
                if r < v.bit_length() and (v not in best_part or r < best_part[v][0]) and made_part(*parts) == v:
                    best_part[v] = (r, parts)
            else:
                parts = plc + (off, taken, kind, far, za)
                r = room_of(parts)
                if r < v.bit_length() and (v not in best_shift or r < best_shift[v][0]) and made_shift_part(*parts) == v:
                    best_shift[v] = (r, parts)
    for v, (_, parts) in best_part.items():
        _part[v] = parts
    for v, (_, parts) in best_shift.items():
        _shift_part[v] = parts
    # 3. Evaluate two-part joins (VAULT_JOIN).
    best_join: dict = {}
    for _, v, pad, left, right, l_back, r_back in split_queries:
        l_opts = [(0, hits[left])] if left in hits else []
        if l_back and l_back in hits:
            l_opts.append((1, hits[l_back]))
        if not l_opts:
            continue
        r_opts = [(0, hits[right])] if right in hits else []
        if r_back and r_back in hits:
            r_opts.append((1, hits[r_back]))
        if not r_opts:
            continue
        for ba, (_, pa, oa, ta) in l_opts:
            for bb, (_, pb, ob, tb) in r_opts:
                parts = pa + (pack_spec(oa, ta, ba),) + pb + (pack_spec(ob, tb, bb), pad)
                r = room_of(parts)
                if r < v.bit_length() and (v not in best_join or r < best_join[v][0]) and made_join(*parts) == v:
                    best_join[v] = (r, parts)
    for v, (_, parts) in best_join.items():
        _join[v] = parts


def _record_yields(new_vals: list) -> None:
    """Intention: feed winning vault hits and bits saved back to `yields.py` so mining focuses on high-value settings."""
    by_setting: dict = {}
    for v in new_vals:
        raw_bits = v.bit_length()
        cands = []
        if v in _found:
            plc = _found[v]
            cands.append((sum(int(x).bit_length() for x in plc), (plc[0],)))
        if v in _near:
            p = _near[v]
            cands.append((room_of(p), (p[0],)))
        if v in _part:
            p = _part[v]
            cands.append((room_of(p), (p[0],)))
        if v in _shift_part:
            p = _shift_part[v]
            cands.append((room_of(p), (p[0],)))
        if v in _join:
            p = _join[v]
            cands.append((room_of(p), (p[0], p[PLACE_PARTS + 1])))
        if not cands:
            continue
        cost, settings = min(cands, key=lambda x: x[0])
        saved = max(raw_bits - cost, 0)
        if saved <= 0:
            continue
        share = max(saved // len(settings), 1)
        for s in settings:
            prev_h, prev_s = by_setting.get(s, (0, 0))
            by_setting[s] = (prev_h + 1, prev_s + share)
    if by_setting:
        try:
            yields.record_hits(_now["home"], by_setting)
        except OSError:  # fault: ok a busy or read-only vault never stops compression
            pass


def _made_again(got: dict) -> dict:
    """Intention (BUILD_LOG 3003): an exact hit is kept only when the rule makes its number again at its place, as
    the near, part, shift and join ways already check - a broken vault look-up that hands back a wrong place must
    not become a file's form. Hits dropped are counted in `_dropped` for the health face."""
    kept: dict = {}
    for v, place in got.items():
        try:
            same = made(*(int(x) for x in place)) == int(v)
        except ValueError:  # fault: ok the mine makes no number there - a wrong place, dropped like a mismatch
            same = False
        if same:
            kept[v] = place
        else:
            _dropped["exact"] += 1
    return kept


def dropped() -> dict:
    """Intention: how many vault hits this process dropped because the rule did not make their number again."""
    return dict(_dropped)


class HeldMark:
    """Intention (BUILD_LOG 3052): for one file's parts, the vault is taken as it was when the file was asked. The
    vault grows while a file is walked (its newest block is rewritten every few minutes), and each growth cleared
    every asked number, so each part swept the whole vault from disk again - 30 parts x 30 minutes on 2026-12-18,
    the step the whole loop waits on. Inside the hold a part asks only numbers never asked; the next file, after the
    hold ends, sees the growth and asks again, as BUILD_LOG 2234 wants."""

    def __enter__(self) -> "HeldMark":
        """Intention: growth is not acted on until the hold ends; the vault's point count when the file was asked is
        noted, for the file's face (BUILD_LOG 3055)."""
        self.points_at_ask = _points_in(_now["mark"])
        _hold["on"] = True
        return self

    def face(self) -> dict:
        """Intention (BUILD_LOG 3055, Muse 3963): what a reader needs to check that the file's ways were not lost, only
        moved - the vault's points when the file was asked and now, after its walk, and how many were added between.
        Read after the hold, never inside __exit__, so a failed walk is never hidden by a failed read."""
        end = _points_in(points.mark(_now["home"])) if _now["home"] is not None else None
        ask = getattr(self, "points_at_ask", None)
        return {"points_at_ask": ask, "points_at_end": end,
                "added_during_walk": end - ask if ask is not None and end is not None else None,
                "added_found_later": "not counted (which later file uses a point added here is not tracked)",
                "note": ("this file's ways are the ones the vault held when the file was asked; points added during "
                         "its walk are used from the next file on, so its own count can be a little lower than the "
                         "old code (before BUILD_LOG 3052) gave - that is not the vault getting worse")}

    def __exit__(self, *exc) -> None:
        """Intention: growth is acted on again at the next ask."""
        _hold["on"] = False


def _points_in(mark):
    """Intention: how many points a vault mark (its parts, its point count) says the vault held; None when not looked."""
    return int(mark[1]) if mark else None


def look(fields) -> int:
    """Intention: the vault asked for every number of these fields not asked since it last grew; how many of them
    it holds or can make from what it holds (works both in-memory and out-of-core when the vault exceeds free RAM)."""
    if _now["home"] is None:
        return 0
    mark = points.mark(_now["home"])
    if mark != _now["mark"] and not (_hold["on"] and _now["mark"] is not None):
        _now.update(mark=mark, all=None, tried_all=False)
        _asked.clear()
        # Intention (BUILD_LOG 2234): the vault grew, so the ways values were named by from it are asked again.
        from warp2.pieces_book.named import forget_same
        forget_same()
    values = np.unique(np.asarray(fields, dtype=np.int64))
    new = np.array([v for v in values[values > 0].tolist() if v not in _asked], dtype=np.int64)
    _asked.update(new.tolist())
    got = _made_again(points.find(_now["home"], new))
    _found.update(got)
    before = len(_near) + len(_part) + len(_shift_part) + len(_join)
    if mark[1] and new.size:
        rest = new[~np.isin(new, np.fromiter(got, dtype=np.int64, count=len(got)))]
        rest = rest[_bits(rest) > MIN_VAULT_WAY_BITS]
        if rest.size:
            if not _now.get("tried_all"):
                _now.update(all=points.everything(_now["home"]), tried_all=True)
            if _now["all"] is not None:
                rest = rest[_bits(rest) > int(_now["all"][2].min())]
            if rest.size:
                # Intention (BUILD_LOG 2630): the nearest-number search is timed apart from the sub-part sweep.
                with phase("vault_nearest", {"values": int(rest.size)}):
                    _nearest(rest)
                _pieces(rest)
    if new.size:
        _record_yields(new.tolist())
    return len(got) + len(_near) + len(_part) + len(_shift_part) + len(_join) - before


def where(v: int):
    """Intention: the place in the vault's mine that makes v, when the vault was found to hold it; else None."""
    return _found.get(v)


def part(v: int):
    """Intention: the way v is taken as a part of a number the vault holds (place, digits left off, digits taken,
    backwards, adjustment), when one was found that takes less room than v; else None."""
    return _part.get(v)


def shift_part(v: int):
    """Intention: the way v is taken as a shifted part of a vault number (place, off, taken, kind, far, after),
    when one was found that takes less room than v; else None."""
    return _shift_part.get(v)


def join(v: int):
    """Intention: the way v is built from two parts of vault numbers joined together, when cheaper than v; else None."""
    return _join.get(v)


def near(v: int):
    """Intention: the way v is made from a number the vault holds (place, shift, adjustments), when one was found
    that takes less room than v; else None."""
    return _near.get(v)
