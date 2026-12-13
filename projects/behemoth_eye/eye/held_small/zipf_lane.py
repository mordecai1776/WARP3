# WARP3/projects/behemoth_eye/eye/held_small/zipf_lane.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/zipf_lane.py
#  Used by   : eye/held_small/forms.py (Lanes - lane way LANE_ZIPF, form 5),
#              eye/held_small/tests/test_a_lane_is_kept_against_zipf.py.
#  Uses      : numpy; numba when it is here (the same bits, many times faster); (stdlib) heapq, struct.
#  BUILD_LOG 2260: when numba's disk cache was written under the module's other import name (projects.behemoth_eye.*
#    or behemoth_eye.*) and cannot be read here, the same function is compiled again in memory, without the cache.
#  Description:
#    ONE BYTE LANE KEPT AGAINST ZIPF'S LAW (Andrew's law for the tags, used here on the tensor books' lanes).
#    The lane's byte values are ranked by how often they stand, most first. Zipf's law is the universal average:
#    rank r has a share of about 1/r. Where this lane actually sits against it is found - the median of where its
#    ranks sit, for each doubling of rank (1, 2-3, 4-7, ...) - and Zipf is adjusted by those medians. Each value is
#    then written as a code of whole bits from that adjusted curve (the shortest prefix code for it - a Huffman code
#    over the curve's shares, written in canonical order), so a lane is kept as: the values in rank order, the
#    medians, and the codes. Nothing else is kept: the curve is made again from the medians on reading.
#    Measured in the bench (claude/zipf_layers_design_2026_11_25.md): Zipf adjusted by the medians prices tags within
#    0.4 percent of their true information. On a trained weight's exponent lane that is most of the lane taken away.
#    No zip coder anywhere (Andrew 2026-11-19 22:31).
#    Byte-alphabet ranks use uint8; ratio_set shares the readers with larger alphabets, which retain int64.
#  User intention (Andrew, 2026-11-25 00:19: "Zipf's law is the universal average. We need to figure out the median
#    of where the actual data that we're working with sits within Zipf's law. Then we need to adjust that."; 08:24:
#    "We need to make space"; 17:57: "Yes" - the house models next).
# ============================================================================
"""A byte lane coded against Zipf's law adjusted to the lane's own median place."""
from __future__ import annotations

import heapq
import struct

import numpy as np

STEP = 16  # fault: ok how finely a median is kept (a sixteenth of a bit); a written form, not a limit
HEAD = struct.Struct("<QHB")   # Intention: how many values, how many distinct values, how many medians


def ranked(counts: np.ndarray) -> tuple:
    """Intention: the values that stand in the lane, most first (then the smaller value first), and their counts."""
    used = np.flatnonzero(counts)
    order = used[np.lexsort((used, -counts[used]))]
    return order.astype(np.uint8), counts[order]


def medians_of(counts: np.ndarray) -> list:
    """Intention: for each doubling of rank, the median of where those ranks sit against plain Zipf (in sixteenths
    of a bit)."""
    f = np.asarray(counts, dtype=np.float64)
    r = np.arange(1, f.size + 1, dtype=np.float64)
    zipf = f.sum() / (r * (1.0 / r).sum())
    place = np.log2(f / zipf)
    band = np.floor(np.log2(r)).astype(np.int64)
    return [int(round(float(np.median(place[band == b])) * STEP)) for b in range(int(band.max()) + 1)]


def shares(size: int, medians: list) -> np.ndarray:
    """Intention: the adjusted curve's share for each of `size` ranks."""
    r = np.arange(1, size + 1, dtype=np.float64)
    band = np.floor(np.log2(r)).astype(np.int64)
    lift = np.asarray(medians, dtype=np.float64)[np.minimum(band, len(medians) - 1)] / STEP
    w = (1.0 / r) * np.exp2(lift)
    return w / w.sum()


def lengths_of(p: np.ndarray) -> np.ndarray:
    """Intention: the shortest prefix code's lengths for these shares (Huffman); one value alone takes one bit."""
    n = int(p.size)
    if n == 1:
        return np.ones(1, dtype=np.int64)
    heap = [(float(p[i]), i, (i,)) for i in range(n)]
    heapq.heapify(heap)
    depth = np.zeros(n, dtype=np.int64)
    tick = n
    while len(heap) > 1:
        pa, _a, ga = heapq.heappop(heap)
        pb, _b, gb = heapq.heappop(heap)
        for i in ga + gb:
            depth[i] += 1
        heapq.heappush(heap, (pa + pb, tick, ga + gb))
        tick += 1
    return depth


def canonical(lengths: np.ndarray) -> tuple:
    """Intention: each rank's code (canonical order: shorter first, then by rank), and per length the first code,
    how many, and where its ranks begin in `by_code` - what reading needs."""
    n = int(lengths.size)
    by_code = np.lexsort((np.arange(n), lengths))
    codes = np.zeros(n, dtype=np.int64)
    longest = int(lengths.max())
    first = np.zeros(longest + 2, dtype=np.int64)
    many = np.zeros(longest + 2, dtype=np.int64)
    start = np.zeros(longest + 2, dtype=np.int64)
    code, prev = 0, int(lengths[by_code[0]])
    code_at = 0
    for at, i in enumerate(by_code.tolist()):
        L = int(lengths[i])
        if at:
            code = (code + 1) << (L - prev)
        if many[L] == 0:
            first[L], start[L] = code, at
        many[L] += 1
        codes[i] = code
        prev = L
    return codes, by_code.astype(np.int64), first, many, start


