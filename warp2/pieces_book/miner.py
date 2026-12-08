# WARP3/warp2/pieces_book/miner.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/pieces_book/miner.py
#  Used by   : warp2/pieces_book/kept.py; tests/.
#  Uses      : warp2/pieces_book/{hashing,offers}.py; numpy; (stdlib) math, time, collections.
#  Description:
#    THE MINER: THE WAYS WORTH OFFERING FOR A FILE, FOUND IN THE FILE ITSELF.
#    The book's ways are tried first, one try each, no search. Then new ones on
#    a stretch of the file: settings (which places back to look at), each kept
#    when it gets more fields right than chance would - at least the square
#    root of the stretch, the same line that says a distance is the file's
#    shape; then 'same as' and 'same step again' for the commonest distances;
#    then box rules (a field back, plus or minus another, moved as last time)
#    under the settings that hold the most. Everything is counting: no model.
#    It maps the space a little at a time and is not judged by what it gains
#    today (Andrew 16:03). How many candidates it tried is given back for the
#    ledger.
#    BUILD_LOG 2566: the caller's mining time is checked before each candidate,
#    not only after a complete stretch; an ended turn returns the ways already known or found.
#  User intention (Andrew, 2026-11-18 16:03): "have it mine a little each run and a little
#    each time it saves something ... keep track of what holds what fields or
#    parts of combinations of fields". (02:41): "cover as much of the
#    permutation space that we can at the start because we don't know what
#    will pay off." BUILD_LOG 1640p.
# ============================================================================
"""Mining a file's ways: the book's first, then settings and box rules that get more fields right."""
from __future__ import annotations

import math
import time
from collections import Counter

import numpy as np

from warp2.pieces_book.hashing import earlier_same, field_hashes, last_two
from warp2.pieces_book.offers import vec_offer

# Intention: a setting is grown to at most this many places, and box rules are sought under this many settings -
# the reach of the search's own shape, not of any file.
WIDEST, UNDER = 4, 4
# Intention: the commonest distances that get a 'same as' and a 'same step again' way tried.
COMMONEST = 8
# Intention: a record is about the commonest distance long; rules look a little past it.
PAST = 2


class _TimeUsed(Exception):
    """Intention: end optional search at a candidate boundary, retaining its measured work."""

    def __init__(self, ways: list, tried: int) -> None:
        """Intention: pass the partial search back to mine without treating its normal time boundary as a failure."""
        super().__init__("the mining turn ended")
        self.ways, self.tried = list(ways), tried


class _Search:
    """Intention: one file's stretch, what the kept ways already get right, and the count of candidates tried."""

    def __init__(self, stretch: np.ndarray, until=None) -> None:
        """Intention: the stretch and its numbers, nothing kept yet."""
        self.S = stretch.size
        self.G = stretch
        self.H = field_hashes(self.G)
        self.T = np.arange(self.S)
        self.twos: dict = {}
        self.right = np.zeros(self.S, dtype=bool)
        self.kept: list = []
        self.tried = 0
        self.floor = max(math.isqrt(self.S), 1)
        self.until = until

    def hits(self, desc: tuple) -> np.ndarray:
        """Intention: the fields of the stretch this way gets right."""
        self.check_time()
        self.tried += 1
        if desc[0] not in ("bk", "ln") and desc[1] not in self.twos:
            self.twos[desc[1]] = last_two(self.H, desc[1])
        return vec_offer(desc, self.G, self.T, self.twos) == self.G

    def gain(self, h: np.ndarray) -> int:
        """Intention: how many more fields this way gets right than the kept ways do."""
        self.check_time()
        return int((h & ~self.right).sum())

    def check_time(self) -> None:
        """Intention: candidate generation and repeated gain scans share the caller's time boundary."""
        if self.until is not None and time.time() >= self.until:
            raise _TimeUsed(self.kept, self.tried)

    def keep(self, desc: tuple, h: np.ndarray) -> None:
        """Intention: the way joins the kept ones."""
        self.kept.append(desc)
        self.right |= h

    def keep_if_pays(self, desc: tuple) -> None:
        """Intention: one try; kept when it gets enough more fields right."""
        if desc not in self.kept:
            h = self.hits(desc)
            if self.gain(h) >= self.floor:
                self.keep(desc, h)


