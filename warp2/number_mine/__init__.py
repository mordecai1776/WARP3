# WARP3/warp2/number_mine/__init__.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/number_mine/__init__.py
#  Used by   : warp2/number_mine/run.py; tests.
#  Uses      : nothing.
#  Description:
#    THE NUMBER MINE. Three columns of boxes are grown row by row from seed starters with no wrap
#    round: the boxes are left to grow. One combination of settings is mined at a time, over
#    every seed starter out to a set starter size. Each seed is run to the blowout point: until reading its full block gives as many digits as the biggest file in the warp. Every
#    row made is then treated as a starter of its own and kept, with the rows and the numbers
#    read from the boxes that cost half or less of their own size to make. Everything made is
#    kept as a known starter set so no run is done twice. Started by hand: python -m
#    warp2.number_mine.run
#  User intention (Andrew, 2026-11-17 16:51):
#    "It should check every combination of seed starters ... to a set blowout point ... treat all
#    the rows as a possible starter ... save the row as a starter that is smaller ... by at least
#    half ... one combination of settings at a time out to a point of starter size and then move
#    onto the next combination of settings."
# ============================================================================
"""The number mine: every seed starter run to its blowout point, its rows kept as starters."""
