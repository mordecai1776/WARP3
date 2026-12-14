# WARP3/projects/behemoth_eye/eye/made_of/picture_changes.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/made_of/picture_changes.py
#  Used by   : projects/behemoth_eye/eye/made_of/tests/test_a_picture_is_kept_smaller_as_its_changes.py;
#              eye/heads/picture_changes_reader.py (ChangeMap - what the Eye is given of a picture).
#              Next: the picture lessons (warp2/work/side/media_lessons.py), once a learning test shows the Eye
#              improves on this form (Andrew 2026-12-06 16:24: "a steady line of improvement. That is our goal post").
#  Uses      : eye/made_of/runs.py (packed, unpacked - a long run of one value kept as one run, BUILD_LOG 2831);
#              warp2/tags/dehydrated/ratio_set.py (kept, back - numbers kept by their rank, most used shortest, the
#              same coding the text's dehydrated form uses); eye/made_of/size_check.py (NotSmallerThanRaw - the one
#              refusal every form gives when it is not smaller, BUILD_LOG 2755); numpy.
#  Description:
#    A PICTURE KEPT SMALLER AS WHAT CHANGES, THE WAY TEXT IS KEPT AS WHAT REPEATS. Raw pixels hardly ever repeat;
#    what repeats in a picture is how it CHANGES from what was already seen. So each value is guessed from its
#    neighbours above, to the left and above-left - the picture's own edges choose which neighbour to trust (the
#    median edge guess) - and only the difference from the guess is kept. The differences of one point's channels
#    are one number; each different number is kept once, most used first, and every point is written as its place
#    in that order by the shortest code its share earns (ratio_set.py, as text is). It reads back to the very byte.
#    The form keeps the picture's own shape: its rows, its columns, its channels. Measured 2026-12-06 on 24 of the
#    warp's curated pictures: the best this coding can reach is 0.39 of the raw bytes (PNG 0.46); raw patches joined
#    two by two, as text is, reached 0.83 at best, so the joining is not used for pictures.
#    A picture is only called dehydrated when its form is smaller than its raw bytes (`BytesSmaller`, the same rule
#    size_check.py holds the web-tag forms to, counted here on the finished bytes, since this form is all bytes).
#    Reading back goes along the picture's diagonals: every point of one diagonal depends only on points of the
#    diagonals before it, so each diagonal is worked out at once.
#    Both ways are worked a band of rows at a time (BUILD_LOG 2928): a very large picture is never held as many
#    full-size working copies at once, and the numbers are the same as working the whole picture at once.
#  User intention (Andrew, 2026-12-06 17:25): "Anything that repeats we need to do the same for other modalities
#    while keeping their structures"; (17:01) a form that does not make things smaller is not a dehydrated form in
#    any modality; (18:11) "All that matters is what works best".
# ============================================================================
"""A picture as its changes from its neighbours' guess, each different change kept once, read back exactly."""
from __future__ import annotations

import struct

import numpy as np

# Intention: the form's head - rows, columns, channels; the picture's own shape, so it reads back alone.
HEAD = struct.Struct("<III")


class EdgeGuess:
    """Intention: each value guessed from its neighbours (left, above, above-left) - the smaller of left and above
    when above-left is past both, the larger when it is under both, else left + above - above-left (the median edge
    guess: the picture's own edges choose)."""

    @staticmethod
    def of(left: np.ndarray, up: np.ndarray, upleft: np.ndarray) -> np.ndarray:
        """Intention: the guess, from the three neighbours (int16 so nothing wraps while it is worked out)."""
        high, low = np.maximum(left, up), np.minimum(left, up)
        return np.where(upleft >= high, low, np.where(upleft <= low, high, left + up - upleft))


