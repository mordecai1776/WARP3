# WARP2/projects/behemoth_eye/eye/held_small/epochs.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/held_small/epochs.py
#  Used by   : warp2/house/held_small/keep.py (KeepAll),
#              warp2/work/side/keep_kg_small.py,
#              eye/held_small/tests/.
#  Uses      : eye/held_small/{book,forms}.py; numpy, time.
#  Description:
#    EPOCH-BASED TENSOR SEPARATION JUDGED BY TIME AND GAIN. Per Andrew's
#    design (2026-11-11 16:03-22:25):
#      - Separations happen in epochs bounded by memory (`max_tensors`,
#        `max_bytes`) and time (`time_budget_s`).
#      - Each epoch inspects kept tensors in the TensorBook and measures
#        candidate forms:
#          * Form 3 (SetGroup): dominant set-group byte per lane + outliers
#          * Form 2 (Chunked): deduplicated shared sub-tensor chunks + fixups
#          * Form 1 (BaseDiff): shared base tensor (existing peer or system-made
#            group-mode resolution base) + exact sparse/XOR difference
#          * Fractal multi-level separation: base or chunk tensors in `needs`
#            are themselves separated into SetGroup when that gains bytes.
#      - Time and byte gain is the judge: a candidate is kept only when its net
#        bytes (including any new base/chunk tensors added to the book) are
#        strictly smaller than before AND it reads back bit-for-bit identical.
#  User intention (Andrew, 2026-11-11 22:02-22:25): "They happen in epochs ...
#    And time and gain is the judge ... Wait this is fractal". BUILD_LOG 1581.
# ============================================================================
"""Epoch-based tensor separation search judged by time and byte gain, bit-for-bit exact."""
from __future__ import annotations

import time
import numpy as np

from .book import COLUMNS, TensorBook, tag_of
from .forms import BaseDiff, Chunked, SetGroup


def _exact_match(a: np.ndarray, b: np.ndarray) -> bool:
    """Intention: whether two arrays have the exact same dtype, shape, and raw bit pattern."""
    if a.dtype != b.dtype or a.shape != b.shape:
        return False
    return np.ascontiguousarray(a).view(np.uint8).tobytes() == np.ascontiguousarray(b).view(np.uint8).tobytes()


def make_group_base(tensors: list[np.ndarray]) -> np.ndarray:
    """Intention (Andrew, 2026-11-11 16:17-16:28): create a shared base tensor down to a point of resolution from a
    group of same-shape tensors by taking the per-position byte mode (the set group across the cohort)."""
    first = np.ascontiguousarray(tensors[0])
    stacked = np.stack([np.ascontiguousarray(t).view(np.uint8).ravel() for t in tensors], axis=0)
    # Vectorized mode across the cohort for each byte position:
    rows, cols = stacked.shape
    if rows == 1:
        return first.copy()
    # Compare pairwise matches across rows to pick the value with highest frequency at each byte position.
    best_vals = stacked[0].copy()
    best_counts = np.ones(cols, dtype=np.int32)
    for r in range(rows):
        cand = stacked[r]
        counts = np.sum(stacked == cand, axis=0)
        better = counts > best_counts
        best_vals[better] = cand[better]
        best_counts[better] = counts[better]
    return np.frombuffer(best_vals.tobytes(), dtype=first.dtype).reshape(first.shape).copy()


