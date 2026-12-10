# WARP3/projects/behemoth_eye/eye/made_of/runs.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/made_of/runs.py
#  Used by   : eye/made_of/sound_changes.py (SoundForm, SoundChangeMap), eye/made_of/array_changes.py (ArrayForm,
#              ArrayChangeMap), eye/made_of/picture_changes.py (PictureForm, PictureChangeMap - and so each frame of a
#              video, video_changes.py); eye/made_of/tests/test_a_long_run_of_one_value_is_kept_as_a_run.py.
#  Uses      : warp2/tags/dehydrated/ratio_set.py (kept, back - each number by its rank, most used shortest);
#              numpy; (stdlib) struct.
#  Description:
#    A LONG RUN OF ONE VALUE KEPT AS ONE RUN. The change forms write every change by the shortest code its share
#    earns, and no code is shorter than one bit - so a quiet stretch of a sound, a flat sky, a still part of a
#    video cost a bit a sample however long they are (measured: 100,000 noughts, 12,523 bytes; a mostly silent
#    clip did worse than zip). Here the changes are written both ways - each change, or each run as its value and
#    how long it lasts - and the smaller is kept, with one byte saying which. The numbers decide; nothing is set.
#    Both read back to the very same changes.
#  User intention (Andrew, 2026-12-06 17:25): "Anything that repeats we need to do the same for other modalities
#    while keeping their structures". (2026-12-09 14:44): "continue".
# ============================================================================
"""Changes written as each change or as runs - whichever is smaller - and read back exactly."""
from __future__ import annotations

import struct

import numpy as np

# Intention: the byte that says how the changes were written.
EACH, AS_RUNS = 0, 1
# Intention: how many bytes the runs' values take, so their lengths can be read after them.
SPLIT = struct.Struct("<I")


class Runs:
    """Intention: a row of numbers as runs (the value, and how many times it comes) - and back."""

    @staticmethod
    def of(values: np.ndarray) -> tuple:
        """Intention: each run's value and its length less one (a run is at least one long)."""
        values = np.asarray(values, dtype=np.int64).ravel()
        if not values.size:
            return values, values
        starts = np.flatnonzero(np.concatenate(([True], values[1:] != values[:-1])))
        lengths = np.diff(np.concatenate((starts, [values.size])))
        return values[starts], lengths - 1

    @staticmethod
    def back(values, less_one) -> np.ndarray:
        """Intention: the row again - each value as many times as its run was long."""
        return np.repeat(np.asarray(values, dtype=np.int64), np.asarray(less_one, dtype=np.int64) + 1)


def packed(changes) -> bytes:
    """Intention: the changes written each way, and the smaller kept, its way said in its first byte."""
    from warp2.tags.dehydrated.ratio_set import kept
    flat = np.asarray(changes, dtype=np.int64).ravel()
    each = bytes([EACH]) + kept(flat.tolist())
    values, less_one = Runs.of(flat)
    head = kept(values.tolist())
    runs = bytes([AS_RUNS]) + SPLIT.pack(len(head)) + head + kept(less_one.tolist())
    return runs if len(runs) < len(each) else each


def unpacked(form: bytes) -> np.ndarray:
    """Intention: the changes, exactly, from what packed wrote."""
    from warp2.tags.dehydrated.ratio_set import back
    way, rest = form[0], bytes(form[1:])
    if way == EACH:
        return np.asarray(back(rest), dtype=np.int64)
    if way != AS_RUNS:
        raise ValueError(f"changes written an unknown way ({way})")
    (size,) = SPLIT.unpack_from(rest, 0)
    start = SPLIT.size
    return Runs.back(back(rest[start:start + size]), back(rest[start + size:]))
