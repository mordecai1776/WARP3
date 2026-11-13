# WARP2/projects/behemoth_eye/eye/held_small/forms.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/held_small/forms.py
#  Used by   : eye/held_small/book.py (TensorBook - every tensor is packed
#              and read through its form), eye/held_small/epochs.py,
#              eye/held_small/tests/.
#  Uses      : numpy, struct.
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
#  User intention (Andrew, 2026-11-11 16:03-22:25): a tensor as a shared base
#    plus exact difference, shared chunks, and set-group separation judged by
#    time and byte gain. BUILD_LOG 1535; BUILD_LOG 1547; BUILD_LOG 1581.
# ============================================================================
"""The forms a tensor can be kept in: exact packing and reading back, by number."""
from __future__ import annotations

import struct
import numpy as np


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
            if len(cand_elem) <= len(cand_lane):
                return cand_elem
        return cand_lane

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


class Forms:
    """Intention: the forms by their number; a number nobody knows is said, never guessed at."""

    def __init__(self) -> None:
        """Intention: the forms in use."""
        self.known = {
            Whole.number: Whole(),
            BaseDiff.number: BaseDiff(),
            Chunked.number: Chunked(),
            SetGroup.number: SetGroup(),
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
