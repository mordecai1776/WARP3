# WARP3/projects/behemoth_eye/eye/made_of/array_changes.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/made_of/array_changes.py
#  Used by   : eye/heads/array_changes_reader.py (the Eye's door for a video and a 3-D volume as their changes);
#              made_of/tests/test_any_array_is_kept_smaller_as_its_changes.py; state/diagnostics/kg45/video_sizes.py.
#  Uses      : eye/made_of/runs.py (packed, unpacked - a long run of one value kept as one run, BUILD_LOG 2831);
#              warp2/tags/dehydrated/ratio_set.py (kept, back - by rank, as text, pictures and sounds);
#              eye/made_of/picture_changes.py (BytesSmaller); eye/made_of/size_check.py (NotSmallerThanRaw); numpy.
#  Description:
#    ANY WHOLE-NUMBER ARRAY KEPT SMALLER AS WHAT CHANGES, ALONG EVERY ONE OF ITS OWN AXES - a video (channels,
#    rows, columns, frames), a 3-D volume (channels, depth, rows, columns), or anything of any number of axes. As a
#    sound is kept as its changes along time (sound_changes.py), each channel here is kept as its changes taken
#    along each axis in turn, each axis choosing how many times: it goes on only while one more taking makes the
#    changes smaller (no set number), so an axis along which nothing repeats (frames a second apart) is left alone
#    and one along which everything flows (along a row) is used. All in the array's own whole numbers, wrapping at
#    its width - nothing rounded, and taking changes along several axes is the same whatever the order, so it reads
#    back to the very number by adding up along the same axes. Each different change is kept once, most used first
#    (ratio_set). The form keeps the array's own shape and number type; what is needed to put it back - how many
#    times each axis of each channel was taken, and the sign - is in the form and is given with the changes.
#    A form not smaller than the raw array is refused (NotSmallerThanRaw), never handed on.
#  User intention (Andrew, 2026-12-08 23:47): "We need to set dehydration as a universal input"; 2026-12-09 10:28 "Do
#    the things still waiting" (video and 3-D); 2026-12-06 17:25 "Anything that repeats we need to do the same for other
#    modalities while keeping their structures".
# ============================================================================
"""Any whole-number array as its changes along its own axes, each different change kept once, read back exactly."""
from __future__ import annotations

import struct

import numpy as np

# Intention: the form's head - how many axes after the channel axis, bytes a number, signed; then the channels and
# each axis's size (4 bytes each), then how many times each channel's changes were taken along each axis (1 byte).
HEAD = struct.Struct("<BBB")
SIZE = struct.Struct("<I")


class AlongAxes:
    """Intention: a channel's changes taken along its axes, each axis its own count of times, wrapping - and back."""

    @staticmethod
    def of(values: np.ndarray, times: list, wrap: int) -> np.ndarray:
        """Intention: the changes - along each axis its count of times, the first point counted from nought."""
        out = values
        for axis, count in enumerate(times):
            for _ in range(int(count)):
                out = np.diff(out, axis=axis, prepend=0) % wrap
        return out

    @staticmethod
    def back(changes: np.ndarray, times: list, wrap: int) -> np.ndarray:
        """Intention: the numbers again - added up along each axis as many times as the changes were taken."""
        out = changes
        for axis, count in reversed(list(enumerate(times))):
            for _ in range(int(count)):
                out = np.cumsum(out, axis=axis) % wrap
        return out


class AxisTimes:
    """Intention: how many times each axis of a channel is taken - axis by axis, going on along one only while one
    more taking makes the changes smaller (how far each is from nought, either way)."""

    @staticmethod
    def size(changes: np.ndarray, wrap: int) -> float:
        """Intention: how far the changes are from nought on the whole, a change past half the wrap read as below."""
        half = wrap // 2
        return float(np.abs(np.where(changes >= half, changes - wrap, changes)).mean()) if changes.size else 0.0

    @classmethod
    def chosen(cls, values: np.ndarray, wrap: int) -> list:
        """Intention: the counts the channel itself chooses, one an axis."""
        times = [0] * values.ndim
        best = cls.size(values, wrap)
        for axis in range(values.ndim):
            while True:
                trial = times[:axis] + [times[axis] + 1] + times[axis + 1:]
                again = cls.size(AlongAxes.of(values, trial, wrap), wrap)
                if again >= best:
                    break
                times, best = trial, again
        return times


