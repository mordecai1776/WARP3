# WARP2/warp2/store/schema.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/store/schema.py
#  Used by   : warp2/store/projection.py (creates the tables), warp2/store/
#              store.py (validates every fact before it is asserted).
#  Uses      : warp2/util.py (canonical, sha256_hex); stdlib sqlite3.
#  Description:
#    What a fact is, which relations exist, and the shape of the projected
#    view. One file holds the vocabulary and the DDL, because a relation the
#    schema does not know is a relation the queries cannot use.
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

SCHEMA_VERSION = 1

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
DDL = [
    """
    CREATE TABLE IF NOT EXISTS fact (
        id          INTEGER PRIMARY KEY,
        key         TEXT NOT NULL,
        subject     TEXT NOT NULL,
        relation    TEXT NOT NULL,
        object      TEXT,
        attr        TEXT,
        value       TEXT,
        evidence    TEXT,
        confidence  INTEGER,
        valid_from  TEXT NOT NULL,
        valid_to    TEXT,
        reason      TEXT,
        recorded_at TEXT NOT NULL,
        seq         INTEGER,
        run         TEXT,
        stamp       TEXT,
        proof       INTEGER
    )
    """,
    # Intention: one row per claim WHILE IT IS TRUE. Keying on (key, valid_from)
    # was wrong and the test caught it: two assertions a microsecond apart have
    # different valid_from, so the same claim stored twice — the exact
    # duplication that put 399,128 tags on 56,150 nodes. A claim that is
    # invalidated and later asserted again DOES get a second row, because
    # becoming true again is a different fact about time.
    "CREATE UNIQUE INDEX IF NOT EXISTS fact_live ON fact(key) WHERE valid_to IS NULL",
    # Intention (Codex243): repeat/invalidation tags resolve the latest historical fact by key, including ended
    # rows; fact_live is partial and cannot serve that query, so closing a store otherwise scans all history per tag.
    "CREATE INDEX IF NOT EXISTS fact_history_key ON fact(key, id DESC)",
    "CREATE INDEX IF NOT EXISTS fact_subject ON fact(subject, relation)",
    "CREATE INDEX IF NOT EXISTS fact_object ON fact(object, relation)",
    # Intention: the hot query is "what is true NOW", and a partial index makes
    # it cost the same whether the store holds a thousand facts or ten million
    # superseded ones.
    "CREATE INDEX IF NOT EXISTS fact_current ON fact(subject) WHERE valid_to IS NULL",
    "CREATE INDEX IF NOT EXISTS fact_attr ON fact(subject, attr) WHERE attr IS NOT NULL",
    # Intention (BUILD_LOG 932): "every subject whose kind is X" is asked by the projects, leases, cookbook,
    # learned, participants and findings, and each asked for EVERY live `kind` row and threw most away —
    # measured 2026-10-29: pull_pictures spent ~88 s a turn, 1,260 turns, finding the request folder, which
    # is one `kind = project` row. The index answers (attr, value) among live rows, so the question costs
    # what its answer is, however many facts the store holds.
    "CREATE INDEX IF NOT EXISTS fact_attr_value ON fact(attr, value) WHERE valid_to IS NULL AND attr IS NOT NULL",
    """
    CREATE TABLE IF NOT EXISTS meta (
        name  TEXT PRIMARY KEY,
        value TEXT
    )
    """,
    # Intention (Andrew, 2026-10-29: "tags were meant to be a replacement for repeated data ... reduce that repeating
    # down to just a knowledge of that it did repeat"; BUILD_LOG 908): a fact said again is not written again — the
    # view counts the repeat here (count, first, last), and `unsealed` is how many repeats the lane has not been told
    # yet; they go to the lane as ONE `repeated` tag per fact when the store seals (store.flush_repeats).
    """
    CREATE TABLE IF NOT EXISTS repeat (
        key      TEXT PRIMARY KEY,
        count    INTEGER NOT NULL DEFAULT 0,
        first    TEXT,
        last     TEXT,
        unsealed INTEGER NOT NULL DEFAULT 0
    )
    """,
]

# Intention: text search over the small, human-readable part of a fact. FTS5
# ships with SQLite, so this costs nothing to have and answers the "what was
# that thing about..." question that neither an exact lookup nor a graph walk
# does well. Created separately because a build without FTS5 must degrade to a
# working store rather than to no store at all.
FTS_DDL = [
    "CREATE VIRTUAL TABLE IF NOT EXISTS fact_text USING fts5(subject, attr, value, content='')",
]
