# WARP3/warp2/publish/__init__.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/publish/__init__.py
#  Used by   : warp2/work/side/publish.py, warp2/publish/tests/.
#  Uses      : warp2/publish/{compromising,public_seed,public_place,publisher}.py.
#  Description:
#    What the warp gives to the outside, kept up to date by the warp itself:
#    the public seed and the public side of the knowledge graph, checked for
#    anything that could help someone into a machine, and sent to the public
#    place. Nothing is sent that does not pass the check.
#  User intention (Andrew, 2026-11-10 01:49): "The entire point of this was to
#    have the updating seed on that GitHub page." 02:13: "we need an
#    automatic ... as long as it didn't have any compromising information that
#    could actually mean something to owning my computer." (BUILD_LOG 1492.)
# ============================================================================
"""The warp's public side, published by the warp."""
