# WARP3/warp2/tags/sentences/words.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/sentences/words.py
#  Used by   : warp2/tags/sentences/places.py (the neighbour profiles are built
#              over these words), warp2/tags/sentences/roles.py,
#              warp2/tags/sentences/tests/.
#  Uses      : (stdlib) re.
#  Description:
#    REAL WORDS TOLD APART FROM CODE TOKENS, and sentences cut where a sentence
#    ends. Measured 2026-12-01 on the warp's own prose (1,370,959 word tokens):
#    learning a word's role from its neighbours worked for every word tried
#    EXCEPT two - `kept` came out beside "exist, mined, device, linux" and
#    `small` beside "public, work, apart, convert" - because both sit inside
#    path and code tokens (keep_kg_small, small_bytes, kept_file) far more often
#    than in sentences, and a code token's neighbours are not a sentence's.
#    So a code token is not a word here: anything holding an underscore, a
#    slash, a backslash, a dot between letters, a digit, or any bracket. It is
#    not thrown away - `code_token` says which, so the same text can be read
#    either way and nothing is lost.
#    A sentence ends at . ! ? or a newline, which is what the warp's own prose
#    uses; a full stop inside a number or a dotted name does not end one,
#    because those are not sentence ends and cutting there would make two
#    half-sentences whose neighbours are wrong.
#  User intention (Andrew, 2026-12-01): the sentence parts, found not declared.
#    No word list anywhere in here: every rule above is about the SHAPE of a
#    token, not about which words exist. BUILD_LOG 2482.
# ============================================================================
"""Sentences cut from any text, and the real words in them told apart from code tokens."""
from __future__ import annotations

import re

# Intention: a word is letters, with an apostrophe or a hyphen allowed inside it ("runner's", "held-out") - the
# shape of an English word and nothing about which words there are.
WORD = re.compile(r"[A-Za-z]+(?:['’-][A-Za-z]+)*")

# Intention: what makes a token code rather than a word - a shape, not a name. A dot only counts between letters
# or digits, so a sentence's final full stop never makes its last word a code token.
CODE = re.compile(r"[_/\\<>\[\](){}=:;@#$%&*|~`^+]|\d|(?<=[A-Za-z0-9])\.(?=[A-Za-z0-9])")

# Intention: a sentence ends at one of these, or at a line's end. A dot between letters or digits is not an end
# (a dotted name, a version, a number), which is the same shape rule the code test uses.
_END = re.compile(r"(?<![A-Za-z0-9])[.!?]+(?![A-Za-z0-9])|[.!?]+(?=\s)|[.!?]+$|\n+")


def code_token(token: object) -> bool:
    """Intention: whether this token is code rather than a word - by its shape alone."""
    return bool(CODE.search(str(token or "")))


def tokens(text: object) -> list:
    """Intention: every whitespace-separated token of the text, as it stands - nothing dropped, nothing lowered."""
    return str(text or "").split()


def words_of(text: object) -> list:
    """Intention: the real words of the text, lowered, in order - code tokens left out whole.

    A code token is left out ENTIRELY rather than having its letters taken: `keep_kg_small` must not hand
    "keep", "kg" and "small" to the learner, because the words beside them in that token are not the words
    beside them in a sentence, which is exactly what made `small` come out muddy when measured.
    """
    out = []
    for token in tokens(text):
        if code_token(token):
            continue
        out.extend(match.group(0).lower() for match in WORD.finditer(token))
    return out


def sentences_of(text: object) -> list:
    """Intention: the text cut into sentences, each as its list of real words; empty ones left out.

    Why sentences and not the whole text: a word's neighbours must come from inside one sentence. The last word
    of one sentence and the first of the next never stood beside each other, and counting them as neighbours
    teaches the learner a place that does not exist.
    """
    out = []
    for piece in _END.split(str(text or "")):
        if not piece:
            continue
        found = words_of(piece)
        if found:
            out.append(found)
    return out
