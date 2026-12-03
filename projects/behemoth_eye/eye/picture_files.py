# WARP3/projects/behemoth_eye/eye/picture_files.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/picture_files.py
#  Used by   : eye/warp_pictures.py (which pictures can be taught, the frozen
#              evaluation pictures, what is held out of a round),
#              eye/painter_training.py (pictures grouped by their bytes),
#              warp2/tags/media/tests/test_is_there_and_bytes_everywhere.py.
#  Uses      : warp2/tags/media/pictures.py (is_there, bytes_of) when the warp
#              is beside this code; (stdlib) hashlib, pathlib.
#  Description:
#    WHETHER A PICTURE IS THERE, AND ITS OWN BYTES, ASKED OF THE SMALL FORM.
#    The Eye's picture training asked the disk: `Path(p).is_file()` before
#    teaching a picture, `read_bytes()` to know two pictures are the same.
#    A picture whose original went to deep storage has no file in the warp,
#    so each of those would have passed it over. Here the same questions are
#    asked of the warp's small form (warp2/tags/media/pictures.py): the file
#    when it is in the warp, else what is kept small, else its original.
#    The project on its own, with no warp beside it, has only its files and
#    asks them as before. Looked up at each call, so the order things are
#    loaded in cannot leave this asking files for good.
#      is_there(path)  - whether there is such a picture.
#      bytes_of(path)  - the file's own bytes, or None when there are none.
#      digest_of(path) - sha256 of those bytes, or None.
#  User intention (Andrew, 2026-11-13): "everything should run from dehydrated
#    forms"; "do not stop until it all runs through dehydrated tags".
#    BUILD_LOG 1596c.
# ============================================================================
"""Whether a picture is there and what its bytes are - asked of the warp's small form when the warp is here."""
from __future__ import annotations

import hashlib
from pathlib import Path


def _pictures():
    """Intention: the warp's small-form picture module, or None for the project on its own."""
    try:
        from warp2.tags.media import pictures
    except ImportError:  # fault: ok - the project alone, with no warp beside it, has only its files to ask
        return None
    return pictures


def is_there(path) -> bool:
    """Intention: whether there is such a picture - its file, or its small form."""
    small = _pictures()
    return Path(path).is_file() if small is None else small.is_there(path)


def bytes_of(path):
    """Intention: the picture file's own bytes - from the file, the small form or its original; None when nowhere."""
    small = _pictures()
    if small is not None:
        return small.bytes_of(path)
    return Path(path).read_bytes() if Path(path).is_file() else None


def digest_of(path):
    """Intention: sha256 of the picture's own bytes (what says two pictures are the same one); None when nowhere."""
    raw = bytes_of(path)
    return hashlib.sha256(raw).hexdigest() if raw is not None else None