def _distances(s: _Search) -> list:
    """Intention: how far back the same value last stood, commonest first - (distance, how often)."""
    prev = earlier_same(s.H)
    dist = np.where(prev >= 0, s.T - prev, 0)
    return Counter(dist[dist > 0].tolist()).most_common()


class _Held:
    """Intention: a way's right fields kept as bits (an eighth of the room) with how many there are - a setting tried
    is held this way, not as a flag per field (found 2026-12-07: a long reach held one flag per field for every
    setting tried)."""

    def __init__(self, h: np.ndarray) -> None:
        """Intention: the bits and their count."""
        self.bits, self.count, self.size = np.packbits(h), int(h.sum()), h.size

    def fields(self) -> np.ndarray:
        """Intention: the right fields back as one flag each."""
        return np.unpackbits(self.bits)[:self.size].astype(bool)


class _Order:
    """Intention (Andrew 2026-12-07 21:51, "That's just bad design fix that."): the distances back in the order the
    stretch itself says matter - the ones it repeats at most often first, the rest after in their own order. The
    search used to ask distance 1, 2, 3 ... up to the farthest common repeat; on a picture that is a row (thousands
    of fields), so nearly all of its turn went to distances nothing repeats at and the ones that matter (a pixel and
    a row back) came last or never. Asked strongest first, a turn that ends early has already tried what pays; a turn
    that runs to the end tries the same rules as before and keeps the same ones."""

    def __init__(self, common: list, near: int) -> None:
        """Intention: 1..near, the stretch's repeat distances first by how often they come back."""
        counts = dict(common)
        self.near = sorted(range(1, near + 1), key=lambda k: (-counts.get(k, 0), k))


def _settings(s: _Search, reach: int, near: int) -> dict:
    """Intention: settings added one at a time, each the one that gets the most more fields right, while it pays."""
    have = {d[1] for d in s.kept if d[0] == "a1"}
    seen: dict = {}
    while True:
        pool = [(k,) for k in range(1, reach + 1)]
        for m in have:
            if len(m) < WIDEST:
                pool += [tuple(sorted(m + (k,))) for k in range(1, near + 1) if k not in m]
        best, best_gain = None, s.floor - 1
        for m in pool:
            if m in have:
                continue
            if m not in seen:
                seen[m] = _Held(s.hits(("a1", m)))
            gain = s.gain(seen[m].fields())
            if gain > best_gain:
                best, best_gain = m, gain
        if best is None:
            return seen
        have.add(best)
        s.keep(("a1", best), seen[best].fields())
        s.keep_if_pays(("a2", best))
        s.keep_if_pays(("dl", best))


def _box_candidates(masks: list, order: list):
    """Intention: every add-and-subtract rule to try, one at a time and made as it is asked for, never all held at
    once. Distances are taken in the stretch's own order, strongest first; each new distance brings its one-distance
    rules and its two-distance rules with every stronger one, for every setting - so whenever the turn ends, the
    rules asked are the ones built from the strongest distances, across all the settings. Run to the end it asks
    exactly the rules it always did."""
    for i, a in enumerate(order):
        for m in masks:
            yield ("st", m, a)
        for b in order[:i]:
            for m in masks:
                yield ("df", m, a, b)
                yield ("df", m, b, a)
                yield ("sm", m, min(a, b), max(a, b))


