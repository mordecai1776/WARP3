# WARP3/warp2/webs/connect/__init__.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/connect/__init__.py
#  Used by   : warp2/webs/builder.py (passes.turn), warp2/webs/reader.py
#              (read.offer).
#  Uses      : nothing.
#  Description:
#    THE CONNECTED WEB. The things the warp keeps are joined by the notions
#    they share, the way a mind joins dog and cleanliness - and only by
#    connections that hold across SEPARATE sources:
#      - forms.py: tags that are held by nearly the same things always come
#        together (a sentence, a note); they are lifted into one form, and
#        forms into forms, until a level lifts nothing (his nesting);
#      - sources.py: a thing whose words are mostly one form is a copy of
#        that form - copies count once;
#      - counting.py / links.py: two notions are linked by how much more
#        often they meet than chance (smoothed PMI), backed by how many
#        separate sources show it; a link one source makes is not kept;
#      - folding.py: a running count kept as a new tag per value
#        ("passed=1000", "=1001" ...) is one notion, not thousands;
#      - passes.py: the work goes on from turn to turn, a slice at a time
#        in the time the turn gives it, so a turn costs what it has time for
#        and never the whole KG at once;
#      - read.py: what a focus is connected to, offered with its webs.
#  User intention (Andrew, 2026-11-15 01:43): "number one, is connect the
#    webs ... The same correlates that happen between notions ... There are
#    universal forms of these things, and that is what we're mapping out.
#    The connections that happen between everyone, not just simple forms of
#    small pathways." 01:56: recall every time it failed before (written up:
#    claude/connect_the_webs_lessons_2026_11_15.md). 10:25: "get both of
#    those done". BUILD_LOG 1654c.
# ============================================================================
