# WARP2/projects/behemoth_eye/eye/picture_head/__init__.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/picture_head/__init__.py
#  Used by   : eye/eye.py, eye/warp_eye.py, warp2/work/side/true_image_lessons.py.
#  Uses      : picture_head/{head,firing,through}.py.
#  Description:
#    The Eye's picture head, made of its own concept pairs: one concept per
#    thing that can be done to a picture (the lens now; the camera, the
#    compression and every error to come). Each is a concept in the Eye's
#    ConceptBook — its is / is-not pair fires like every concept and teaches
#    the Eye's activation layer — with the head's own two parts beside it: a
#    reading pair (what was done, in numbers) and a true-picture pair
#    (positive the true picture, negative the point of origin). Every picture
#    goes through the head first: the ones that fire fix it, each fed what the
#    one before made, and the true picture goes on to the rest of the Eye.
#  User intention (Andrew, 2026-10-27): "it should all use concept pairs for
#    all of these and these should act as the picture head"; "just get it
#    done". BUILD_LOG 816.
# ============================================================================
"""The picture head: the Eye's concept pairs for everything done to a picture."""
from __future__ import annotations

from .firing import HeadFiring
from .head import PictureHead
from .through import HeadThrough

__all__ = ["HeadFiring", "HeadThrough", "PictureHead"]
