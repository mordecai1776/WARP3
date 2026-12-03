# WARP3/projects/behemoth_eye/eye/recreate/__init__.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/recreate/__init__.py
#  Used by   : eye/tools/recreate_pictures.py; eye/recreate/tests.
#  Uses      : recreate/pattern_book.py, recreate/leftover.py, recreate/recreation.py, recreate/curriculum.py,
#              recreate/simpler.py, recreate/sheet.py.
#  Description:
#    TRAINING BY RECREATING A PICTURE EXACTLY. A picture is redrawn coarse to fine, a look at a time (the Eye's own
#    ladder), from the concepts held so far. What the drawing gets wrong - the LEFTOVER at each look - is what no
#    concept holds yet: the smaller concepts nobody has labeled. Leftovers that come back in more than one picture
#    become concepts (the Eye's hidden finder decides, by its own measured likeness). Whatever is still left is
#    kept with the picture as its own difference, so drawing plus difference is the picture again, exactly, from
#    the first day; training shrinks the difference. Pictures are learned simplest first: every picture at its
#    smallest, until a pass finds nothing new, then twice as fine, up to whole.
#    Not here yet: each found concept made a hidden pair of the Eye before the master and a hidden drawing step
#    after it (eye/master_order.py) - the concepts found are kept in this folder's own book until then.
#  User intention (Andrew, 2026-11-26 15:31): "we need to do training where it recreates a exact image but we need
#    a way to get all of the smaller concepts in the image that we have not labeled yet"; 15:33: "we need to have
#    simpler and simpler images learned on until it has all concepts in the images and then get more complex from
#    there".
# ============================================================================
"""Training by recreating a picture exactly, and finding the concepts nobody has labeled in what is left over."""
from .curriculum import Curriculum  # noqa: F401
from .pattern_book import PatternBook  # noqa: F401
from .recreation import Drawn, Recreation  # noqa: F401
from .simpler import stages_of  # noqa: F401
