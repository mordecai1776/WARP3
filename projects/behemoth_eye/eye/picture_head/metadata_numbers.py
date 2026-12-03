# WARP3/projects/behemoth_eye/eye/picture_head/metadata_numbers.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/picture_head/metadata_numbers.py
#  Used by   : picture_head/through.py; picture_head/tests.
#  Uses      : heads/metadata.py (Metadata); (stdlib) math.
#  Description:
#    A picture's record as numbers for the head's pairs (the metadata room
#    of eye/errors/picture_reading.py): what its camera wrote about the lens,
#    the camera and the compression (heads/readers.py reads them from the
#    file into the record's "camera" part), each brought near -1..1. A record
#    with none of it gives None, so the room stays empty and flagged empty.
#  User intention (Andrew, 2026-10-27): "We should have an option to read
#    metadata for all of this"; "tell the lense the camera the compression".
#    BUILD_LOG 816.
# ============================================================================
"""A picture's camera record as numbers for the head's pairs."""
from __future__ import annotations

import math

# Intention: where heads/readers.py puts what the camera wrote, in a picture's record (extra).
CAMERA = "camera"
# Intention: the numbers, in order (at most picture_reading.METADATA of them): each a name in the record and its scale.
NUMBERS = (
    ("focal length", 100.0),           # millimetres
    ("focal length 35mm", 100.0),      # millimetres, as on a full-frame camera
    ("f number", 16.0),
    ("exposure", 0.1),                 # seconds
    ("iso", 3200.0),
    ("lens named", 1.0),               # 1 when the camera names its lens
    ("camera named", 1.0),             # 1 when the camera names itself
    ("jpeg quality", 100.0),           # read from the file's quantisation tables
    ("chroma halved", 1.0),            # 1 when colour is kept at half size (4:2:0)
    ("width", 8000.0),
    ("height", 8000.0),
    ("turned", 8.0),                   # the camera's orientation tag
)


def numbers_of(metadata) -> list | None:
    """Intention: the record's camera numbers (each squashed near -1..1), or None when the record has none."""
    camera = dict(getattr(metadata, "extra", {}) or {}).get(CAMERA) or {}
    if not camera:
        return None
    return [math.tanh(float(camera.get(name, 0.0) or 0.0) / scale) for name, scale in NUMBERS]
