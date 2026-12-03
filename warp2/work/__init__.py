# WARP3/warp2/work/__init__.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/__init__.py
#  Used by   : the test suite; later, the loop that runs on top of it.
#  Uses      : nothing at import time, by design.
#  Description:
#    The loop — what to do next, how much may be open at once, and when a
#    thing is finished. Empty of imports so one module can be used without
#    loading the rest.
#  User intention (Andrew):
#    This is the piece where the measured 0.9% is fixed: 185 things built
#    against 20,172 open. Sourcing is cheap and building is expensive, and
#    nothing here may pretend otherwise.
# ============================================================================
