# WARP3/projects/behemoth_eye/eye/held_small/forms.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/forms.py
#  Used by   : eye/held_small/book.py (TensorBook - every tensor is packed
#              and read through its form), eye/held_small/epochs.py (the
#              forms, and trying_room - what a try may take of the machine;
#              set_group_size, row_marks - a form measured before it is made,
#              lanes_size, Lanes - form 5, BUILD_LOG 1612c;
#              BUILD_LOG 1607c; base_diff_size, COUNTED_AT_ONCE - 1608c),
#              eye/held_small/small_math/rows.py (distinct_rows),
#              eye/held_small/tests/.
#  Uses      : numpy; (stdlib) hashlib, struct, time, zlib; warp2/corpus/kinds/
#              {png,choose}.py (form 6, the picture - when the warp is beside it), warp2/corpus/kinds/pieces.py
#              (squeezed, opened - form 7, the warp's own compression, BUILD_LOG 2234); eye/held_small/zipf_lane.py
#              (a lane against Zipf's law, form 5, BUILD_LOG 2252).
#  Description:
#    THE FORMS A TENSOR CAN BE KEPT IN. Each form packs a tensor's values to
#    bytes and reads them back EXACTLY. Every kept tensor says which form it
#    is in, so new forms are added here without touching what is already
#    kept:
#      0  whole       - the values as they are.
#      1  base_diff   - a tensor as a shared BASE (in `needs`) plus its small
#                       exact difference (down to a point of resolution, with
#                       outliers on their own).
#      2  chunked     - a tensor as CHUNKS it shares with others in `needs`
#                       (exact chunks or close-enough chunks with exact byte
#                       outlier fixups).
#      3  set_group   - a separation of the dominant set-group value per byte
#                       lane so the rest are kept only as how they differ from
#                       the set group.
#      5  lanes       - a tensor as its byte lanes, each kept the least way
#                       it can be: as it is, by its set group (form 3's lane),
#                       or HUFFMAN-CODED (BUILD_LOG 1612c). The research:
#                       ZipNN (2024) and DFloat11 (NeurIPS 2025) - a trained
#                       weight's exponent byte is highly skewed. Measured on
#                       the house's bf16 weights: 32.8 percent smaller (form
#                       3: 7), read back about twice as fast as form 3. The
#                       standard library's own coder: nothing to install.
#                       (BUILD_LOG 2252) or AGAINST ZIPF'S LAW adjusted to
#                       the lane's own median place (zipf_lane.py) - the warp's
#                       own coder, no zip; the zip-coded ways are only read.
#      6  picture     - a PNG file's bytes (the pictures book keeps each
#                       picture so) as what the PNG is made of - its chunks,
#                       how its stream was made, its picture as filtered rows
#                       or lossless WebP pixels, the smaller - giving back the
#                       very bytes (warp2/corpus/kinds/png.py, BUILD_LOG 1652c).
#      7  own         - a tensor as its byte lanes, each kept by THE WARP'S OWN
#                       COMPRESSION (the pieces book and its miner), optionally
#                       as its difference from a base - an earlier version of
#                       the same weights (BUILD_LOG 2234). New upgrades use it
#                       in place of form 5's zip-style coder.
#      4  rows        - a tensor of two or more dimensions as its DISTINCT
#                       ROWS, each kept once, and where each goes (BUILD_LOG
#                       1600c). The one form the small arithmetic works on as
#                       it is kept (eye/held_small/small_math/): `parts` hands
#                       back the distinct rows and the places, and the tensor
#                       is never made whole to be worked with.
#  User intention (Andrew, 2026-11-11 16:03-22:25): a tensor as a shared base
#    plus exact difference, shared chunks, and set-group separation judged by
#    time and byte gain. BUILD_LOG 1535; BUILD_LOG 1547; BUILD_LOG 1581.
#    2026-11-13 10:06, on the arithmetic: "build something for that just to
#    have something in place and then we will alter or refine from there"
#    (form 4, BUILD_LOG 1600c).
# ============================================================================
"""The forms a tensor can be kept in: exact packing and reading back, by number."""
from __future__ import annotations

import hashlib
import struct
import time
import zlib
import numpy as np


