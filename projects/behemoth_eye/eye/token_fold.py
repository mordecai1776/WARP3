# WARP2/projects/behemoth_eye/eye/token_fold.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/token_fold.py
#  Used by   : eye/eye.py (Eye.named), eye/token_concepts.py,
#              eye/growth/gaps.py (fold gaps); eye/tests.
#  Uses      : (stdlib) re, unicodedata.
#  Description:
#    One concept, more than one way of writing its token. "Data" and "data",
#    "cat paw" and "cat_paw", a full-width letter and its plain one are the
#    same word written differently: two tokens for the same concept. The
#    fold key is the name with its Unicode forms made one, its case folded,
#    trimmed, and every run of spaces, underscores and hyphens made one
#    space. A name with no letter or digit in it (".", "-", "?") is a token
#    of its own and is kept exactly as written. Plurals ("cubes"/"cube") are
#    not folded here: whether they are one concept is for evidence
#    (synthetic/converging.py), not for spelling.
#  User intention (Andrew, 2026-11-01): "There are no junk concepts those are
#    meant to be there, and there should be a system to fold capital letter
#    duplicates and things like that as 2 different tokens for the same
#    concept." "It is probably meant to happen through concept pair merging."
#  The KG: InputBook.add - "a name already there is the same concept (nothing
#    is made twice)"; Graduation.vote - names compared "trimmed and in lower
#    case, so 'Bear' and 'bear ' agree"; WARP1 architecture - synthetic pairs
#    merge into hidden/concept pairs ("merged after convergence"), a concept
#    retires when "redundant with canonical concept".
# ============================================================================
"""The key two tokens share when they are one concept written differently."""
from __future__ import annotations

import re
import unicodedata

_JOIN = re.compile(r"[\s_\-]+")


def fold(name) -> str:
    """Intention: the name as its concept - one Unicode form, case folded, trimmed, separators one space; a name with no letter or digit stays as written."""
    text = unicodedata.normalize("NFKC", str(name)).strip()
    if not any(c.isalnum() for c in text):
        return str(name)
    return _JOIN.sub(" ", text.casefold()).strip()


def groups(names) -> dict:
    """Intention: every fold key written more than one way, with its spellings in order."""
    out: dict = {}
    for name in names:
        out.setdefault(fold(name), []).append(str(name))
    return {k: sorted(v) for k, v in out.items() if len(v) > 1}


class FoldIndex:
    """The pair each fold key leads to, rebuilt only when the book has changed.

    Intention: Eye.named is asked for every token on every piece; folding
    every pair's name each time would cost a pass over the book per token.
    The index is rebuilt when the number of pairs or the newest name changes
    (made, retired, renamed), and a hit is checked against the book before it
    is given, so a stale index never leads to a pair that is gone.
    """

    def __init__(self) -> None:
        self._mark = None
        self._to: dict = {}

    def find(self, pairs: dict, name) -> str | None:
        """Intention: the pair already in the book whose name is this one written differently, or None."""
        mark = (len(pairs), next(reversed(pairs), None) if pairs else None)
        if mark != self._mark:
            self._to = {}
            for n in pairs:
                key = fold(n)
                # Intention: where a key already has more than one pair (made
                # before folding), the spelling equal to the key leads.
                if key not in self._to or n == key:
                    self._to[key] = n
            self._mark = mark
        same = self._to.get(fold(name))
        if same is None or same not in pairs or fold(same) != fold(name):
            return None
        return same
