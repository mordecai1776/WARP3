# WARP3/warp2/models/lifecycle/__init__.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/models/lifecycle/__init__.py
#  Used by   : warp2/work/side/models_life.py (the loop's turn for it).
#  Uses      : warp2/models/lifecycle/{ollama,worth,scout,cold,roster_edit,
#              pull,tend}.py.
#  Description:
#    The fleet's life: find new models, try them on everything, and retire the
#    ones the record shows are not worth keeping — compressed, with their
#    scores kept, and the worst cleared out when the space is needed.
#  User intention (Andrew, 2026-09-23):
#    "we need to add in a system to look for new models to add in the mix and
#    try with everything along with a system to remove models that are deemed
#    not worthy to keep." Downloads: "Download by itself". Retired files:
#    "Compress the file and keep the scores and have it get rid of the worst of
#    those when it needs space".
# ============================================================================
from warp2.models.lifecycle.tend import Tending

__all__ = ["Tending"]
