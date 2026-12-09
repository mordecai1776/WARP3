# WARP3/projects/behemoth_eye/eye/made_of/sound_changes.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/made_of/sound_changes.py
#  Used by   : projects/behemoth_eye/eye/made_of/tests/test_a_sound_is_kept_smaller_as_its_changes.py;
#              state/diagnostics/kg42/sound_sizes.py (measured on the warp's own clips).
#              eye/heads/sound_changes_reader.py (SoundChangeMap - what the Eye is given of a sound).
#  Uses      : warp2/tags/dehydrated/ratio_set.py (kept, back - numbers kept by their rank, most used shortest, the
#              coding the text's and the picture's forms use); eye/made_of/picture_changes.py (BytesSmaller);
#              eye/made_of/size_check.py (NotSmallerThanRaw); numpy, struct.
#  Description:
#    A SOUND KEPT SMALLER AS WHAT CHANGES, AS A PICTURE IS. Raw samples hardly repeat; how a sound changes from one
#    sample to the next does. Each channel is kept as its changes taken some number of times over (0: the samples
#    as they are, 1: each sample less the one before, 2: that taken again, ...), and the channel's own changes choose
#    how many times: the count that leaves the smallest changes, up to the count where taking them again stops making
#    them smaller (no number is set). Every change is worked out in the sample's own whole numbers, wrapping at its
#    bit width, so nothing is rounded and it reads back to the very byte. Each different change is kept once, most
#    used first, and every sample written as its place in that order by the shortest code its share earns (ratio_set).
#    The form keeps the sound's own shape: its channels, its samples, its number type. Whole-number sounds only (as a
#    picture is bytes only); a sound of fractions is refused by name. A sound is only called dehydrated when its form
#    is smaller than its raw bytes (BytesSmaller), else it is refused (NotSmallerThanRaw), never handed on.
#  User intention (Andrew, 2026-12-08 23:47): "We need to set dehydration as a universal input, because if we get it
#    correct, that's what it will be."; 2026-12-09 01:36 "Ok pile" (build it); 2026-12-06 17:25: "Anything that
#    repeats we need to do the same for other modalities while keeping their structures".
# ============================================================================
"""A sound as its changes taken over and over, each different change kept once, read back exactly."""
from __future__ import annotations

import struct

import numpy as np

# Intention: the form's head - channels, samples, bytes a sample, whether the numbers are signed; then one byte a
# channel saying how many times its changes were taken.
HEAD = struct.Struct("<IIBB")


class Whole:
    """Intention: a sound's samples as unsigned whole numbers of their own width, and back to their own type."""

    @staticmethod
    def shaped(sound) -> np.ndarray:
        """Intention: channels x samples of whole numbers; a sound of fractions is refused."""
        sound = np.asarray(sound)
        if sound.dtype.kind not in "iu":
            raise ValueError(f"only whole-number sounds are kept this way, not {sound.dtype}")
        return sound[None] if sound.ndim == 1 else sound

    @staticmethod
    def unsigned(sound: np.ndarray) -> np.ndarray:
        """Intention: the same bits read as unsigned numbers, widened so working them out never overflows."""
        return sound.view(np.dtype(f"u{sound.dtype.itemsize}")).astype(np.int64)


class Taken:
    """Intention: a channel's changes taken `times` over, wrapping at its width - and back."""

    @staticmethod
    def of(values: np.ndarray, times: int, wrap: int) -> np.ndarray:
        """Intention: the changes, the first sample counted from nought, every one kept in 0..wrap-1."""
        out = values
        for _ in range(int(times)):
            out = np.diff(out, prepend=0) % wrap
        return out

    @staticmethod
    def back(changes: np.ndarray, times: int, wrap: int) -> np.ndarray:
        """Intention: the samples again - the changes added up as many times as they were taken."""
        out = changes
        for _ in range(int(times)):
            out = np.cumsum(out) % wrap
        return out


class Times:
    """Intention: how many times a channel's changes are taken - the count leaving the smallest changes, going on
    only while one more taking makes them smaller (measured by how far each change is from nought, either way)."""

    @staticmethod
    def chosen(values: np.ndarray, wrap: int) -> int:
        """Intention: the count the channel itself chooses."""
        half = wrap // 2
        size = lambda changes: float(np.abs(np.where(changes >= half, changes - wrap, changes)).mean()) if changes.size else 0.0
        times, best = 0, size(values)
        while True:
            again = size(Taken.of(values, times + 1, wrap))
            if again >= best:
                return times
            times, best = times + 1, again


