# WARP3/warp2/refine/__init__.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/refine/__init__.py
#  Used by   : warp2/work/side/refine.py, warp2/train/runner.py.
#  Uses      : warp2/refine/refinery.py.
#  Description:
#    The dataset refinery: find datasets (the warp's own work, Hugging Face,
#    local files), cross them into one pool without repeats, measure which
#    groups of rows help a fresh learner, and keep a weighted training block —
#    the rest compressed, the harmful parts removed — and refine the refining
#    itself from how each run did.
#  User intention (Andrew, 2026-09-23): "go on something like hugging face and
#    get a dataset and be able to with some analysis refine that down into a
#    weighted training block that will train a fresh network of any kind to a
#    expected level that we can refine over time and from that figure out a
#    way to refine that process itself"; "cross datasets ... combine them
#    without repeats all into the training web".
# ============================================================================
from warp2.refine.refinery import Refinery

__all__ = ["Refinery"]
