# WARP3/projects/pop_growth_lab/lab/__init__.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/__init__.py
#  Used by   : every part of the lab (it is read first, before torch is).
#  Uses      : stdlib os.
#  Description:
#    THE LAB KEEPS OFF THE GRAPHICS CARD. The warp's models fill the card (7.6 of 8.2 GB seen 2026-11-27 17:15 with
#    a lab run among them) and the warp's steps ran late while the lab ran. The lab's networks are a few nodes; the
#    processor is enough for them. So a lab process does not see the card at all, unless it is asked to
#    (POP_GROWTH_LAB_ON_CARD=1) - this is set before torch is first read, which is the only time it can be.
#  User intention (Andrew, 2026-11-27 17:12): "keep a eye on that lab but look at the warp something might be wrong".
# ============================================================================
"""The lab's processes run on the processor, so the warp keeps the graphics card."""
import os

if os.environ.get("POP_GROWTH_LAB_ON_CARD") != "1":
    # "-1", not "": on Windows a variable set to nothing is taken away, so the lab was on the card after all
    # (seen 2026-11-28: the forms run ended "CUDA error: out of memory"; lab runs were in the card's list of users).
    os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