class SoundForm:
    """Intention: a sound written as its head and its changes kept by rank, and read back from that alone."""

    @classmethod
    def write(cls, sound) -> bytes:
        """Intention: the form - read back here before it is given, so a form that would not come back is never
        handed on."""
        from warp2.tags.dehydrated.ratio_set import kept
        shaped = Whole.shaped(sound)
        channels, samples = shaped.shape
        width = shaped.dtype.itemsize
        wrap = 1 << (8 * width)
        values = Whole.unsigned(shaped)
        times = [Times.chosen(values[c], wrap) for c in range(channels)]
        changes = np.concatenate([Taken.of(values[c], times[c], wrap) for c in range(channels)])
        form = HEAD.pack(channels, samples, width, int(shaped.dtype.kind == "i")) + bytes(times) + kept(changes.tolist())
        if not np.array_equal(cls.read(form), shaped):
            raise ValueError("a sound did not read back the same from its changes; it was not kept")
        return form

    @staticmethod
    def read(form: bytes) -> np.ndarray:
        """Intention: the sound, exactly, from its form alone."""
        from warp2.tags.dehydrated.ratio_set import back
        channels, samples, width, signed = HEAD.unpack_from(form, 0)
        times = list(form[HEAD.size:HEAD.size + channels])
        wrap = 1 << (8 * width)
        changes = np.asarray(back(form[HEAD.size + channels:]), dtype=np.int64).reshape(channels, samples)
        rows = np.stack([Taken.back(changes[c], times[c], wrap) for c in range(channels)])
        unsigned = rows.astype(np.dtype(f"u{width}"))
        return unsigned.view(np.dtype(f"{'i' if signed else 'u'}{width}"))


class SoundChangeMap:
    """Intention: what the Eye is given of a sound - its changes, signed in the sound's own width, channels first, in
    its own samples - read straight from the form, with what is needed to put the sound back exactly (how many times
    each channel's changes were taken, and whether its numbers are signed); a form not smaller is refused."""

    @staticmethod
    def of(form: bytes) -> tuple:
        """Intention: ((channels, samples) of changes, {"times": [...], "signed": 0 or 1}) after the size check."""
        from warp2.tags.dehydrated.ratio_set import back
        from .picture_changes import BytesSmaller
        from .size_check import NotSmallerThanRaw
        channels, samples, width, signed = HEAD.unpack_from(form, 0)
        check = BytesSmaller.of(channels * samples * width, len(form))
        if not check["smaller"]:
            raise NotSmallerThanRaw(f"a sound form of {check['share']} of its raw bytes is not a dehydrated form")
        times = list(form[HEAD.size:HEAD.size + channels])
        changes = np.asarray(back(form[HEAD.size + channels:]), dtype=np.int64).reshape(channels, samples)
        signed_changes = changes.astype(np.dtype(f"u{width}")).view(np.dtype(f"i{width}"))
        return signed_changes, {"times": times, "signed": int(signed)}

    @staticmethod
    def sound(changes: np.ndarray, kept: dict) -> np.ndarray:
        """Intention: the sound again, exactly, from only what the Eye was given - the changes and their record."""
        width = changes.dtype.itemsize
        wrap = 1 << (8 * width)
        unsigned = changes.view(np.dtype(f"u{width}")).astype(np.int64)
        rows = np.stack([Taken.back(unsigned[c], kept["times"][c], wrap) for c in range(changes.shape[0])])
        return rows.astype(np.dtype(f"u{width}")).view(np.dtype(f"{'i' if kept['signed'] else 'u'}{width}"))


def dehydrated(sound) -> bytes:
    """Intention: the sound's form, only when it passes the size check; otherwise refused by name, never handed on."""
    from .picture_changes import BytesSmaller
    from .size_check import NotSmallerThanRaw
    shaped = Whole.shaped(sound)
    form = SoundForm.write(shaped)
    check = BytesSmaller.of(shaped.nbytes, len(form))
    if not check["smaller"]:
        raise NotSmallerThanRaw(f"a sound's change form is {check['share']} of its raw bytes - not smaller, so not "
                                f"a dehydrated form")
    return form
