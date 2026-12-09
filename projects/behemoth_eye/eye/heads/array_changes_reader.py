# WARP3/projects/behemoth_eye/eye/heads/array_changes_reader.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/heads/array_changes_reader.py
#  Used by   : eye/heads/registry.py (Heads - first heads); eye/warp_eye.py (WarpEye.piece - the warp's door takes a
#              video and a volume in these forms); eye/dehydrated_only.py (kinds a dehydrated-only Eye takes);
#              eye/heads/tests/test_a_video_and_a_volume_come_in_as_their_changes.py.
#  Uses      : eye/made_of/video_changes.py (VideoChangeMap), eye/made_of/array_changes.py (ArrayChangeMap);
#              heads/metadata.py, heads/shapes.py; numpy.
#  Description:
#    THE HEADS FOR A VIDEO AND A 3-D VOLUME IN THEIR DEHYDRATED FORMS, as picture_changes_reader.py and
#    sound_changes_reader.py are for a picture and a sound. Each is given the form's bytes, never the raw numbers;
#    each checks the form is smaller than the raw data (a form that is not is refused here too) and gives the Eye
#    the changes in the data's own shape - a video as (channels, rows, columns, frames), a volume as (channels,
#    depth, rows, columns). What is needed to put the data back exactly goes in the record's extra, so the metadata
#    side the Eye also reads carries it: from what the Eye is given, the data comes back to the very number.
#  User intention (Andrew, 2026-12-08 23:47): "We need to set dehydration as a universal input"; 23:46 "WE ARE GOING
#    FOR EXACTLY RECREATION TO GO TO THE EYE"; 2026-12-09 10:28 "Do the things still waiting".
# ============================================================================
"""A video's and a volume's dehydrated forms in, their changes in their own shapes out."""
from __future__ import annotations

import numpy as np

from .metadata import Metadata, Origin
from .shapes import Shape

VIDEO_CHANGES = "video changes"
VOLUME_CHANGES = "volume changes"


class ChangesReader:
    """Intention: one dehydrated form's bytes to its changes and record - the form's own change map says how."""

    def __init__(self, modality: str, shape: Shape, change_map) -> None:
        """Intention: the head's name, its shape, and the change map that reads its form."""
        self.modality, self.shape, self.change_map = modality, shape, change_map

    def read(self, form: bytes, origin: Origin | None = None) -> tuple:
        """Intention: the changes and their record - only from a form smaller than its data."""
        changes, kept = self.change_map.of(bytes(form))
        meta = Metadata(self.modality, self.shape.name(), list(changes.shape), str(changes.dtype),
                        origin=origin or Origin(), extra=dict(kept))
        return changes, meta

    def write(self, data, meta: Metadata) -> np.ndarray:
        """Intention: the changes back as they were read (the form itself is kept where it was made)."""
        return np.asarray(data).astype(np.dtype(meta.dtype))


def video_reader() -> ChangesReader:
    """Intention: the head for a video as its frames' changes."""
    from ..made_of.video_changes import VideoChangeMap
    return ChangesReader(VIDEO_CHANGES, Shape(2, True), VideoChangeMap)


def volume_reader() -> ChangesReader:
    """Intention: the head for a 3-D volume as its changes along its axes."""
    from ..made_of.array_changes import ArrayChangeMap
    return ChangesReader(VOLUME_CHANGES, Shape(3, False), ArrayChangeMap)
