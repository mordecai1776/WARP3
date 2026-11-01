# WARP2/projects/behemoth_eye/eye/readings/__init__.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/readings/__init__.py
#  Used by   : eye/picture_head/head_readings.py (the head's readings), and
#              any network of the Eye or the WARP that wants a reading.
#  Uses      : readings/shelf.py, readings/use.py, readings/aid.py.
#  Description:
#    The shared readings — a general data system. Each reading (edges,
#    depth, temperature, lens numbers, real or not, light ...) is a named
#    producer, run once per picture and kept, each value known or unknown.
#    Any network can be given readings; which ones it is given is chosen by
#    an activation layer taught by whether a reading helped it.
#  User intention (Andrew, 2026-10-28 18:27): "we need to have it as a
#    general data system where all the networks can feed off of it ...
#    Everything needs to be general like that. It should be something that's
#    ran and then anything can use and can be trained to use if helpful
#    through an activation system." BUILD_LOG 882.
# ============================================================================
"""The shared readings: run once per picture, used by any network that is helped by them."""
from .aid import ReadingAid
from .shelf import WIDTH, Producer, ReadingSet, ReadingShelf
from .use import ReadingsUse

__all__ = ["WIDTH", "Producer", "ReadingSet", "ReadingShelf", "ReadingsUse", "ReadingAid"]