def _box_rules(s: _Search, masks: list, order: list) -> None:
    """Intention: add-and-subtract rules between the fields, added one at a time while one pays.
    ONLY THOSE THAT COULD EVER PAY ARE HELD (BUILD_LOG see below; found 2026-12-07: the warp's dehydrate odd job died
    with MemoryError here and reserved 32 GB, starving every other job). A rule's gain is the fields it gets right that
    the kept ways do not; the kept ways only ever grow, so a gain only ever falls. A rule below the floor the first
    time can never pay later, and is let go as soon as it is tried - the rules kept and their order are exactly as
    before, but what is held is the rules that pay, not every rule tried (near squared of them, each a bit per field)."""
    packed = {}
    for d in _box_candidates(masks, order):
        s.check_time()
        if d in s.kept or d in packed:
            continue
        h = s.hits(d)
        if s.gain(h) >= s.floor:
            packed[d] = np.packbits(h)
    while True:
        best, best_gain = None, s.floor - 1
        for d, bits in packed.items():
            gain = s.gain(np.unpackbits(bits)[:s.S].astype(bool))
            if gain > best_gain:
                best, best_gain = d, gain
        if best is None:
            return
        s.keep(best, np.unpackbits(packed.pop(best))[:s.S].astype(bool))


def _mine_stretch(stretch: np.ndarray, known: list, say, until=None) -> tuple:
    """Intention: one stretch searched - (the known ways that still pay, then new ones; candidates tried)."""
    began = time.time()
    s = _Search(stretch, until)
    for desc in known:
        h = s.hits(desc)
        if desc[0] == "a1" or s.gain(h) >= s.floor:
            s.keep(desc, h)
    from_book = len(s.kept)
    common = _distances(s)
    reach = max([k for k, c in common if c >= s.floor] or [1])
    near = (common[0][0] if common else PAST) + PAST
    seen = _settings(s, min(reach, s.S // WIDEST), near)
    for k, _ in common[:COMMONEST]:
        s.keep_if_pays(("bk", k))
        s.keep_if_pays(("ln", k))
    masks = sorted(seen, key=lambda m: -seen[m].count)
    # Intention: a rule's "last time" needs a setting that comes round again at the rule's own place, which need not
    # be a setting that guesses well itself - so the one-place settings that come round most are tried as well.
    kept_masks = [m for m in masks if ("a1", m) in s.kept][:UNDER]
    singles = [m for m in masks if len(m) == 1 and m[0] <= near and m not in kept_masks][:UNDER]
    _box_rules(s, kept_masks + singles, _Order(common, near).near)
    say(f"   mined on {s.S:,} fields: {len(s.kept)} ways ({from_book} from the book); they get "
        f"{s.right.mean() * 100:.1f}% of that stretch right; {s.tried:,} candidates tried, {time.time() - began:.0f} s",
        flush=True)
    return s.kept, s.tried


def mine(f: np.ndarray, known: list, say=print, seconds=None, start: int = 0) -> tuple:
    """Intention: (the ways to offer for this file; candidates tried). NO SET STRETCH: the search begins on a short
    stretch (the file's length over the fourth root of it) from `start` and the stretch is doubled while a doubling
    still finds a way the one before did not - or until the time given is used (a doubling takes about as long as all
    before it, so it is begun only when that much time is left). A longer stretch asks more of a way before keeping
    it, so each round starts from the ways the last one kept."""
    began = time.time()
    until = None if seconds is None else began + seconds
    n = f.size
    size = max(n // max(math.isqrt(math.isqrt(n)), 1), 1)
    ways, tried = list(known), 0
    while True:
        if until is not None and time.time() >= until:
            return ways, tried
        at = min(start, max(n - size, 0))
        try:
            found, t = _mine_stretch(f[at:at + size], ways, say, until)
        except _TimeUsed as ended:
            # Intention: do not lose untested known ways when the turn ends halfway through trying them.
            ways += [way for way in ended.ways if way not in ways]
            say(f"   mining turn ended after {tried + ended.tried:,} candidates; retaining {len(ways)} ways", flush=True)
            return ways, tried + ended.tried
        tried += t
        grew = any(d not in ways for d in found)
        ways = found
        if size >= n or not grew or (seconds is not None and (time.time() - began) * 2 > seconds):
            return ways, tried
        size = min(size * 2, n)
