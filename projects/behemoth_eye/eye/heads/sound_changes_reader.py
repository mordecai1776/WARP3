# WARP3/projects/behemoth_eye/eye/heads/sound_changes_reader.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/heads/sound_changes_reader.py
#  Used by   : eye/heads/registry.py (Heads - one of the first heads); eye/warp_eye.py (WarpEye.piece - the warp's
#              door takes a sound in this form); eye/dehydrated_only.py (a kind a dehydrated-only Eye takes);
#              eye/heads/tests/test_a_sound_comes_in_as_its_changes.py.
#  Uses      : eye/made_of/sound_changes.py (SoundChangeMap - the form, its size check, and the sound back);
#              heads/metadata.py, heads/shapes.py; numpy.
#  Description:
#    THE HEAD FOR A SOUND IN ITS DEHYDRATED FORM, AS picture_changes_reader.py IS FOR A PICTURE. It is given the
#    form's bytes, never the samples: it checks the form is smaller than the raw sound (a form that is not is
#    refused here too) and gives the Eye the sound's CHANGES - each channel's changes as the form keeps them, signed,
#    in the sound's own width and its own samples, channels first. What is needed to put the sound back exactly -
#    how many times each channel's changes were taken, and whether its numbers are signed - goes in the record's
#    extra, so the metadata side the Eye also reads carries it: from what the Eye is given, the sound comes back to
#    the very sample (SoundChangeMap.sound).
#  User intention (Andrew, 2026-12-08 23:47): "We need to set dehydration as a universal input, because if we get it
#    correct, that's what it will be."; 23:46 "WE ARE GOING FOR EXACTLY RECREATION TO GO TO THE EYE".
# ============================================================================
"""A sound's dehydrated form in, its changes in its own shape out, with what puts it back."""
from __future__ import annotations

import numpy as np

from .metadata import Metadata, Origin
from .shapes import Shape

SOUND_CHANGES = "sound changes"


class SoundChangesReader:
    """Intention: a sound's change form (bytes) to its changes (channels, samples), checked smaller first."""

    modality, shape = SOUND_CHANGES, Shape(0, True)

    def read(self, form: bytes, origin: Origin | None = None) -> tuple:
        """Intention: the changes and their record - the record's extra holds the times and the sign."""
        from ..made_of.sound_changes import SoundChangeMap
        changes, kept = SoundChangeMap.of(bytes(form))
        meta = Metadata(self.modality, self.shape.name(), list(changes.shape), str(changes.dtype),
                        origin=origin or Origin(), extra=dict(kept))
        return changes, meta

    def write(self, data, meta: Metadata) -> np.ndarray:
        """Intention: the changes back as they were read (the form itself is kept where it was made)."""
        return np.asarray(data).astype(np.dtype(meta.dtype))