def trying_room(nbytes: int, itemsize: int) -> int:
    """Intention (BUILD_LOG 1604c): the memory that trying every form on ONE tensor may take at worst - so whoever
    tries can first ask whether the machine has it. The tensor five times over (as read, as its bytes, packed, read
    back, and the two compared - what an upgrade holds at once); or three times over and eight bytes for every
    element of one byte lane (set-group notes the place of each outlier as a whole number, and in a lane that does
    not repeat nearly every element is one) - whichever is more. Measured 2026-11-13 on the live house book
    (state/control/commands/out/ep_1139.txt): trying the 622 MB token table had taken 3.06 GB of a 15.7 GB machine
    and was still growing when it was stopped."""
    nbytes, itemsize = int(nbytes), max(1, int(itemsize))
    return nbytes * max(5, 3 + 8 // itemsize)


# Intention (BUILD_LOG 1607c): how many bytes are counted, or weighed, at once. Counting takes eight bytes of working
# memory for every byte counted (numpy counts in whole numbers), so a lane is counted a piece at a time and the
# working stays this small however large the tensor is. It is the size of a working piece, not a limit on anything:
# the count is the same whatever the piece (tested).
COUNTED_AT_ONCE = 1 << 20


def _lane_size(counts: np.ndarray, n: int) -> int:
    """Intention (BUILD_LOG 1607c): the bytes `_pack_lane_set_group` gives a lane of `n` bytes, from how many of each
    byte value it has - the same choices in the same order (all one value; the outliers' places listed; a mark for
    each place; the lane as it is when neither gains)."""
    if n == 0:
        return 2
    outliers = n - int(counts.max())
    if outliers == 0:
        return 2
    listed = 6 + outliers * (2 if n <= 65535 else 4) + outliers
    marked = 2 + (n + 7) // 8 + outliers
    return n + 1 if min(listed, marked) >= n + 1 else min(listed, marked)


def set_group_size(values: np.ndarray) -> int:
    """Intention (BUILD_LOG 1607c): THE BYTES THE SET-GROUP FORM WOULD TAKE, EXACTLY, WITHOUT MAKING IT. The packed
    size of a lane depends only on how many of each byte value the lane has, so each lane is counted (a piece at a
    time) and the size worked out. Before this the only way to learn that a tensor gains nothing was to pack it:
    several times its size in memory (trying_room) to find out, for nearly every tensor of a trained model, that
    there was nothing to gain. Measured 2026-11-13 on the live model book: one epoch took the machine from 4.6 GB
    free to 1.5 GB in 7 s. Equal to `len(SetGroup().pack(values, []))` for every tensor (tested)."""
    arr = np.ascontiguousarray(values)
    width = max(1, int(arr.dtype.itemsize))
    raw = _raw_bytes(arr)
    if int(raw.size) == 0:
        return 5
    counts, _differing = _lane_counts(raw, width)
    return 5 + sum(_lane_size(counts[lane], int(raw.size) // width) for lane in range(width))


def _lane_counts(raw: np.ndarray, width: int, against: np.ndarray | None = None) -> tuple:
    """Intention (BUILD_LOG 1608c): (how many of each byte value each byte lane has, how many whole values are not all
    nought) - counted a piece at a time, so the working is small however large the tensor. With `against`, the
    bytes are counted AS THEY DIFFER from it (byte XOR), and the second number is how many values differ from it:
    everything the base-and-difference form's size depends on, without making the difference."""
    counts = np.zeros((width, 256), dtype=np.int64)
    differing = 0
    step = COUNTED_AT_ONCE * width
    for at in range(0, int(raw.size), step):
        piece = raw[at:at + step]
        if against is not None:
            piece = np.bitwise_xor(piece, against[at:at + step])
        piece = piece.reshape(-1, width)
        differing += int(np.count_nonzero(piece.any(axis=1)))
        for lane in range(width):
            counts[lane] += np.bincount(piece[:, lane], minlength=256)
    return counts, differing


def base_diff_size(values: np.ndarray, base: np.ndarray) -> int:
    """Intention (BUILD_LOG 1608c): THE BYTES THE BASE-AND-DIFFERENCE FORM WOULD TAKE, EXACTLY, WITHOUT MAKING IT. The
    form keeps whichever is smaller of two things: the bytes as they differ from the base, set-grouped lane by lane
    (its size depends only on each lane's byte counts), or the values that differ listed with their places (its
    size depends only on how many differ). Both are counted a piece at a time. Before this each member of a cohort
    was packed, read back and compared to learn whether it gained. Equal to `len(BaseDiff().pack(values, [base]))`
    for every tensor (tested)."""
    arr = np.ascontiguousarray(values)
    val_raw, base_raw = _raw_bytes(arr), _raw_bytes(base)
    if base_raw.size != val_raw.size:
        raise ValueError(f"BaseDiff base byte size {base_raw.size} != target byte size {val_raw.size}")
    if int(val_raw.size) == 0:
        return 6
    width = int(arr.dtype.itemsize)
    values_in_it = int(val_raw.size) // width
    counts, differing = _lane_counts(val_raw, width, against=base_raw)
    as_lanes = 6 + sum(_lane_size(counts[lane], values_in_it) for lane in range(width))
    xor_bytes = np.bitwise_xor(val_raw, base_raw)
    as_form5 = 1 + _lanes_plan(xor_bytes, width)[0]
    best = min(as_lanes, as_form5)
    if width not in (1, 2, 4, 8):
        return best
    listed = 6 + differing * (2 if values_in_it <= 65535 else 4) + differing * width
    return listed if listed <= best else best


def row_marks(raw: np.ndarray) -> np.ndarray:
    """Intention (BUILD_LOG 1607c): a mark for every row of a table of bytes (rows, bytes in a row), made of the row's
    bytes alone - so rows with different marks are different rows. It tells, without naming every row
    (distinct_rows), that NO row repeats: when no two marks are the same, no two rows are. Rows that only share a
    mark are still told apart by distinct_rows. Each byte is weighed by an odd number of its place and the row
    summed, wrapping at 64 bits (so rows one byte apart never share a mark), a piece of rows at a time."""
    rows, wide = int(raw.shape[0]), int(raw.shape[1])
    weights = (np.arange(1, wide + 1, dtype=np.uint64) * np.uint64(0x9E3779B97F4A7C15)) | np.uint64(1)
    marks = np.empty(rows, dtype=np.uint64)
    step = max(1, COUNTED_AT_ONCE // max(1, wide))
    for at in range(0, rows, step):
        marks[at:at + step] = (raw[at:at + step].astype(np.uint64) * weights).sum(axis=1, dtype=np.uint64)
    return marks


def distinct_rows(raw: np.ndarray) -> tuple:
    """Intention (BUILD_LOG 1600c): for a table of rows as bytes (rows, bytes in a row), which rows are DISTINCT (the
    place each was first met, in that order) and, for every row, which of the distinct ones it is. Exact: rows are
    told apart by their bytes; a hash only finds the ones to compare, so two rows that only share a hash stay two."""
    first: dict = {}
    met: list = []
    where = np.empty(int(raw.shape[0]), dtype=np.int64)
    for at in range(int(raw.shape[0])):
        row = raw[at]
        key = hashlib.blake2b(row, digest_size=16).digest()
        slot = first.get(key)
        while slot is not None and not np.array_equal(raw[met[slot]], row):
            key += b"+"   # the same hash for different bytes: this row is looked for under the next name
            slot = first.get(key)
        if slot is None:
            slot = first[key] = len(met)
            met.append(at)
        where[at] = slot
    return np.asarray(met, dtype=np.int64), where


def _raw_bytes(values: np.ndarray) -> np.ndarray:
    """Intention: a contiguous 1-D uint8 view of any array's exact bit pattern."""
    return np.ascontiguousarray(values).view(np.uint8).ravel()


def _from_raw_bytes(raw: np.ndarray | bytes | bytearray, dtype: str, shape: tuple) -> np.ndarray:
    """Intention: reconstruct a writable array of `dtype` and `shape` from its exact bytes."""
    values = np.frombuffer(raw, dtype=np.dtype(dtype)).reshape(shape)
    return values if values.flags.writeable else values.copy()


def _pack_lane_set_group(lane: np.ndarray) -> bytes:
    """Intention: separate one 1-D uint8 lane into its dominant set-group byte and the outliers that differ."""
    n = int(lane.size)
    if n == 0:
        return b"\x00\x00"
    counts = np.bincount(lane, minlength=256)
    mode_val = int(np.argmax(counts))
    diff_mask = lane != mode_val
    num_outliers = int(np.count_nonzero(diff_mask))
    if num_outliers == 0:
        # Mode 3: every byte equals the set-group value.
        return struct.pack("<BB", 3, mode_val)
    outliers = lane[diff_mask]
    # Mode 1: sparse index list (uint16 when n <= 65535, else uint32) + outlier bytes.
    idx_dtype = np.uint16 if n <= 65535 else np.uint32
    idx_bytes = num_outliers * int(np.dtype(idx_dtype).itemsize)
    sparse_size = 6 + idx_bytes + num_outliers
    # Mode 2: packed bitmask (1 bit per position) + outlier bytes.
    mask_bytes_len = (n + 7) // 8
    bitmask_size = 2 + mask_bytes_len + num_outliers
    if min(sparse_size, bitmask_size) >= n + 1:
        # Mode 0: raw lane when outliers are too dense to gain bytes.
        return b"\x00" + lane.tobytes()
    if sparse_size <= bitmask_size:
        indices = np.flatnonzero(diff_mask).astype(idx_dtype)
        return struct.pack("<BBI", 1, mode_val, num_outliers) + indices.tobytes() + outliers.tobytes()
    packed_bits = np.packbits(diff_mask.astype(np.uint8))
    return struct.pack("<BB", 2, mode_val) + packed_bits.tobytes() + outliers.tobytes()


def _unpack_lane_set_group(buf: memoryview, offset: int, n: int) -> tuple[np.ndarray, int]:
    """Intention: read back one 1-D uint8 lane of length `n` from `buf` starting at `offset`."""
    if n == 0:
        return np.empty(0, dtype=np.uint8), offset + 2
    mode = int(buf[offset])
    if mode == 0:
        start = offset + 1
        end = start + n
        return np.frombuffer(buf[start:end], dtype=np.uint8).copy(), end
    mode_val = int(buf[offset + 1])
    out = np.full(n, mode_val, dtype=np.uint8)
    if mode == 3:
        return out, offset + 2
    if mode == 1:
        (num_outliers,) = struct.unpack_from("<I", buf, offset + 2)
        pos = offset + 6
        idx_dtype = np.uint16 if n <= 65535 else np.uint32
        idx_len = num_outliers * int(np.dtype(idx_dtype).itemsize)
        indices = np.frombuffer(buf[pos:pos + idx_len], dtype=idx_dtype)
        pos += idx_len
        outliers = np.frombuffer(buf[pos:pos + num_outliers], dtype=np.uint8)
        out[indices] = outliers
        return out, pos + num_outliers
    if mode == 2:
        pos = offset + 2
        mask_len = (n + 7) // 8
        packed_bits = np.frombuffer(buf[pos:pos + mask_len], dtype=np.uint8)
        pos += mask_len
        diff_mask = np.unpackbits(packed_bits)[:n].astype(bool)
        num_outliers = int(np.count_nonzero(diff_mask))
        outliers = np.frombuffer(buf[pos:pos + num_outliers], dtype=np.uint8)
        out[diff_mask] = outliers
        return out, pos + num_outliers
    raise ValueError(f"unknown SetGroup lane mode {mode}")


# Intention (BUILD_LOG 1612c): how each byte lane of a tensor is kept in the lane form (form 5) - as it is, by its set
# group (form 3's own lane packing), Huffman-coded, or full deflate (LZ77+Huffman when repeats exist).
LANE_AS_IT_IS, LANE_SET_GROUP, LANE_HUFFMAN, LANE_DEFLATE, LANE_ZIPF = 0, 1, 2, 3, 4
ZIP_WAYS = (LANE_HUFFMAN, LANE_DEFLATE)   # Intention (BUILD_LOG 2252): the lane ways that used the zip coder
ROT1_FLAG = 0x80   # Intention: high bit of width byte marks 1-bit left sign-exponent rotation (ZipNN / DFloat11)
LANE_HEAD = struct.Struct("<BI")   # how the lane is kept, and the bytes that follow for it
PNG_MARK = b"\x89PNG\r\n\x1a\n"   # Intention (1652c): how a PNG file begins - the tensors form 6 is tried on


def _rot_left_1(raw: np.ndarray, width: int) -> np.ndarray:
    """Intention: rotate each 16-bit or 32-bit element left by 1 bit so the IEEE 754 8-bit exponent sits in one
    contiguous byte lane (100% lossless, bit-for-bit reversible)."""
    if width == 2:
        u = raw.view(np.uint16)
        return ((u << np.uint16(1)) | (u >> np.uint16(15))).view(np.uint8)
    if width == 4:
        u = raw.view(np.uint32)
        return ((u << np.uint32(1)) | (u >> np.uint32(31))).view(np.uint8)
    return raw


def _rot_right_1(raw: np.ndarray, width: int) -> np.ndarray:
    """Intention: exact inverse of `_rot_left_1`."""
    if width == 2:
        u = raw.view(np.uint16)
        return ((u >> np.uint16(1)) | (u << np.uint16(15))).view(np.uint8)
    if width == 4:
        u = raw.view(np.uint32)
        return ((u >> np.uint32(1)) | (u << np.uint32(31))).view(np.uint8)
    return raw


def _huffman(lane: np.ndarray) -> bytes:
    """Intention (BUILD_LOG 1612c): one byte lane Huffman-coded by the standard library's own coder (raw deflate,
    Huffman only - no searching for repeats, which model weights do not have), a piece at a time so the working stays
    small however large the lane. The research behind it: ZipNN (Hershcovitch et al., 2024) and DFloat11 (Zhang et
    al., NeurIPS 2025) find the exponent of a trained weight highly skewed and code it this way; measured 2026-11-13 on
    the house's own bf16 weights: 32.8 percent smaller, against 33.2 the information bound and 7 for form 3."""
    coder = zlib.compressobj(6, zlib.DEFLATED, -15, 9, zlib.Z_HUFFMAN_ONLY)
    out = [coder.compress(lane[at:at + COUNTED_AT_ONCE].tobytes()) for at in range(0, int(lane.size), COUNTED_AT_ONCE)]
    out.append(coder.flush())
    return b"".join(out)


def _deflate(lane: np.ndarray) -> bytes:
    """Intention: one byte lane packed with full raw deflate (LZ77+Huffman) in bounded pieces - chosen only when
    strictly smaller than as-is, set-group, and Huffman-only (helps sparse, structured, Eye, and XOR-residual lanes)."""
    coder = zlib.compressobj(6, zlib.DEFLATED, -15, 9, zlib.Z_DEFAULT_STRATEGY)
    out = [coder.compress(lane[at:at + COUNTED_AT_ONCE].tobytes()) for at in range(0, int(lane.size), COUNTED_AT_ONCE)]
    out.append(coder.flush())
    return b"".join(out)


def _zipf_lane(lane: np.ndarray) -> bytes:
    """Intention (BUILD_LOG 2252): one lane kept against Zipf's law adjusted to its own median place."""
    from .zipf_lane import pack
    counts = np.zeros(256, dtype=np.int64)
    for at in range(0, int(lane.size), COUNTED_AT_ONCE):
        counts += np.bincount(lane[at:at + COUNTED_AT_ONCE], minlength=256)
    return pack(lane, counts)


def uses_zip(kept) -> bool:
    """Intention (BUILD_LOG 2252): whether a form-5 tensor has a lane kept by the zip coder (kept before 2234) - only
    such a tensor is moved to the warp's own form; one kept against Zipf stays."""
    view = memoryview(kept)
    head_width, count = LANE_HEAD.unpack_from(view, 0)
    at = LANE_HEAD.size
    for _ in range(head_width & ~ROT1_FLAG if count else 0):
        how, length = LANE_HEAD.unpack_from(view, at)
        if how in ZIP_WAYS:
            return True
        at += LANE_HEAD.size + length
    return False


def _lane_ways(lane: np.ndarray) -> list:
    """Intention: the ways one lane can be kept, each as (bytes it takes, how) - the least is the one kept."""
    n = int(lane.size)
    counts = np.zeros(256, dtype=np.int64)
    for at in range(0, n, COUNTED_AT_ONCE):
        counts += np.bincount(lane[at:at + COUNTED_AT_ONCE], minlength=256)
    # Intention (Andrew, 2026-11-19 22:31: "we should not be using zip anywhere we should be using the warps own
    # compression system"; BUILD_LOG 2234): a lane is no longer Huffman- or deflate-coded by the standard library's
    # zip coder when it is packed - only as it is or by its set group; the warp's own compression is form 7. What was
    # kept by those coders before is still read back (Lanes.unpack).
    # Intention (BUILD_LOG 2252; Andrew 2026-11-25 00:19, 08:24): and against Zipf's law adjusted to the lane's own
    # median place (zipf_lane.py) - the warp's own coder; on a trained weight's exponent lane, most of it taken away.
    from .zipf_lane import size_of
    ways = [(n, LANE_AS_IT_IS), (_lane_size(counts, n), LANE_SET_GROUP)]
    if n:
        ways.append((size_of(counts), LANE_ZIPF))
    return ways


def _lanes_plan(raw: np.ndarray, width: int) -> tuple[int, bool, list]:
    """Intention: choose the smallest lane packing (unrotated vs 1-bit sign-exponent rotated for 16/32-bit widths),
    returning `(total_bytes, rotated, [(size, how), ...])`."""
    best = None
    for rot in ((False, True) if width in (2, 4) else (False,)):
        view = _rot_left_1(raw, width) if rot else raw
        lanes = view.reshape(-1, width)
        plan = [min(_lane_ways(np.ascontiguousarray(lanes[:, i]))) for i in range(width)]
        total = LANE_HEAD.size + sum(LANE_HEAD.size + sz for sz, _ in plan)
        if best is None or total < best[0]:
            best = (total, rot, plan)
    return best


def lanes_size(values: np.ndarray) -> int:
    """Intention (BUILD_LOG 1612c): the bytes the lane form would take, exactly, a lane at a time - what an epoch
    measures before it makes the form. Equal to `len(Lanes().pack(values, []))` for every tensor (tested)."""
    arr = np.ascontiguousarray(values)
    width = max(1, int(arr.dtype.itemsize))
    raw = _raw_bytes(arr)
    if int(raw.size) == 0:
        return LANE_HEAD.size
    return _lanes_plan(raw, width)[0]


class Whole:
    """Intention: the tensor's values as they are - nothing leaned on."""

    number = 0

    def pack(self, values: np.ndarray, needs: list) -> bytes:
        """Intention: the bytes kept for this tensor."""
        return np.ascontiguousarray(values).tobytes()

    def unpack(self, kept, dtype: str, shape: tuple, needs: list) -> np.ndarray:
        """Intention: the same values back, bit for bit. Bytes that can be written on are used as they are (the book
        reads each tensor into its own); bytes that cannot are copied, so what is handed back can always be changed."""
        values = np.frombuffer(kept, dtype=np.dtype(dtype)).reshape(shape)
        return values if values.flags.writeable else values.copy()


class SetGroup:
    """Intention (Andrew, 2026-11-11 22:12-22:14): a separation of one set group per byte lane so the rest are kept
    only as how they differ from the set group, bit for bit."""

    number = 3

    def pack(self, values: np.ndarray, needs: list) -> bytes:
        """Intention: split the tensor into byte-width lanes and pack each lane as its set-group byte plus outliers."""
        arr = np.ascontiguousarray(values)
        width = max(1, int(arr.dtype.itemsize))
        raw = _raw_bytes(arr)
        total = int(raw.size)
        if total == 0:
            return struct.pack("<BI", width, 0)
        lanes = raw.reshape(-1, width).T
        parts = [struct.pack("<BI", width, int(lanes.shape[1]))]
        for lane in lanes:
            parts.append(_pack_lane_set_group(np.ascontiguousarray(lane)))
        return b"".join(parts)

    def unpack(self, kept, dtype: str, shape: tuple, needs: list) -> np.ndarray:
        """Intention: reconstruct each byte lane from its set-group byte and outliers, returning the exact tensor."""
        view = memoryview(kept)
        width, count = struct.unpack_from("<BI", view, 0)
        if count == 0:
            return _from_raw_bytes(b"", dtype, shape)
        pos = 5
        lanes = np.empty((width, count), dtype=np.uint8)
        for idx in range(width):
            lane, pos = _unpack_lane_set_group(view, pos, count)
            lanes[idx] = lane
        raw = np.ascontiguousarray(lanes.T).ravel()
        return _from_raw_bytes(raw, dtype, shape)


class Lanes:
    """Intention (BUILD_LOG 1612c; Andrew 2026-11-13 16:59: "get in place the provable best"): a tensor as its byte
    lanes, each kept the least way it can be - as it is, by its set group (form 3's lane), or Huffman-coded. Never more
    than form 3 by more than the few bytes that say how each lane is kept, and on trained weights far less: measured
    2026-11-13 on the house's bf16 weights, 32.8 percent smaller (form 3: 7) and read back about twice as fast."""

    number = 5

    def pack(self, values: np.ndarray, needs: list) -> bytes:
        """Intention: the count of values and their width (with ROT1_FLAG if 1-bit rotation won), then each lane:
        how it is kept, its length, its bytes."""
        arr = np.ascontiguousarray(values)
        width = max(1, int(arr.dtype.itemsize))
        raw = _raw_bytes(arr)
        if int(raw.size) == 0:
            return LANE_HEAD.pack(width, 0)
        _total, rot, plan = _lanes_plan(raw, width)
        view = _rot_left_1(raw, width) if rot else raw
        lanes = view.reshape(-1, width)
        head_width = width | (ROT1_FLAG if rot else 0)
        parts = [LANE_HEAD.pack(head_width, int(lanes.shape[0]))]
        for i, (_size, how) in enumerate(plan):
            lane = np.ascontiguousarray(lanes[:, i])
            body = (lane.tobytes() if how == LANE_AS_IT_IS else
                    _pack_lane_set_group(lane) if how == LANE_SET_GROUP else
                    _zipf_lane(lane) if how == LANE_ZIPF else
                    _huffman(lane) if how == LANE_HUFFMAN else _deflate(lane))
            parts.append(LANE_HEAD.pack(how, len(body)) + body)
        return b"".join(parts)

    def unpack(self, kept, dtype: str, shape: tuple, needs: list) -> np.ndarray:
        """Intention: each lane read back the way it was kept, unrotated if ROT1_FLAG is set, and put together."""
        view = memoryview(kept)
        head_width, count = LANE_HEAD.unpack_from(view, 0)
        rot = bool(head_width & ROT1_FLAG)
        width = head_width & ~ROT1_FLAG
        if count == 0:
            return _from_raw_bytes(b"", dtype, shape)
        out = np.empty((count, width), dtype=np.uint8)
        at = LANE_HEAD.size
        for i in range(width):
            how, length = LANE_HEAD.unpack_from(view, at)
            at += LANE_HEAD.size
            body = view[at:at + length]
            if how == LANE_AS_IT_IS:
                out[:, i] = np.frombuffer(body, dtype=np.uint8)
            elif how == LANE_SET_GROUP:
                out[:, i] = _unpack_lane_set_group(body, 0, count)[0]
            elif how == LANE_ZIPF:
                from .zipf_lane import unpack as zipf_unpack
                out[:, i] = zipf_unpack(body)
            elif how in (LANE_HUFFMAN, LANE_DEFLATE):
                out[:, i] = np.frombuffer(zlib.decompress(body, -15), dtype=np.uint8)
            else:
                raise ValueError(f"unknown lane kind {how}")
            at += length
        flat = out.ravel()
        if rot:
            flat = _rot_right_1(flat, width)
        return _from_raw_bytes(flat, dtype, shape)


class BaseDiff:
    """Intention (Andrew, 2026-11-11 16:03-16:43): a tensor kept as a shared base in `needs[0]` plus its exact
    difference (outliers on their own, or byte-XOR set-group separation)."""

    number = 1

    def pack(self, values: np.ndarray, needs: list) -> bytes:
        """Intention: pack the exact residual against `needs[0]` using whichever representation is smaller."""
        if not needs:
            raise ValueError("BaseDiff requires a base tensor in needs[0]")
        arr = np.ascontiguousarray(values)
        base_raw = _raw_bytes(needs[0])
        val_raw = _raw_bytes(arr)
        if base_raw.size != val_raw.size:
            raise ValueError(f"BaseDiff base byte size {base_raw.size} != target byte size {val_raw.size}")
        xor_bytes = np.bitwise_xor(val_raw, base_raw)
        # Candidate A: byte-lane SetGroup on the XOR residual (where matching bytes are 0x00).
        xor_shaped = xor_bytes.view(arr.dtype).reshape(arr.shape) if val_raw.size else xor_bytes
        cand_lane = b"\x01" + SetGroup().pack(xor_shaped, [])
        # Candidate C: Form 5 (Lanes: Huffman/Deflate + rotation) on the XOR residual when smaller.
        cand_form5 = b"\x02" + Lanes().pack(xor_shaped, [])
        best = cand_form5 if len(cand_form5) < len(cand_lane) else cand_lane
        # Candidate B: element-wise sparse outlier replacement when element width is 1, 2, 4, or 8.
        width = int(arr.dtype.itemsize)
        if width in (1, 2, 4, 8) and val_raw.size > 0:
            u_dtype = np.dtype(f"<u{width}")
            v_u = val_raw.view(u_dtype)
            b_u = base_raw.view(u_dtype)
            diff_mask = v_u != b_u
            num_diff = int(np.count_nonzero(diff_mask))
            idx_dtype = np.uint16 if v_u.size <= 65535 else np.uint32
            indices = np.flatnonzero(diff_mask).astype(idx_dtype)
            outliers = v_u[diff_mask]
            cand_elem = (
                struct.pack("<BBI", 0, width, num_diff)
                + indices.tobytes()
                + outliers.tobytes()
            )
            if len(cand_elem) <= len(best):
                return cand_elem
        return best

    def unpack(self, kept, dtype: str, shape: tuple, needs: list) -> np.ndarray:
        """Intention: combine `needs[0]` with the kept exact difference to restore the tensor bit for bit."""
        if not needs:
            raise ValueError("BaseDiff requires a base tensor in needs[0]")
        view = memoryview(kept)
        submode = int(view[0])
        base_raw = _raw_bytes(needs[0]).copy()
        if submode == 0:
            width, num_diff = struct.unpack_from("<BI", view, 1)
            if num_diff > 0:
                u_dtype = np.dtype(f"<u{width}")
                out_u = base_raw.view(u_dtype)
                idx_dtype = np.uint16 if out_u.size <= 65535 else np.uint32
                pos = 6
                idx_bytes = num_diff * int(np.dtype(idx_dtype).itemsize)
                indices = np.frombuffer(view[pos:pos + idx_bytes], dtype=idx_dtype)
                pos += idx_bytes
                val_bytes = num_diff * width
                outliers = np.frombuffer(view[pos:pos + val_bytes], dtype=u_dtype)
                out_u[indices] = outliers
            return _from_raw_bytes(base_raw, dtype, shape)
        if submode == 1:
            xor_arr = SetGroup().unpack(view[1:], dtype, shape, [])
            xor_raw = _raw_bytes(xor_arr)
            restored = np.bitwise_xor(base_raw, xor_raw)
            return _from_raw_bytes(restored, dtype, shape)
        if submode == 2:
            xor_arr = Lanes().unpack(view[1:], dtype, shape, [])
            xor_raw = _raw_bytes(xor_arr)
            restored = np.bitwise_xor(base_raw, xor_raw)
            return _from_raw_bytes(restored, dtype, shape)
        raise ValueError(f"unknown BaseDiff submode {submode}")


class Chunked:
    """Intention (Andrew, 2026-11-11 16:33-16:43): a tensor as chunks it shares with others in `needs`, plus any
    exact sparse byte fixups when a chunk is close enough."""

    number = 2

    def pack(self, values: np.ndarray, needs: list) -> bytes:
        """Intention: decompose `values` into a sequence of chunk indices referencing `needs` plus exact fixups."""
        if not needs:
            raise ValueError("Chunked requires at least one chunk tensor in needs")
        val_raw = _raw_bytes(values)
        chunk_raws = [_raw_bytes(c) for c in needs]
        chunk_len = int(chunk_raws[0].size)
        if chunk_len <= 0 or any(int(c.size) != chunk_len for c in chunk_raws):
            raise ValueError("all chunks in Chunked needs must have the same positive byte length")
        if int(val_raw.size) % chunk_len != 0:
            raise ValueError(f"tensor byte size {val_raw.size} is not a multiple of chunk byte size {chunk_len}")
        num_chunks = int(val_raw.size) // chunk_len
        # Build lookup from exact chunk bytes first; fall back to nearest chunk in `needs` with sparse fixups.
        exact_map = {c.tobytes(): idx for idx, c in enumerate(chunk_raws)}
        seq = []
        reconstructed = np.empty_like(val_raw)
        for pos in range(num_chunks):
            start = pos * chunk_len
            end = start + chunk_len
            piece = val_raw[start:end]
            key = piece.tobytes()
            if key in exact_map:
                chosen = exact_map[key]
            else:
                # Choose the chunk in `needs` with the fewest differing bytes.
                chosen = min(range(len(chunk_raws)), key=lambda i: int(np.count_nonzero(piece != chunk_raws[i])))
            seq.append(chosen)
            reconstructed[start:end] = chunk_raws[chosen]
        seq_dtype = np.uint8 if len(needs) <= 255 else np.uint16
        seq_bytes = np.asarray(seq, dtype=seq_dtype).tobytes()
        diff_mask = val_raw != reconstructed
        num_fixups = int(np.count_nonzero(diff_mask))
        header = struct.pack("<BHII", 1 if seq_dtype == np.uint16 else 0, num_chunks, chunk_len, num_fixups)
        if num_fixups == 0:
            return header + seq_bytes
        idx_dtype = np.uint16 if val_raw.size <= 65535 else np.uint32
        fix_indices = np.flatnonzero(diff_mask).astype(idx_dtype)
        fix_values = val_raw[diff_mask]
        return header + seq_bytes + fix_indices.tobytes() + fix_values.tobytes()

    def unpack(self, kept, dtype: str, shape: tuple, needs: list) -> np.ndarray:
        """Intention: assemble the chunk sequence from `needs` and apply any exact byte fixups."""
        view = memoryview(kept)
        wide_seq, num_chunks, chunk_len, num_fixups = struct.unpack_from("<BHI", view, 0)[:3] + (
            struct.unpack_from("<I", view, 7)[0],
        )
        pos = 11
        seq_dtype = np.uint16 if wide_seq else np.uint8
        seq_bytes_len = num_chunks * int(np.dtype(seq_dtype).itemsize)
        seq = np.frombuffer(view[pos:pos + seq_bytes_len], dtype=seq_dtype)
        pos += seq_bytes_len
        chunk_raws = [_raw_bytes(c) for c in needs]
        total_bytes = num_chunks * chunk_len
        out = np.empty(total_bytes, dtype=np.uint8)
        for idx, chunk_idx in enumerate(seq):
            start = idx * chunk_len
            out[start:start + chunk_len] = chunk_raws[int(chunk_idx)]
        if num_fixups > 0:
            idx_dtype = np.uint16 if total_bytes <= 65535 else np.uint32
            idx_len = num_fixups * int(np.dtype(idx_dtype).itemsize)
            fix_indices = np.frombuffer(view[pos:pos + idx_len], dtype=idx_dtype)
            pos += idx_len
            fix_values = np.frombuffer(view[pos:pos + num_fixups], dtype=np.uint8)
            out[fix_indices] = fix_values
        return _from_raw_bytes(out, dtype, shape)


class Rows:
    """Intention (Andrew, 2026-11-11 17:59: "The machinery for tensors is not made for these compressed forms ...
    making our own to try to take advantage of its dehydrated form"; 2026-11-13 10:06: "build something for that
    just to have something in place"): a tensor of two or more dimensions kept as its DISTINCT ROWS, each once, and
    where each goes. A row is everything under one place of the first dimension (a node's weights in a layer, a
    token's vector in a table, a filter). Read back bit for bit; and `parts` gives the distinct rows and the places
    as they are kept, which is what the small arithmetic works on (small_math/) - a repeated row is worked once."""

    number = 4
    HEAD = struct.Struct("<IIB")
    WIDE = {1: np.uint8, 2: np.uint16, 4: np.uint32}

    def pack(self, values: np.ndarray, needs: list) -> bytes:
        """Intention: how many rows, how many distinct, which distinct row each one is, then the distinct rows."""
        arr = np.ascontiguousarray(values)
        if arr.ndim < 2 or arr.size == 0:
            raise ValueError("Rows keeps a tensor of two or more dimensions with something in it")
        rows = int(arr.shape[0])
        raw = arr.view(np.uint8).reshape(rows, -1)
        met, where = distinct_rows(raw)
        wide = 1 if len(met) <= 1 << 8 else 2 if len(met) <= 1 << 16 else 4
        return (self.HEAD.pack(rows, len(met), wide) + where.astype(self.WIDE[wide]).tobytes()
                + np.ascontiguousarray(raw[met]).tobytes())

    def parts(self, kept, dtype: str, shape: tuple) -> tuple:
        """Intention: (the distinct rows, which of them each row is) as they are kept - nothing made whole."""
        view = memoryview(kept)
        rows, many, wide = self.HEAD.unpack_from(view, 0)
        if rows != int(shape[0]):
            raise ValueError(f"Rows kept {rows} rows for a tensor of {shape[0]}")
        start = self.HEAD.size
        where = np.frombuffer(view[start:start + rows * wide], dtype=self.WIDE[wide])
        distinct = np.frombuffer(view[start + rows * wide:], dtype=np.dtype(dtype)).reshape((many,) + tuple(shape[1:]))
        return distinct, where

    def unpack(self, kept, dtype: str, shape: tuple, needs: list) -> np.ndarray:
        """Intention: every row put back in its place - the same tensor, bit for bit, and its own to change."""
        distinct, where = self.parts(kept, dtype, shape)
        return np.ascontiguousarray(distinct[where]).reshape(shape)


class Picture:
    """Intention (BUILD_LOG 1652c; Andrew 2026-11-14 23:42: "Then we need to adapt it to adapt it to everything"): a
    picture the pictures book keeps as its PNG file's bytes (one byte tensor) kept instead as what the PNG is made of -
    its chunks, how its stream was made, and its picture as filtered rows or as lossless WebP pixels, whichever is
    smaller (warp2/corpus/kinds/png.py) - giving back the very bytes. Measured on the warp's pictures (2026-11-15):
    0.31-0.74 of the file. A PNG whose stream no recipe makes again does not fit (`fits` says so before anything is
    made). What was learned (which recipes made the streams, which picture form won) is kept while the process runs."""

    number = 6

    def __init__(self) -> None:
        """Intention: what this process has learned of the pictures, and the one picture last made (kept so the book's
        upgrade does not make it a second time)."""
        self.learned = None
        self._last = (b"", b"")

    def fits(self, values: np.ndarray, current_bytes: int) -> bool:
        """Intention: whether this byte tensor is a PNG this form keeps smaller than `current_bytes`; what it made is
        held for `pack`, which the book's upgrade calls next."""
        raw = np.ascontiguousarray(values).view(np.uint8).tobytes()
        if raw[:len(PNG_MARK)] != PNG_MARK:
            return False
        kept = self._made(raw)
        return kept is not None and len(kept) < int(current_bytes)

    def _made(self, raw: bytes):
        """Intention: the PNG made into its kept form (None when it does not fit), learned from as it goes."""
        from warp2.corpus.kinds.choose import Learned
        from warp2.corpus.kinds.png import Png
        digest = hashlib.sha256(raw).digest()
        if self._last[0] == digest:
            return self._last[1]
        if self.learned is None:
            self.learned = Learned(None)
        began = time.perf_counter()
        got = Png().keep(raw, self.learned.hints(".png"))
        kept = got[0] if got is not None else None
        self.learned.noted(".png", {Png.number: None if kept is None else len(kept)},
                           Png.number if kept is not None else None, len(raw), time.perf_counter() - began,
                           {Png.number: got[1]} if got is not None else {})
        self._last = (digest, kept)
        return kept

    def pack(self, values: np.ndarray, needs: list) -> bytes:
        """Intention: the kept form of the PNG these bytes are; a tensor that is not one this form makes again is said
        (the epochs ask `fits` first, so the book is never handed one)."""
        kept = self._made(np.ascontiguousarray(values).view(np.uint8).tobytes())
        if kept is None:
            raise ValueError("not a PNG whose stream can be made again")
        return kept

    def unpack(self, kept, dtype: str, shape: tuple, needs: list) -> np.ndarray:
        """Intention: the PNG file's very bytes again, as the byte tensor they were kept as."""
        from warp2.corpus.kinds.png import Png
        return _from_raw_bytes(Png().back(kept), dtype, shape)


# Intention (BUILD_LOG 2234): the head of a tensor kept in form 7 - whether it is kept as its difference from a base
# (in `needs`), the width of its values (one byte lane each), and how many values.
OWN_HEAD = struct.Struct("<BIQ")
OWN_LANE = struct.Struct("<Q")


def _own_coder():
    """Intention: the warp's own compression (warp2/corpus/kinds/pieces.py - the pieces book with its miner): a part
    kept in the pieces book's form when that is smaller, else as it is, one byte in front saying which."""
    from warp2.corpus.kinds.pieces import opened, squeezed
    return squeezed, opened


class Own:
    """Intention (Andrew, 2026-11-24 12:52: "It should be useing the warps internal form of compression and it should
    be mining better forms for things. It should be an entire system"; BUILD_LOG 2234): form 7 - a tensor's byte
    lanes, each kept by the warp's own compression (the pieces book, which mines as it keeps, in the time the turn
    has left). With a base in `needs` - an earlier version of the same weights - what is kept is the difference
    from the base (bit for bit, exclusive-or), which for a version saved again is mostly nought. Never bigger than
    the lanes as they are by more than a byte a lane and the head. In place of form 5's zip-style coder for new
    upgrades: form 5 stays readable for what it already holds."""

    number = 7

    def pack(self, values: np.ndarray, needs: list) -> bytes:
        """Intention: the head, then each lane's kept length and its kept bytes."""
        squeezed, _opened = _own_coder()
        raw = _raw_bytes(np.ascontiguousarray(values))
        based = bool(needs)
        if based:
            base = _raw_bytes(np.ascontiguousarray(needs[0]))
            if int(base.size) != int(raw.size):
                raise ValueError("a base for form 7 must be the same size as the tensor")
            raw = np.bitwise_xor(raw, base)
        width = max(1, int(np.dtype(values.dtype).itemsize))
        if int(raw.size) % width:
            width = 1
        lanes = raw.reshape(-1, width) if int(raw.size) else raw.reshape(0, width)
        parts = [OWN_HEAD.pack(int(based), width, int(lanes.shape[0]))]
        for i in range(width):
            body = squeezed(np.ascontiguousarray(lanes[:, i]).tobytes())
            parts.append(OWN_LANE.pack(len(body)) + body)
        return b"".join(parts)

    def unpack(self, kept, dtype: str, shape: tuple, needs: list) -> np.ndarray:
        """Intention: each lane given back by the warp's own compression, put together, the base put back."""
        _squeezed, opened = _own_coder()
        view = memoryview(kept)
        based, width, count = OWN_HEAD.unpack_from(view, 0)
        at = OWN_HEAD.size
        out = np.empty((count, width), dtype=np.uint8)
        for i in range(width):
            (length,) = OWN_LANE.unpack_from(view, at)
            at += OWN_LANE.size
            out[:, i] = np.frombuffer(opened(bytes(view[at:at + length])), dtype=np.uint8)
            at += length
        flat = out.ravel()
        if based:
            flat = np.bitwise_xor(flat, _raw_bytes(np.ascontiguousarray(needs[0])))
        return _from_raw_bytes(flat, dtype, shape)


class Forms:
    """Intention: the forms by their number; a number nobody knows is said, never guessed at."""

    def __init__(self) -> None:
        """Intention: the forms in use."""
        self.known = {
            Whole.number: Whole(),
            BaseDiff.number: BaseDiff(),
            Chunked.number: Chunked(),
            SetGroup.number: SetGroup(),
            Rows.number: Rows(),
            Lanes.number: Lanes(),
            Picture.number: Picture(),
            Own.number: Own(),
        }
        self.custom = set()

    def add(self, form) -> None:
        """Intention: a new form joins under its own number; a number already taken is refused."""
        if form.number == Whole.number or form.number in self.custom:
            raise ValueError(f"form {form.number} is already {type(self.known[form.number]).__name__}")
        self.known[form.number] = form
        self.custom.add(form.number)

    def of(self, number: int):
        """Intention: the form for a number."""
        if int(number) not in self.known:
            raise KeyError(f"no form {number} is known here: this book was written by newer code")
        return self.known[int(number)]
