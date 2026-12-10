# WARP3/warp2/pieces_book/tests/test_a_subpart_sweep_weighs_its_hits_whole.py
# Pathway   : warp2/pieces_book/tests/test_a_subpart_sweep_weighs_its_hits_whole.py
# Used by   : pytest, CHECK_FIXES.bat.
# Uses      : warp2/pieces_book/vault_way.py; warp2/vault/mined/{points,shifts}.py; numpy; stdlib.
# Description: The vault's sub-part sweep picks the cheapest hit for each sought value in whole batches, with the
#   same answer (ties too) as the old one-hit-at-a-time loop, and much faster.
# User intention: Andrew requires measured compute; keep_in_the_pieces_book ran 77+ min (2.8x usual) with each
#   sweep ~2 min and half its samples in the per-hit Python loop (BUILD_LOG 2855).
"""The sub-part sweep weighs each batch of hits whole: same answer as before, less time."""
import time

import numpy as np

from warp2.pieces_book import vault_way
from warp2.vault.mined import points, shifts

TEN = 10


def _one_at_a_time(sought, sources):
    """Intention: the old sweep (archive/2026-12-10_subparts_kept_whole), kept here as the answer to match."""
    sought_lens = np.unique(shifts._digits(sought)).tolist()
    needed_lens = [int(d) for d in sought_lens if 1 <= d <= shifts.DIGITS]
    found = {}
    for numbers, places, cost in sources:
        have = shifts._digits(numbers)
        max_have = int(have.max())
        for taken in needed_lens:
            if taken > max_have:
                continue
            pow_t, min_full = TEN ** taken, TEN ** (taken - 1)
            for off in range(0, max_have - taken + 1):
                ok = np.flatnonzero(have >= off + taken)
                if not ok.size:
                    break
                piece = numbers[ok] // (TEN ** off) % pow_t
                full = piece >= min_full
                pf, okf = piece[full], ok[full]
                pos = np.searchsorted(sought, pf)
                in_rng = pos < sought.size
                pi, oi, pfi = pos[in_rng], okf[in_rng], pf[in_rng]
                hit = sought[pi] == pfi
                extra_bits = int(off).bit_length() + int(taken).bit_length()
                for val, src in zip(pfi[hit].tolist(), oi[hit].tolist()):
                    c = int(cost[src]) + extra_bits
                    prev = found.get(val)
                    if prev is None or c < prev[0]:
                        found[val] = (c, tuple(int(places[n][src]) for n in points.PARTS), off, taken)
    return found


def _block(rng, size):
    """Intention: a made-up vault block - numbers of many lengths, places with starters past 2**63, few costs (ties)."""
    numbers = rng.integers(10, 10 ** 15, size=size, dtype=np.int64) // (TEN ** rng.integers(0, 12, size=size))
    numbers = np.maximum(numbers, 1)
    places = np.zeros(size, dtype=points.PLACE)
    places["setting"] = rng.integers(0, 2 ** 32, size=size, dtype=np.uint64)
    places["digits"] = rng.integers(0, 2 ** 32, size=size, dtype=np.uint64)
    places["starter"] = rng.integers(0, 2 ** 63, size=size, dtype=np.uint64) * np.uint64(2) + np.uint64(1)
    places["row"] = rng.integers(0, 2 ** 40, size=size, dtype=np.uint64)
    places["box"] = rng.integers(0, 256, size=size, dtype=np.uint64)
    cost = rng.integers(5, 9, size=size).astype(np.int64)
    return numbers, places, cost


def _sought(rng, blocks, count):
    """Intention: values that are digit runs of the vault's numbers, plus some that are nowhere in it."""
    nums = np.concatenate([b[0] for b in blocks])
    pick = nums[rng.integers(0, nums.size, size=count)]
    cut = pick // (TEN ** rng.integers(0, 4, size=count)) % (TEN ** rng.integers(2, 8, size=count))
    extra = rng.integers(10, 10 ** 9, size=count // 4, dtype=np.int64)
    both = np.concatenate([cut, extra])
    return np.unique(both[both >= 10]).astype(np.int64)


def test_the_cheapest_first_hit_is_picked_for_each_sought_value():
    """Intention: lowest cost wins; on a tie the earlier candidate wins, as in the old loop."""
    si = np.array([2, 0, 2, 0, 1, 2], dtype=np.int64)
    cs = np.array([7, 5, 6, 5, 9, 6], dtype=np.int64)
    src = np.array([10, 11, 12, 13, 14, 15], dtype=np.int64)
    scratch = np.full(4, np.iinfo(np.int64).max, dtype=np.int64)
    key = vault_way._cheapest_first(scratch, si, cs, src)
    assert (key >> 32).tolist() == [6, 5, 6, 5, 9, 6]
    assert (key & 0xFFFFFFFF).tolist() == [12, 11, 12, 11, 14, 12]
    assert (scratch == np.iinfo(np.int64).max).all()


def test_the_sweep_finds_the_same_as_the_old_loop(monkeypatch):
    """Intention: same value, cost, place (starters past 2**63 included), offset and length for every hit."""
    rng = np.random.default_rng(2855)
    blocks = [_block(rng, 3000), _block(rng, 2000)]
    sought = _sought(rng, blocks, 4000)
    monkeypatch.setattr(vault_way, "_stream_sources", lambda: iter(blocks))
    got = vault_way._find_subparts(sought)
    want = _one_at_a_time(sought, blocks)
    assert got == want and len(got) > 1000


def _best_of_three(work):
    """Intention: the shortest of three timed runs, so a busy machine does not decide the test."""
    times = []
    for _ in range(3):
        began = time.perf_counter()
        got = work()
        times.append(time.perf_counter() - began)
    return min(times), got


def test_the_sweep_is_faster_than_the_old_loop(monkeypatch):
    """Intention: a sweep where nearly every run is a hit (millions of hits) takes clearly less time than the old
    loop. Measured on the live vault (8.4 M rows in 3,894 blocks, 293,111 sought): 42 s against 111 s."""
    rng = np.random.default_rng(7)
    blocks = [_block(rng, 30000)]
    sought = np.arange(10, 100000, dtype=np.int64)
    monkeypatch.setattr(vault_way, "_stream_sources", lambda: iter(blocks))
    new, got = _best_of_three(lambda: vault_way._find_subparts(sought))
    old, want = _best_of_three(lambda: _one_at_a_time(sought, blocks))
    assert got == want
    assert new < old * 0.8, (new, old)
