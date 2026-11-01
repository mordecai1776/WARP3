# WARP2/warp2/tags/ids.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/tags/ids.py
#  Used by   : warp2/tags/{base,tree}.py.
#  Uses      : warp2/util.py (canonical, sha256_hex).
#  Description:
#    The id of a signature or a tag: a fingerprint of what it holds. A
#    signature's id comes from its value; a tag's from the ids of its type and
#    its data. So the same thing always has the same id, is kept once, and a
#    tag can never hold itself — its data must have an id before it can.
#  User intention (Andrew, 2026-09-24): "the tags can nest forever".
# ============================================================================
from __future__ import annotations

from warp2.util import canonical, sha256_hex

# Intention: long enough that two different things never meet, short enough
# to read — the same length the store's fact keys already use.
LENGTH = 32


def of_sig(value) -> str:
    """Intention: a signature's id, from its one plain value."""
    return sha256_hex(canonical(["s", str(value)]).encode("utf-8"))[:LENGTH]


def of_tag(type_id: str, data_id: str) -> str:
    """Intention: a tag's id, from the ids of its type and its data."""
    return sha256_hex(canonical(["t", str(type_id), str(data_id)]).encode("utf-8"))[:LENGTH]
