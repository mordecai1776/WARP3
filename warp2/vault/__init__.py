# WARP3/warp2/vault/__init__.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/vault/__init__.py
#  Used by   : the test suite; anything that needs to read what WARP archived.
#  Uses      : nothing at import time, by design.
#  Description:
#    The vault reader. Opens the compressed store WARP captured whole source
#    trees into, and never writes to it.
#  User intention (Andrew):
#    Everything outside WARP was to be stored compressed and reversible inside
#    it, and then the originals removed. That happened: THE_LOOM's 640,860
#    files and 126 GB live only here now. So this package reads and verifies,
#    and has no way to write at all.
# ============================================================================
