# WARP2/warp2/webs/__init__.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/webs/__init__.py
#  Used by   : warp2/work/side/assemble_webs.py, warp2/store/context.py, warp2/run.py,
#              warp2/work/loop.py (use is recorded after each unit).
#  Uses      : nothing itself — each file here is one small part.
#  Description:
#    The connection KG: several interconnected webs over the base (the store's
#    dehydrated tags), assembled continually from use. Kept apart from the
#    base in state/webs/ and rebuildable from the base and the use record, so
#    anyone can rebuild it and get the same webs. See docs/KG_WEBS_PLAN.md.
#  User intention (Andrew, 2026-09-24): "the kg should be the base information
#    stored in the form of dehydrated tags and then there is a connection kg
#    above it that is in the form of several interconnected webs that
#    continually self assemble from use."
# ============================================================================
