# WARP3/projects/behemoth_eye/eye/heads/__init__.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/heads/__init__.py
#  Used by   : eye/eye.py; heads/tests; eye/tests.
#  Uses      : heads/{shapes,metadata,readers,registry,tag_tokens,web}.py.
#  Description:
#    The data side of the modality heads: any modality, of any size, comes in
#    exactly as it is, with a metadata record (origin included) that is
#    itself data. The Eye reads both through the ladder.
#  User intention (Andrew, 2026-09-19):
#    "treat all modalities as images or images in different dimensions",
#    "take in data of any size and not destroy the data", "max is 3d in time
#    down to just 1d", "a side of each for metadata that will also be treated
#    like that", "make sure that we build in systems to have metadata for all
#    of it so we can add in origins for sounds".
# ============================================================================
"""Modality heads: data and metadata, exactly as they came in."""
from __future__ import annotations

from .metadata import Metadata, Origin
from .readers import ArrayReader
from .registry import Heads, Taken
from .shapes import Shape
from .tag_tokens import TagToken
from .web import WEB, WebReader, dominant, lines, neighbourhood, placed

__all__ = ["ArrayReader", "Heads", "Metadata", "Origin", "Shape", "TagToken", "Taken", "WEB",
           "WebReader", "dominant", "lines", "neighbourhood", "placed"]
