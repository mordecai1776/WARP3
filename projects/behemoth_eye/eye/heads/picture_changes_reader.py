# WARP3/projects/behemoth_eye/eye/heads/picture_changes_reader.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/heads/picture_changes_reader.py
#  Used by   : eye/heads/registry.py (Heads - one of the first heads); eye/warp_eye.py (WarpEye.piece - the warp's
#              door takes a picture in this form); eye/dehydrated_only.py (a kind a dehydrated-only Eye takes);
#              eye/heads/tests/test_a_picture_comes_in_as_its_changes.py.
#  Uses      : eye/made_of/picture_changes.py (ChangeMap, BytesSmaller - the form and its size check);
#              heads/metadata.py, heads/shapes.py; numpy.
#  Description:
#    THE HEAD FOR A PICTURE IN ITS DEHYDRATED FORM. What it is given is the form's bytes, never the picture: it
#    checks the form is smaller than the raw picture it stands for (a form that is not is refused here too, so
#    nothing larger than its data can come in by any way) and gives the Eye the picture's CHANGES - each point's
#    difference from what its neighbours guess, channel by channel, signed - laid out in the picture's own rows
#    and columns, channels first. The Eye reads the whole picture at once, as it reads any two-axis piece; it never
#    sees the pixels, only what changes, which is what the form keeps.
#  User intention (Andrew, 2026-12-06 17:25): "Anything that repeats we need to do the same for other modalities
#    while keeping their structures"; (2026-12-03 16:45) the Eye must "TAKE IN AND GIVE DEHYDRATED FORMS".
# ============================================================================
"""A picture's dehydrated form in, its changes laid out in its own shape out."""
from __future__ import annotations

import numpy as np

from .metadata import Metadata, Origin
from .shapes import Shape

# Intention: the one name of this kind, read wherever the dehydrated kinds are listed.
PICTURE_CHANGES = "picture changes"


class PictureChangesReader:
    """Intention: a picture's change form (bytes) to its changes (channels, rows, columns), checked smaller first."""

    modality, shape = PICTURE_CHANGES, Shape(2, False)

    def read(self, form: bytes, origin: Origin | None = None) -> tuple:
        """Intention: the changes and their record - only from a form that is smaller than its picture."""
        from ..made_of.picture_changes import ChangeMap
        changes = ChangeMap.of(bytes(form))
        meta = Metadata(self.modality, self.shape.name(), list(changes.shape), str(changes.dtype),
                        origin=origin or Origin())
        return changes, meta

    def write(self, data, meta: Metadata) -> np.ndarray:
        """Intention: the changes back as they were read (the form itself is kept where it was made)."""
        return np.asarray(data).astype(np.dtype(meta.dtype))
