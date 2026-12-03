# WARP3/warp2/webs/connect/folding.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/connect/folding.py
#  Used by   : warp2/webs/connect/names.py.
#  Uses      : (stdlib) re.
#  Description:
#    What a tag's text says about it: whether it is a word of the thing's own
#    text (point: and phrase: tags - what a copy is told by), and whether it
#    is one value of a running count ("tag:passed=1000"), which folds into
#    the one notion it is a value of ("tag:passed=#").
#  User intention (Andrew, 2026-11-15 02:33-02:49, the equation book): a
#    count is a sequence - one notion and the rule that makes its values,
#    not a new tag for every value. Measured 2026-11-15 03:50: one count was
#    3,702 tags on 2 things. BUILD_LOG 1654c.
# ============================================================================
from __future__ import annotations

import re

NUMBER = re.compile(r"^(?P<key>.+?)=(?P<value>[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)$")
WORDS = ("point:", "phrase:")


def folded(text: str) -> str | None:
    """Intention: the notion a value of a count belongs to ("key=#"), or None for a tag that is not a number."""
    found = NUMBER.match(str(text))
    return f"{found.group('key')}=#" if found else None


def is_word(text: str) -> bool:
    """Intention: whether a tag is a word of the thing's own text."""
    return str(text).startswith(WORDS)