class Changes:
    """Intention: a picture as its changes from the guess, one number per point (its channels together), and back -
    worked a band of rows at a time (BUILD_LOG 2928), so a very large picture never needs more than its joined
    changes and one band in memory. A row's guess reads only itself and the row above, so the bands give the very
    same numbers as the whole picture at once."""

    # Intention (BUILD_LOG 2928): the points (rows x columns) worked at once. A picture of 6928 x 9526 x 3 ran out
    # of memory (MemoryError, 2026-12-14 01:27Z) when every point's guess was worked out at once.
    BAND_POINTS = 1 << 23

    @classmethod
    def _rows_a_band(cls, cols: int) -> int:
        """Intention: how many whole rows fit in one band (at least one)."""
        return max(1, cls.BAND_POINTS // max(1, cols))

    @classmethod
    def of(cls, picture: np.ndarray) -> np.ndarray:
        """Intention: every point's change from its guess, mod 256 a channel, the channels joined into one number."""
        rows, cols = picture.shape[:2]
        joined = np.zeros((rows, cols), dtype=np.int64)
        step = cls._rows_a_band(cols)
        for top in range(0, rows, step):
            bottom = min(rows, top + step)
            joined[top:bottom] = cls._band_of(picture, top, bottom)
        return joined

    @staticmethod
    def _band_of(picture: np.ndarray, top: int, bottom: int) -> np.ndarray:
        """Intention: the joined changes of rows top..bottom, read with the one row above them (zeros above row 0)."""
        start = max(0, top - 1)
        values = picture[start:bottom].astype(np.int16)
        left, up, upleft = (np.zeros_like(values) for _ in range(3))
        left[:, 1:] = values[:, :-1]
        up[1:] = values[:-1]
        upleft[1:, 1:] = values[:-1, :-1]
        change = ((values - EdgeGuess.of(left, up, upleft)) % 256).astype(np.int64)
        joined = np.zeros(change.shape[:2], dtype=np.int64)
        for channel in range(change.shape[2]):
            joined = (joined << 8) | change[:, :, channel]
        return joined[top - start:]

    @classmethod
    def back(cls, joined: np.ndarray, channels: int) -> np.ndarray:
        """Intention: the picture again from its changes - band by band, each band diagonal by diagonal, each
        diagonal at once, the band above giving its last row."""
        rows, cols = joined.shape
        out = np.zeros((rows, cols, channels), dtype=np.uint8)
        step = cls._rows_a_band(cols)
        above = None
        for top in range(0, rows, step):
            bottom = min(rows, top + step)
            out[top:bottom] = cls._band_back(joined[top:bottom], channels, above)
            above = out[bottom - 1]
        return out

    @staticmethod
    def _band_back(joined: np.ndarray, channels: int, above) -> np.ndarray:
        """Intention: one band's points from their changes; local row 0 holds the row above the band (or nothing,
        for the picture's first band)."""
        rows, cols = joined.shape
        change = np.stack([((joined >> (8 * (channels - 1 - c))) & 255).astype(np.int16) for c in range(channels)],
                          axis=2)
        out = np.zeros((rows + 1, cols, channels), dtype=np.int16)
        if above is not None:
            out[0] = above
        has_above = above is not None
        for diagonal in range(rows + cols - 1):
            k = np.arange(max(0, diagonal - cols + 1), min(rows, diagonal + 1))
            j = diagonal - k
            i = k + 1
            has_up = (k > 0) | has_above
            left = np.where((j > 0)[:, None], out[i, np.maximum(j - 1, 0)], 0)
            up = np.where(has_up[:, None], out[i - 1, j], 0)
            upleft = np.where((has_up & (j > 0))[:, None], out[i - 1, np.maximum(j - 1, 0)], 0)
            out[i, j] = (EdgeGuess.of(left, up, upleft) + change[k, j]) % 256
        return out[1:].astype(np.uint8)


class PictureForm:
    """Intention: a picture written as its head and its changes kept by rank, and read back from that alone."""

    @staticmethod
    def shaped(picture) -> np.ndarray:
        """Intention: the picture as rows x columns x channels of bytes; only byte pictures are taken."""
        picture = np.asarray(picture)
        if picture.dtype != np.uint8:
            raise ValueError(f"only byte pictures are kept this way, not {picture.dtype}")
        return picture[:, :, None] if picture.ndim == 2 else picture

    @classmethod
    def write(cls, picture) -> bytes:
        """Intention: the form - read back here before it is given, so a form that would not come back is never
        handed on."""
        from .runs import packed
        shaped = cls.shaped(picture)
        rows, cols, channels = shaped.shape
        form = HEAD.pack(rows, cols, channels) + packed(Changes.of(shaped))
        if not np.array_equal(cls.read(form), shaped):
            raise ValueError("a picture did not read back the same from its changes; it was not kept")
        return form

    @staticmethod
    def read(form: bytes) -> np.ndarray:
        """Intention: the picture, exactly, from its form alone."""
        from .runs import unpacked
        rows, cols, channels = HEAD.unpack_from(form, 0)
        joined = unpacked(form[HEAD.size:]).reshape(rows, cols)
        return Changes.back(joined, channels)


class BytesSmaller:
    """Intention: whether a byte form is a dehydrated form at all - it must be smaller than the raw bytes it stands
    for (the rule of size_check.py, BUILD_LOG 2755, counted on finished bytes)."""

    @staticmethod
    def of(raw_bytes: int, form_bytes: int) -> dict:
        """Intention: the share of the raw size the form takes, and whether it passed (smaller, or it is not one)."""
        share = form_bytes / raw_bytes if raw_bytes else float("inf")
        return {"raw": int(raw_bytes), "form": int(form_bytes), "share": round(share, 4), "smaller": share < 1.0}


class ChangeMap:
    """Intention: what the Eye is given of a picture - its changes, signed, channels first, in its own rows and
    columns - read straight from the form, never through the pixels; a form not smaller than its picture is refused."""

    @staticmethod
    def of(form: bytes) -> np.ndarray:
        """Intention: (channels, rows, columns) of int8 changes from the form - after the size check."""
        from .runs import unpacked
        from .size_check import NotSmallerThanRaw
        rows, cols, channels = HEAD.unpack_from(form, 0)
        check = BytesSmaller.of(rows * cols * channels, len(form))
        if not check["smaller"]:
            raise NotSmallerThanRaw(f"a picture form of {check['share']} of its raw bytes is not a dehydrated form")
        joined = unpacked(form[HEAD.size:]).reshape(rows, cols)
        planes = [((joined >> (8 * (channels - 1 - c))) & 255).astype(np.uint8).view(np.int8) for c in range(channels)]
        return np.stack(planes, axis=0)


def dehydrated(picture) -> bytes:
    """Intention: the picture's form, only when it passes the size check; otherwise refused by name, never handed on."""
    from .size_check import NotSmallerThanRaw
    shaped = PictureForm.shaped(picture)
    form = PictureForm.write(shaped)
    check = BytesSmaller.of(shaped.nbytes, len(form))
    if not check["smaller"]:
        raise NotSmallerThanRaw(f"a picture's change form is {check['share']} of its raw bytes - not smaller, so not "
                                f"a dehydrated form")
    return form