class ArrayForm:
    """Intention: an array written as its head and its changes kept by rank, and read back from that alone."""

    @staticmethod
    def shaped(array) -> np.ndarray:
        """Intention: channels first, whole numbers only; fractions are refused by name."""
        array = np.asarray(array)
        if array.dtype.kind not in "iu":
            raise ValueError(f"only whole-number arrays are kept this way, not {array.dtype}")
        if array.ndim < 2:
            raise ValueError("an array is given channels first, then at least one axis")
        return array

    @classmethod
    def write(cls, array) -> bytes:
        """Intention: the form - read back here before it is given, so one that would not come back is never handed on."""
        from .runs import packed
        shaped = cls.shaped(array)
        width, axes = shaped.dtype.itemsize, shaped.ndim - 1
        wrap = 1 << (8 * width)
        values = shaped.view(np.dtype(f"u{width}")).astype(np.int64)
        times = [AxisTimes.chosen(values[c], wrap) for c in range(shaped.shape[0])]
        changes = np.concatenate([AlongAxes.of(values[c], times[c], wrap).ravel() for c in range(shaped.shape[0])])
        head = HEAD.pack(axes, width, int(shaped.dtype.kind == "i")) + b"".join(SIZE.pack(n) for n in shaped.shape)
        form = head + bytes(count for each in times for count in each) + packed(changes)
        if not np.array_equal(cls.read(form), shaped):
            raise ValueError("an array did not read back the same from its changes; it was not kept")
        return form

    @staticmethod
    def parts(form: bytes) -> tuple:
        """Intention: (shape, width, signed, times a channel, the changes as unsigned numbers) from the form."""
        from .runs import unpacked
        axes, width, signed = HEAD.unpack_from(form, 0)
        at = HEAD.size
        shape = tuple(SIZE.unpack_from(form, at + SIZE.size * k)[0] for k in range(axes + 1))
        at += SIZE.size * (axes + 1)
        flat = list(form[at:at + shape[0] * axes])
        times = [flat[c * axes:(c + 1) * axes] for c in range(shape[0])]
        changes = unpacked(form[at + shape[0] * axes:]).reshape(shape)
        return shape, width, signed, times, changes

    @classmethod
    def read(cls, form: bytes) -> np.ndarray:
        """Intention: the array, exactly, from its form alone."""
        shape, width, signed, times, changes = cls.parts(form)
        return ArrayChangeMap.array(changes.astype(np.dtype(f"u{width}")).view(np.dtype(f"i{width}")),
                                    {"times": times, "signed": signed})


class ArrayChangeMap:
    """Intention: what the Eye is given of an array - its changes, signed in its own width, in its own shape - with
    what puts it back (each channel's times along each axis, and the sign); a form not smaller is refused."""

    @staticmethod
    def of(form: bytes) -> tuple:
        """Intention: (the changes in the array's own shape, {"times": [...], "signed": 0 or 1}) after the size check."""
        from .picture_changes import BytesSmaller
        from .size_check import NotSmallerThanRaw
        shape, width, signed, times, changes = ArrayForm.parts(form)
        check = BytesSmaller.of(int(np.prod(shape)) * width, len(form))
        if not check["smaller"]:
            raise NotSmallerThanRaw(f"an array form of {check['share']} of its raw bytes is not a dehydrated form")
        return changes.astype(np.dtype(f"u{width}")).view(np.dtype(f"i{width}")), {"times": times, "signed": int(signed)}

    @staticmethod
    def array(changes: np.ndarray, kept: dict) -> np.ndarray:
        """Intention: the array again, exactly, from only the changes and their record."""
        width = changes.dtype.itemsize
        wrap = 1 << (8 * width)
        unsigned = changes.view(np.dtype(f"u{width}")).astype(np.int64)
        rows = np.stack([AlongAxes.back(unsigned[c], kept["times"][c], wrap) for c in range(changes.shape[0])])
        return rows.astype(np.dtype(f"u{width}")).view(np.dtype(f"{'i' if kept['signed'] else 'u'}{width}"))


def dehydrated(array) -> bytes:
    """Intention: the array's form, only when it passes the size check; otherwise refused by name, never handed on."""
    from .picture_changes import BytesSmaller
    from .size_check import NotSmallerThanRaw
    shaped = ArrayForm.shaped(array)
    form = ArrayForm.write(shaped)
    check = BytesSmaller.of(shaped.nbytes, len(form))
    if not check["smaller"]:
        raise NotSmallerThanRaw(f"an array's change form is {check['share']} of its raw bytes - not smaller, so not "
                                f"a dehydrated form")
    return form