def size_of(counts: np.ndarray) -> int:
    """Intention: the bytes a lane would take this way - measured before it is made."""
    order, c = ranked(counts)
    meds = medians_of(c)
    lengths = lengths_of(shares(c.size, meds))
    bits = int((c * lengths).sum())
    return HEAD.size + order.size + 2 * len(meds) + (bits + 7) // 8


def pack(lane: np.ndarray, counts: np.ndarray) -> bytes:
    """Intention: the lane kept against the adjusted curve."""
    order, c = ranked(counts)
    meds = medians_of(c)
    lengths = lengths_of(shares(c.size, meds))
    codes, _by_code, _first, _many, _start = canonical(lengths)
    rank_of = np.zeros(256, dtype=np.int64)
    rank_of[order.astype(np.int64)] = np.arange(order.size)
    ranks = rank_of[np.asarray(lane, dtype=np.int64)]
    body = _write(ranks, codes, lengths)
    return (HEAD.pack(int(lane.size), int(order.size), len(meds)) + order.tobytes()
            + struct.pack(f"<{len(meds)}h", *meds) + body)


def unpack(kept) -> np.ndarray:
    """Intention: the lane back, exactly."""
    view = memoryview(kept)
    count, distinct, n_meds = HEAD.unpack_from(view, 0)
    at = HEAD.size
    order = np.frombuffer(view[at:at + distinct], dtype=np.uint8)
    at += distinct
    meds = list(struct.unpack_from(f"<{n_meds}h", view, at))
    at += 2 * n_meds
    lengths = lengths_of(shares(distinct, meds))
    _codes, by_code, first, many, start = canonical(lengths)
    ranks = _read(np.frombuffer(view[at:], dtype=np.uint8), int(count), first, many, start, by_code)
    return order[ranks]


def _write_py(ranks, codes, lengths) -> bytes:
    """Intention: the codes laid end to end, first bit first (numpy, for when numba is not here)."""
    L = lengths[ranks]
    total = int(L.sum())
    if total == 0:
        return b""
    ends = np.cumsum(L)
    starts = ends - L
    bit_owner = np.repeat(np.arange(ranks.size), L)
    within = np.arange(total) - starts[bit_owner]
    shift = (L[bit_owner] - 1 - within)
    bits = ((codes[ranks][bit_owner] >> shift) & 1).astype(np.uint8)
    return np.packbits(bits).tobytes()


def _read_py(data, count, first, many, start, by_code) -> np.ndarray:
    """Intention: the ranks read back bit by bit (plain Python, for when numba is not here)."""
    bits = np.unpackbits(data)
    # Intention: byte lanes have at most 256 ranks, but ratio_set can pass a larger alphabet to this shared reader.
    out = np.empty(count, dtype=np.uint8 if by_code.size <= 256 else np.int64)
    at = 0
    for k in range(count):
        code, L = 0, 0
        while True:
            code = (code << 1) | int(bits[at])
            at += 1
            L += 1
            if L < many.size and many[L] and code - first[L] < many[L]:
                out[k] = by_code[start[L] + code - first[L]]
                break
    return out


try:
    import numba

    @numba.njit(cache=True)
    def _write_nb(ranks, codes, lengths, out):  # pragma: no cover - the same bits as _write_py, compiled
        """Intention: write each canonical rank code into the caller's byte buffer, first bit first."""
        at = 0
        for k in range(ranks.size):
            r = ranks[k]
            L = lengths[r]
            c = codes[r]
            for j in range(L - 1, -1, -1):
                if (c >> j) & 1:
                    out[at >> 3] |= np.uint8(0x80 >> (at & 7))
                at += 1
        return at

    @numba.njit(cache=True)
    def _read_nb(data, count, first, many, start, by_code, out):  # pragma: no cover - as _read_py, compiled
        """Intention: decode canonical ranks exactly into the caller's alphabet-sized integer buffer."""
        at = 0
        top = many.size
        for k in range(count):
            code = 0
            L = 0
            while True:
                code = (code << 1) | ((data[at >> 3] >> (7 - (at & 7))) & 1)
                at += 1
                L += 1
                if L < top and many[L] > 0 and code - first[L] < many[L]:
                    out[k] = by_code[start[L] + code - first[L]]
                    break
        return out

    _COMPILED = {"write": _write_nb, "read": _read_nb}  # Intention: the compiled pair in use (cached first)

    def _compiled(name: str, *args):
        """Intention: run the compiled function; if its disk cache was made under the module's other import name
        (the cache keeps the name it was made under, and a child that imported this file the other way cannot load
        it - BUILD_LOG 2260), compile the same function again in memory, without the cache, and run that."""
        try:
            return _COMPILED[name](*args)
        except ImportError:  # fault: ok - the cache came from the other import name; the same code is compiled here
            _COMPILED[name] = numba.njit(cache=False)(_COMPILED[name].py_func)
            return _COMPILED[name](*args)

    def _write(ranks, codes, lengths) -> bytes:
        """Intention: the codes laid end to end, first bit first (compiled)."""
        total = int(lengths[ranks].sum())
        out = np.zeros((total + 7) // 8, dtype=np.uint8)
        _compiled("write", ranks, codes, lengths, out)
        return out.tobytes()

    def _read(data, count, first, many, start, by_code) -> np.ndarray:
        """Intention: the ranks read back (compiled)."""
        # Intention: preserve wider ratio-set ranks while avoiding eight-byte temporaries for actual byte lanes.
        out = np.empty(count, dtype=np.uint8 if by_code.size <= 256 else np.int64)
        return _compiled("read", data, count, first, many, start, by_code, out)
except ImportError:  # fault: ok - without numba the same bits are written and read by numpy and plain Python
    _write, _read = _write_py, _read_py
