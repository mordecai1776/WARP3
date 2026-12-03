# WARP3/warp2/tags/media/__init__.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/media/__init__.py
#  Used by   : warp2/train/training_blocks.py, warp2/work/side/concept_datasets.py,
#              warp2/work/side/keep_kg_small.py, projects/behemoth_eye/eye/heads/readers.py,
#              warp2/tags/media/tests/test_media_tags.py.
#  Uses      : warp2/tags/media/door.py, warp2/tags/media/flower_signature.py.
#  Description:
#    Package entry for dehydrated media and dataset tags (`<mt:...>`, `<fl:...>`)
#    and TensorBook-backed storage (`MediaDoor`).
#  User intention (Andrew, 2026-11-11; 2026-11-12): store and work with images,
#    video, audio, 3D with time, and datasets in dehydrated tags. BUILD_LOG 1582.
# ============================================================================
"""Dehydrated tag representation and TensorBook storage for images, video, audio, 3D, and datasets."""
from __future__ import annotations

from .door import MEDIA_DOORS, MediaDoor, media_door_of, media_home
from .flower_signature import flower_reconstruct, flower_signature

__all__ = [
    "MEDIA_DOORS",
    "MediaDoor",
    "flower_reconstruct",
    "flower_signature",
    "media_door_of",
    "media_home",
]
