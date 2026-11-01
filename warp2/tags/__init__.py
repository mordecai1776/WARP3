# WARP2/warp2/tags/__init__.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/tags/__init__.py
#  Used by   : warp2/store/store.py (the KG is written and read in tag form),
#              warp2/store/context.py and warp2/store/formed.py (dehydrated
#              tags for the models), warp2/webs/ (web tags), warp2/run.py.
#  Uses      : nothing itself — each file here is one small part.
#  Description:
#    The tag system. Three types, one shape (an id, a type, one piece of data):
#      signature — one plain piece of data (a time, a digest, a name);
#      tag       — a type (itself a tag) and one piece of data, which may be
#                  plain, a signature or another tag — so tags nest forever,
#                  and anything, signatures too, can be signed or tagged;
#      web tag   — a tag of type "web", formed by use (warp2/webs/web_tags.py).
#    Every id is a fingerprint of what it holds, so the same thing is kept
#    once and nothing can hold itself. The tag system is not the KG: the KG
#    is written in it (warp2/tags/facts.py). Applying tags is code, always
#    automatic (apply.py); making a new tag type is done by the models or by
#    Andrew (proposals.py, types.py). See docs/TAG_SYSTEM_PLAN.md.
#  User intention (Andrew, 2026-09-24): "there should be 3 types ...",
#    "the tags can nest forever and the signatures can be tagged or signed
#    themselves", "All of the kg and its parts should be in the form of the
#    3 tag types", "All of the models should be trained to work through
#    dehydrated tags".
# ============================================================================