class ModelSeparationEpochs:
    """Intention: run bounded separation epochs on a TensorBook, judging every candidate by time and byte gain."""

    def __init__(self, book: TensorBook, max_tensors: int = 64, time_budget_s: float = 2.0) -> None:
        """Intention: configure the book and per-epoch memory/time bounds."""
        self.book = book
        self.max_tensors = max(1, int(max_tensors))
        self.time_budget_s = max(0.05, float(time_budget_s))

    def _try_set_group(self, tag: bytes, values: np.ndarray, current_bytes: int) -> dict | None:
        """Intention: test Form 3 (SetGroup) on one tensor and upgrade if it gains bytes and verifies bit-for-bit."""
        began = time.perf_counter()
        form = SetGroup()
        packed = form.pack(values, [])
        if len(packed) >= current_bytes:
            return None
        unpacked = form.unpack(packed, values.dtype.str, values.shape, [])
        if not _exact_match(values, unpacked):
            return None
        row = self.book.upgrade(tag, SetGroup.number, ())
        if row is None:
            return None
        elapsed = max(1e-6, time.perf_counter() - began)
        gain = current_bytes - int(row[3])
        return {"form": SetGroup.number, "gain_bytes": gain, "seconds": round(elapsed, 6)}

    def _try_chunked(self, tag: bytes, values: np.ndarray, current_bytes: int) -> dict | None:
        """Intention: test Form 2 (Chunked) when a tensor has repeated blocks or chunks shared in the book."""
        raw = np.ascontiguousarray(values).view(np.uint8).ravel()
        total = int(raw.size)
        if total < 64:
            return None
        began = time.perf_counter()
        # Pick a chunk size dividing `total` into 4..32 pieces.
        chunk_len = 0
        for parts in (16, 8, 4):
            if total % parts == 0 and (total // parts) >= 16:
                chunk_len = total // parts
                break
        if chunk_len <= 0:
            return None
        num_chunks = total // chunk_len
        pieces = [raw[i * chunk_len:(i + 1) * chunk_len] for i in range(num_chunks)]
        unique_map: dict[bytes, np.ndarray] = {}
        for p in pieces:
            key = p.tobytes()
            if key not in unique_map:
                unique_map[key] = p.copy()
        if len(unique_map) >= num_chunks:
            return None
        unique_chunks = list(unique_map.values())
        form = Chunked()
        packed = form.pack(values, unique_chunks)
        new_chunk_bytes = sum(
            int(c.size) for c in unique_chunks if not self.book.has(tag_of(c))
        )
        if len(packed) + new_chunk_bytes >= current_bytes:
            return None
        unpacked = form.unpack(packed, values.dtype.str, values.shape, unique_chunks)
        if not _exact_match(values, unpacked):
            return None
        need_tags = tuple(self.book.put(c) for c in unique_chunks)
        # Fractal step: try SetGroup on each newly stored chunk as well.
        chunk_saved = 0
        for c_tag, c_arr in zip(need_tags, unique_chunks):
            c_row = self.book.where(c_tag)
            if c_row is not None and int(c_row[6]) == 0:
                sub = self._try_set_group(c_tag, c_arr, int(c_row[3]))
                if sub is not None:
                    chunk_saved += int(sub["gain_bytes"])
        row = self.book.upgrade(tag, Chunked.number, need_tags)
        if row is None:
            return None
        elapsed = max(1e-6, time.perf_counter() - began)
        gain = current_bytes - (int(row[3]) + max(0, new_chunk_bytes - chunk_saved))
        return {"form": Chunked.number, "gain_bytes": max(1, gain), "seconds": round(elapsed, 6)}

    def _try_group_base_diff(self, group_rows: list[tuple]) -> dict:
        """Intention: test Form 1 (BaseDiff) across a cohort of same-shape, same-dtype tensors using either an
        existing member or a synthesized group-mode base, plus fractal SetGroup on the base itself."""
        upgraded = 0
        gain_bytes = 0
        began = time.perf_counter()
        if len(group_rows) < 2:
            return {"upgraded": 0, "gain_bytes": 0, "seconds": 0.0}
        tensors = []
        tags = []
        sizes = []
        for row in group_rows:
            t_tag = bytes(row[0])
            arr = self.book.at(tuple(row))
            tensors.append(arr)
            tags.append(t_tag)
            sizes.append(int(row[3]))
        base_arr = make_group_base(tensors)
        base_tag = tag_of(base_arr)
        base_already = self.book.has(base_tag)
        form = BaseDiff()
        planned = []
        total_before = 0
        total_after = 0 if base_already else int(base_arr.nbytes)
        for t_tag, arr, cur_size in zip(tags, tensors, sizes):
            if t_tag == base_tag:
                continue
            packed = form.pack(arr, [base_arr])
            if len(packed) < cur_size:
                unpacked = form.unpack(packed, arr.dtype.str, arr.shape, [base_arr])
                if _exact_match(arr, unpacked):
                    planned.append((t_tag, cur_size, len(packed)))
                    total_before += cur_size
                    total_after += len(packed)
        if not planned or total_after >= total_before:
            return {"upgraded": 0, "gain_bytes": 0, "seconds": round(time.perf_counter() - began, 6)}
        stored_base_tag = self.book.put(base_arr)
        # Fractal step: compress the shared base itself with SetGroup if that gains even more bytes.
        base_row = self.book.where(stored_base_tag)
        base_saved = 0
        if base_row is not None and int(base_row[6]) == 0:
            sub = self._try_set_group(stored_base_tag, base_arr, int(base_row[3]))
            if sub is not None:
                base_saved = int(sub["gain_bytes"])
        for t_tag, cur_size, _packed_len in planned:
            if t_tag == stored_base_tag:
                continue
            row = self.book.upgrade(t_tag, BaseDiff.number, (stored_base_tag,))
            if row is not None:
                upgraded += 1
                gain_bytes += cur_size - int(row[3])
        net_gain = gain_bytes - (0 if base_already else max(0, int(base_arr.nbytes) - base_saved))
        return {
            "upgraded": upgraded,
            "gain_bytes": max(0, net_gain),
            "seconds": round(time.perf_counter() - began, 6),
        }

    def run_epoch(self) -> dict:
        """Intention: run one bounded separation epoch over the book, returning measured time and byte gains."""
        started = time.perf_counter()
        rows = self.book.index.execute(
            f"SELECT {COLUMNS} FROM tensor WHERE form = 0 ORDER BY bytes DESC LIMIT ?",
            (self.max_tensors,),
        ).fetchall()
        inspected = 0
        upgraded = 0
        gain_bytes = 0
        by_form = {BaseDiff.number: 0, Chunked.number: 0, SetGroup.number: 0}
        # Group same-(dtype, shape) tensors for cohort BaseDiff evaluation first.
        cohorts: dict[tuple[str, str], list[tuple]] = {}
        for row in rows:
            if int(row[3]) >= 32:
                cohorts.setdefault((str(row[4]), str(row[5])), []).append(tuple(row))
        for key, group in cohorts.items():
            if time.perf_counter() - started >= self.time_budget_s:
                break
            if len(group) >= 2:
                res = self._try_group_base_diff(group)
                if res["upgraded"] > 0:
                    upgraded += int(res["upgraded"])
                    gain_bytes += int(res["gain_bytes"])
                    by_form[BaseDiff.number] += int(res["upgraded"])
        # Now evaluate remaining Form-0 tensors individually for Chunked and SetGroup.
        for row in rows:
            if time.perf_counter() - started >= self.time_budget_s:
                break
            tag = bytes(row[0])
            fresh = self.book.where(tag)
            if fresh is None or int(fresh[6]) != 0:
                continue
            cur_bytes = int(fresh[3])
            if cur_bytes < 16:
                continue
            inspected += 1
            values = self.book.at(tuple(fresh))
            ch = self._try_chunked(tag, values, cur_bytes)
            if ch is not None:
                upgraded += 1
                gain_bytes += int(ch["gain_bytes"])
                by_form[Chunked.number] += 1
                continue
            sg = self._try_set_group(tag, values, cur_bytes)
            if sg is not None:
                upgraded += 1
                gain_bytes += int(sg["gain_bytes"])
                by_form[SetGroup.number] += 1
        elapsed = round(max(1e-6, time.perf_counter() - started), 4)
        return {
            "inspected": inspected,
            "upgraded": upgraded,
            "gain_bytes": gain_bytes,
            "by_form": by_form,
            "seconds": elapsed,
            "gain_per_second": round(gain_bytes / elapsed, 2),
        }
