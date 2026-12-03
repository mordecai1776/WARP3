# WARP3/warp2/store/action/terms.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/action/terms.py
#  Used by   : warp2/store/action/edge.py, tags.py, induction.py, motifs.py.
#  Uses      : warp2/store/overgraph.py (its tokenizer and its address forms —
#              never a second one).
#  Description:
#    The one place action memory turns text into addresses. It has no words of
#    its own: it borrows the overgraph's tokenizer, its stop list, and its
#    address shapes, so a term produced here is the SAME address a fact
#    produces, and a search that finds one finds the other.
#  User intention (Andrew, 2026-08-27, written into overgraph.py):
#    "The overgraph SHOULD BE THE TAG NETWORK." There is no separate summary
#    structure, so there is no separate vocabulary either. The procedural layer
#    that shipped on 2026-09-10 invented one — bare `tag:test` strings that
#    passed `is_term` without ever being declared — and this file is what
#    stops that being possible: nothing here can mint an address the overgraph
#    would not recognise.
# ============================================================================
from __future__ import annotations

from warp2.store.overgraph import (
    _STOP,
    is_term,
    phrase_id,
    phrases_of,
    point_id,
    tag_id,
    tokenize,
)

# Intention: the attribute a procedural tag is carried under. ONE attribute
# name for the whole layer, so the store's attribute vocabulary gains exactly
# one entry no matter how many graphs or nodes exist. The version that shipped
# wrote `node_tag:<node name>` — a new attribute per node per graph, in a store
# whose own note says it ends attributes rather than editing them.
ABOUT = "about"


def about_id(word: str) -> str:
    """The shared address for 'this is about <word>'.

    Intention: `tag_id` is the overgraph's own function, so this is the same
    address a fact whose value is that word already hangs off. That identity is
    the consolidation: a micro-graph step about invariants and a fact about
    invariants are not two things that resemble each other, they are two things
    at one address.
    """
    return tag_id(ABOUT, str(word).strip().lower())


def words_of(text: object) -> list[str]:
    """The distinguishing words of some text, in the overgraph's own reading."""
    return [w for w in tokenize(text) if w not in _STOP]


def terms_of_text(text: object) -> list[str]:
    """Every address some text reaches — its points and its phrases.

    Intention: used to decide what a failure and a success have in common. The
    phrase addresses matter as much as the points: "cannot import" recurs as a
    phrase where "cannot" and "import" separately recur everywhere.
    """
    body = str(text or "").strip()
    if not body:
        return []
    found: list[str] = []
    seen: set = set()
    for word in words_of(body):
        address = point_id(word)
        if address not in seen:
            seen.add(address)
            found.append(address)
    for window in phrases_of(body):
        address = phrase_id(window)
        if address not in seen:
            seen.add(address)
            found.append(address)
    return found


def word_of_term(term: str) -> str:
    """The readable word behind an address, for naming an induced step."""
    text = str(term or "")
    if text.startswith("point:"):
        return text[len("point:"):]
    if text.startswith("phrase:"):
        return text[len("phrase:"):].replace("-", "_")
    if text.startswith("tag:") and "=" in text:
        return text.split("=", 1)[1]
    return text


__all__ = [
    "ABOUT", "about_id", "is_term", "phrase_id", "phrases_of", "point_id",
    "tag_id", "terms_of_text", "tokenize", "word_of_term", "words_of",
]
