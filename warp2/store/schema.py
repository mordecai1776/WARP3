# WARP3/warp2/store/schema.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/schema.py
#  Used by   : warp2/store/store.py (validates every fact before it is
#              asserted), warp2/store/small_kg/ (fact_key, RELATIONS).
#  Uses      : warp2/util.py (canonical, sha256_hex).
#  Description:
#    What a fact is and which relations exist. One file holds the vocabulary,
#    because a relation the schema does not know is a relation the questions
#    cannot use. (BUILD_LOG 1656c: the projected view's tables are gone; the
#    KG is the record held small.)
#  User intention (Andrew):
#    WARP carried an open item for thirteen months — "exact action-vs-logic web
#    membership (confirm)" — a hand-drawn split of forty-odd relation names
#    into named webs that was never settled, and 34,189 `contains` edges piled
#    up meanwhile. The 2026 provenance research settles it: seven relations
#    with defined meanings, so a "web" becomes a query over relation type
#    rather than a structure somebody has to keep consistent.
# ============================================================================
from __future__ import annotations

from warp2.util import canonical, sha256_hex

# The seven provenance relations, from the 2026 evidence-tracing survey, plus
# the two structural ones a code-building agent cannot work without. Each is
# stated in the form "SUBJECT <relation> OBJECT" so a reader never has to guess
# the direction — WARP had to enforce directionality per web at write time
# because its relation names did not say which way they pointed.
RELATIONS = {
    "supports":    "SUBJECT is evidence for OBJECT",
    "derives":     "SUBJECT was produced from OBJECT by transformation",
    "depends_on":  "SUBJECT needs OBJECT to work",
    "contradicts": "SUBJECT conflicts with OBJECT; both remain readable",
    "invalidates": "SUBJECT makes OBJECT no longer true from a point in time",
    "triggers":    "SUBJECT caused OBJECT to happen",
    "updates":     "SUBJECT changes the state OBJECT holds",
    "contains":    "SUBJECT holds OBJECT (folder, file, module, project)",
    "defines":     "SUBJECT declares OBJECT (a symbol, a test, an intention)",
}

# An attribute fact — "this thing has this property" — carries no object. It is
# the same row with `object` left null, rather than a second table, because two
# shapes for one idea is how a store ends up with two of everything.
ATTRIBUTE = "has"
RELATIONS[ATTRIBUTE] = "SUBJECT has the property named in `key` with `value`"


class SchemaError(ValueError):
    """A fact the vocabulary does not allow.

    Intention: refused at the door with a message that says what is allowed.
    WARP's own experience is the argument — schema-invalid tags written by an
    aggregator stopped the whole system from launching, and the error at the
    time did not name them.
    """


# Intention: the identity of a fact — what makes two assertions the SAME
# assertion rather than two. Deliberately excludes time and provenance: the
# same claim made twice by different runs is one fact with two sources, not
# two facts. This is what stops the 399,128-tag duplication WARP measured.
def fact_key(subject: str, relation: str, obj: str | None, key: str | None,
             value: object) -> str:
    material = canonical([subject, relation, obj or "", key or "", value])
    return sha256_hex(material.encode("utf-8"))[:32]


# Intention: one gate for everything entering the store. Cheap checks only —
# vocabulary, presence, and the shape of a magnitude — because this runs on
# every fact and a validator that costs more than the write is a validator
# somebody switches off.
def validate(fact: dict) -> dict:
    subject = str(fact.get("subject") or "").strip()
    relation = str(fact.get("relation") or "").strip()
    if not subject:
        raise SchemaError("a fact needs a subject")
    if relation not in RELATIONS:
        raise SchemaError(
            f"unknown relation {relation!r}; the vocabulary is: {', '.join(sorted(RELATIONS))}"
        )
    if relation == ATTRIBUTE:
        if not str(fact.get("key") or "").strip():
            raise SchemaError("an attribute fact needs a key")
    elif not str(fact.get("object") or "").strip():
        raise SchemaError(f"relation {relation!r} needs an object")
    confidence = fact.get("confidence")
    if confidence is not None and not (
        isinstance(confidence, int) and not isinstance(confidence, bool) and 1 <= confidence <= 1000
    ):
        raise SchemaError("confidence is a magnitude 1..1000, or absent")
    return fact


# The projected view. Nothing in here is the original — it is rebuilt from the
# fact lane on demand — so it may be dropped, changed or re-indexed freely, and
# the DDL can evolve without a migration dance.
#
# Intention notes, per column:
#   key         identity of the claim, so the same claim twice is one row
#   subject/relation/object   the claim itself
#   attr/value  the attribute form; small values only, big ones go to evidence
#   evidence    digest into the evidence lane — the store holds facts, not payloads
#   confidence  a magnitude, never a flag (Smooth)
#   valid_from / valid_to     when the claim was true; null valid_to = still true
#   recorded_at the OTHER time axis: when we learned it. Both are needed to ask
#               "what did we believe when that decision was made"
#   seq/run/stamp  which recorded entry asserted it, and under which versions
# Intention (BUILD_LOG 1656c): the parts above are what a fact holds; the KG keeps them in the record's own small form
# (warp2/store/small_kg/) - the view tables that once held them are gone with the view.
