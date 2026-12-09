# WARP3/projects/behemoth_eye/eye/made_of/video_changes.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/made_of/video_changes.py
#  Used by   : eye/heads/array_changes_reader.py (the Eye's door for a video as its changes);
#              made_of/tests/test_any_array_is_kept_smaller_as_its_changes.py.
#  Uses      : eye/made_of/picture_changes.py (PictureForm, Changes, ChangeMap, BytesSmaller - each frame is kept as a
#              picture is); eye/made_of/size_check.py (NotSmallerThanRaw); numpy, struct.
#  Description:
#    A VIDEO KEPT SMALLER AS EACH FRAME'S CHANGES - each frame kept exactly as a picture is (its changes from what
#    its neighbours guess, the picture's own edges choosing), the frames one after another in their own order.
#    Chosen by measure, not by plan: on the warp's own clips (state/diagnostics/kg45, frames a second apart as the
#    Eye's video head gives them) each frame as a picture took 0.28 of the raw frames where changes taken along
#    rows, columns and frames together (array_changes.py) took 0.47 - the frames are too far apart for one to guess
#    the next, and the picture's edge guess beats a plain difference. ("All that matters is what works best".)
#    The form keeps the video's own shape (channels, rows, columns, frames) and reads back to the very byte; what the
#    Eye is given is every frame's changes in that same shape, from which the video comes back exactly.
#  User intention (Andrew, 2026-12-09 10:28): "Do the things still waiting" (video); 2026-12-08 23:47 "We need to set
#    dehydration as a universal input"; 2026-12-06 18:11 "All that matters is what works best".
# ============================================================================
"""A video as each frame's picture changes, in its own order, read back exactly."""
from __future__ import annotations

import struct

import numpy as np

# Intention: the form's head - frames; then each frame's form's length, then the frames' forms.
HEAD = struct.Struct("<I")
LENGTH = struct.Struct("<I")


class VideoForm:
    """Intention: a video (channels, rows, columns, frames) of bytes written as its frames' picture forms, and back."""

    @staticmethod
    def shaped(video) -> np.ndarray:
        """Intention: channels, rows, columns, frames of bytes - as the Eye's video head gives a clip."""
        video = np.asarray(video)
        if video.dtype != np.uint8 or video.ndim != 4:
            raise ValueError(f"a video is kept this way as (channels, rows, columns, frames) of bytes, not "
                             f"{video.dtype} of {video.ndim} axes")
        return video

    @classmethod
    def write(cls, video) -> bytes:
        """Intention: the form - each frame by the picture's own form, read back here before it is given."""
        from .picture_changes import PictureForm
        shaped = cls.shaped(video)
        frames = [PictureForm.write(np.ascontiguousarray(np.transpose(shaped[:, :, :, t], (1, 2, 0))))
                  for t in range(shaped.shape[3])]
        form = HEAD.pack(len(frames)) + b"".join(LENGTH.pack(len(f)) for f in frames) + b"".join(frames)
        if not np.array_equal(cls.read(form), shaped):
            raise ValueError("a video did not read back the same from its frames' changes; it was not kept")
        return form

    @staticmethod
    def frames(form: bytes) -> list:
        """Intention: each frame's picture form, in order."""
        (count,) = HEAD.unpack_from(form, 0)
        lengths = [LENGTH.unpack_from(form, HEAD.size + LENGTH.size * k)[0] for k in range(count)]
        at, out = HEAD.size + LENGTH.size * count, []
        for length in lengths:
            out.append(form[at:at + length])
            at += length
        return out

    @classmethod
    def read(cls, form: bytes) -> np.ndarray:
        """Intention: the video, exactly, from its form alone."""
        from .picture_changes import PictureForm
        return np.stack([np.transpose(PictureForm.read(f), (2, 0, 1)) for f in cls.frames(form)], axis=-1)


class VideoChangeMap:
    """Intention: what the Eye is given of a video - every frame's changes, signed, in the video's own shape - and
    the video back from only that; a form not smaller than the raw frames is refused."""

    @staticmethod
    def of(form: bytes) -> tuple:
        """Intention: ((channels, rows, columns, frames) of int8 changes, {}) after the size check - nothing else is
        needed to put it back (the edge guess is the picture's own)."""
        from .picture_changes import BytesSmaller, ChangeMap, HEAD as PICTURE_HEAD
        from .size_check import NotSmallerThanRaw
        frames = VideoForm.frames(form)
        rows, cols, channels = PICTURE_HEAD.unpack_from(frames[0], 0)
        check = BytesSmaller.of(rows * cols * channels * len(frames), len(form))
        if not check["smaller"]:
            raise NotSmallerThanRaw(f"a video form of {check['share']} of its raw frames is not a dehydrated form")
        return np.stack([ChangeMap.of(f) for f in frames], axis=-1), {}

    @staticmethod
    def video(changes: np.ndarray, kept: dict) -> np.ndarray:
        """Intention: the video again, exactly, from its changes alone."""
        from .picture_changes import Changes
        channels = changes.shape[0]
        out = []
        for t in range(changes.shape[3]):
            joined = sum(changes[c, :, :, t].view(np.uint8).astype(np.int64) << (8 * (channels - 1 - c))
                         for c in range(channels))
            out.append(np.transpose(Changes.back(joined, channels), (2, 0, 1)))
        return np.stack(out, axis=-1)


def dehydrated(video) -> bytes:
    """Intention: the video's form, only when it passes the size check; otherwise refused by name, never handed on."""
    from .picture_changes import BytesSmaller
    from .size_check import NotSmallerThanRaw
    shaped = VideoForm.shaped(video)
    form = VideoForm.write(shaped)
    check = BytesSmaller.of(shaped.nbytes, len(form))
    if not check["smaller"]:
        raise NotSmallerThanRaw(f"a video's change form is {check['share']} of its raw frames - not smaller, so not "
                                f"a dehydrated form")
    return form
