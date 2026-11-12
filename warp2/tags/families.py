# WARP2/warp2/tags/families.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/tags/families.py
#  Used by   : warp2/tags/{rules,types,apply,proposals}.py.
#  Uses      : nothing.
#  Description:
#    The families of tag types, each set by the action that applies them. A
#    tag type belongs to one family, and its tags are applied — always by
#    code — when that action happens.
#  User intention (Andrew, 2026-09-24): "the tag types have families that are
#    determined by action like apply automatically".
# ============================================================================
from __future__ import annotations

# Intention: each family, and the action that applies its tags.
FAMILIES = {
    "write": "when a fact is written into the KG",
    "use": "when a piece of work settles, on what it was about",
    "check": "when a test or the gate gives its verdict on something",
    "research": "when a source is read and a finding kept",
    "make": "when a make-cycle stage is judged",
    "stated": "when Andrew says what something is for",
    "touch": "when anything touches a file (written, removed, restored, or indexed change)",
    "time": "when a time-bounded or scheduled tag is checked",
}


def known(name: str) -> bool:
    """Intention: whether a family is one of these."""
    return name in FAMILIES
