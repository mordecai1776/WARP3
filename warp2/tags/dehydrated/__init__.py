# WARP2/warp2/tags/dehydrated/__init__.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/tags/dehydrated/__init__.py
#  Used by   : warp2/tags/dehydrated/whole_lane.py; the tests.
#  Uses      : nothing itself - each file here is one small part.
#  Description:
#    The knowledge graph's record held small. Each closed segment of the tag
#    lane (state/store/tags/archive/tags-NNNN.jsonl) is written again beside
#    it, in state/store/tags/dehydrated/, in a form where:
#      * every signature is kept once, in one list for the whole lane;
#      * every repeated nest of tags is kept once as a web form;
#      * an entry is its web form and its alterations (which signatures and
#        times fill it);
#      * a time is a time value, not text;
#      * the chain's two values (hash, prev) are not kept - they follow from
#        the content and are worked out again when an entry is read.
#    NOTHING IS REPLACED. The original segments stay where they are. A segment
#    counts as dehydrated only when every one of its lines has been read back
#    from the small form and is the same, byte for byte.
#    NOT YET: the warp does not read this form; the connection layer and tag
#    webs are not built here; signatures that are text are still text.
#  User intention (Andrew, 2026-11-10 18:30): "The graph itself should be all
#    dehydrated. All of it. Every piece, every part, into both tags and web
#    tags." (2026-09-24): web tags "form new web forms only when needed and
#    the rest are existing web tags with alterations noted." (18:52): "We
#    don't need to throw any of that out." BUILD_LOG 1502.
# ============================================================================
"""The tag lane's closed segments, held small and read back exactly."""
