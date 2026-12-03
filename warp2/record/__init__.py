# WARP3/warp2/record/__init__.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/__init__.py
#  Used by   : the test suite, and later the pathway that writes through it.
#  Uses      : nothing at import time, by design.
#  Description:
#    The record — what WARP3 writes down about what it did. Kept empty of
#    imports so that a module of the record can be used without loading the
#    rest of it.
#  User intention (Andrew):
#    The record is the one part of WARP the audit could prove worked, because it
#    is the part that wrote down what running WARP did. It is built first, and
#    everything else's evidence depends on it.
# ============================================================================
