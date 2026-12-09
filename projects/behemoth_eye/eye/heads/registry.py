# WARP3/projects/behemoth_eye/eye/heads/registry.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/heads/registry.py
#  Used by   : eye/eye.py; heads/tests; eye/tests.
#  Uses      : heads/readers.py, heads/video.py (VideoReader), heads/shapes.py, heads/metadata.py,
#              heads/web.py, heads/picture_changes_reader.py (PictureChangesReader),
#              heads/sound_changes_reader.py (SoundChangesReader), heads/array_changes_reader.py (video_reader,
#              volume_reader); numpy.
#  Description:
#    The heads the Eye has, by modality, and the one door every piece of data
#    comes in by. What comes out is the data exactly as it was read (any
#    size, any value type) and its metadata record, checked against it. The
#    Eye reads both through the same ladder; nothing is cut or converted here.
#    A new modality is added with `add`, and nothing else changes.
#  User intention (Andrew, 2026-09-19):
#    "It should always be able to take in new heads for new modalities and
#    adapt them to that system." "take in data of any size and not destroy
#    the data".
# ============================================================================
"""Every head, and the one way data comes in through them."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .metadata import METADATA_SHAPE, Metadata
from .readers import (ActionsReader, PictureReader, SoundSamplesReader,
                      SoundSpectrumReader, TextReader)
from .shapes import Shape
from .picture_changes_reader import PictureChangesReader
from .sound_changes_reader import SoundChangesReader
from .array_changes_reader import video_reader, volume_reader
from .web import WebReader


@dataclass
class Taken:
    """One piece of data as a head hands it to the Eye.

    Intention: the data exactly as read, its shape, and its record. The
    record's bytes are the metadata side, read like any other data.
    """

    modality: str
    shape: Shape
    data: np.ndarray
    metadata: Metadata

    def sides(self) -> list:
        """The two sides the Eye looks at: (side name, shape, array).

        Intention: the data and its metadata go through the same ladder and
        the same kind of looks, so metadata is treated exactly like data.
        """
        return [("data", self.shape, self.data),
                ("metadata", METADATA_SHAPE, self.metadata.as_array())]


class Heads:
    """The heads, by modality name."""

    def __init__(self) -> None:
        """Intention: the first heads — pictures, text, previous actions, both sound heads, and tags (the Eye's tokens)."""
        self.readers: dict = {}
        # Intention (BUILD_LOG 2594; Andrew 2026-12-03 20:16: a concept "not trained on dehydrated forms is useles
        # ... any place they are left in will poision the network"): the kinds of input this Eye will not take at
        # all. Empty for an Eye as it is made; the warp's own Eye, once started again on the dehydrated form, is
        # told to refuse every array kind (warp_eye.py) - here, at the one place every piece of every kind is
        # made ready, so the Eye's own picture, sound and video machinery is held to it as the warp's door is.
        self.refused: set = set()
        # Intention (Andrew, 2026-11-23 10:57; heads/video.py): the video head - pictures through time - is one of them.
        from .video import VideoReader
        # Intention (BUILD_LOG 2758; Andrew 2026-12-06 17:25): a picture in its dehydrated form - its changes - is a head too.
        # Intention (Andrew 2026-12-08 23:47, dehydration the universal input): and a sound in its change form.
        for reader in (PictureReader(), TextReader(), ActionsReader(), SoundSamplesReader(), SoundSpectrumReader(),
                       WebReader(), VideoReader(), PictureChangesReader(), SoundChangesReader(), video_reader(),
                       volume_reader()):
            self.add(reader)

    def add(self, reader) -> None:
        """Intention: a new modality comes in by its reader; a name already taken is refused."""
        if reader.modality in self.readers:
            raise ValueError(f"there is already a head for {reader.modality}")
        self.readers[reader.modality] = reader

    def take(self, modality: str, data, meta: Metadata) -> Taken:
        """One piece of data and its record, ready for the Eye.

        Intention: the record is set from the data it describes, so a record
        can never claim a size or type the data does not have; the data's
        axes are checked against its head's shape.
        """
        reader = self.readers[modality]
        if reader.modality in self.refused:
            raise ValueError(f"this Eye takes only the dehydrated form: a piece of {reader.modality!r} is refused. "
                             f"Write it against the web-tag book and give it as tags.")
        data = np.asarray(data)
        if data.ndim != reader.shape.axes + 1:
            raise ValueError(f"{modality} data needs {reader.shape.axes + 1} axes "
                             f"(channels first), got {data.ndim}")
        meta.modality, meta.shape = reader.modality, reader.shape.name()
        meta.size, meta.dtype = [int(n) for n in data.shape], str(data.dtype)
        return Taken(reader.modality, reader.shape, data, meta)
