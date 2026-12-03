# WARP3/warp2/store/__init__.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/__init__.py
#  Used by   : the test suite; later, every piece that asks what WARP3 knows.
#  Uses      : nothing at import time, by design.
#  Description:
#    The store — what WARP3 knows, held as facts and projected into something
#    queryable. Empty of imports so one module of it can be used without
#    loading the rest.
#  User intention (Andrew):
#    The deepest defect in the 2026-08-27 audit was here: ~1.7 KB per fact and
#    105 GB of state that the system could not act on. This is rebuilt from the
#    research, not ported.
# ============================================================================
