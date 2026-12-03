# WARP3/warp2/tags/facts.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/facts.py
#  Used by   : warp2/tags/lane.py (every write to the KG), warp2/tags/convert.py,
#              warp2/store/small_kg/roles.py (said: where each part of a fact sits).
#  Uses      : warp2/tags/tree.py, warp2/store/schema.py (fact_key).
#  Description:
#    How the KG is written in the three types, and read back exactly.
#      a thing          -> tag(thing, signature of its name)
#      "A supports B"   -> tag( tag( tag(relation, "supports"), thing B ), thing A )
#                          the type holds the relation and one end, the data the other
#      "A status=built" -> tag( tag( tag(attribute, "status"), "built" ), thing A )
#      it became true   -> tag( tag(stated_at, time), the fact )  — the event
#      its details      -> confidence, evidence, run, stamp, each a signature
#                          signed onto the event: tag( tag(run, "x"), event )
#      it ended         -> tag( tag(ended_at, time), the fact ), with its why
#                          signed onto that: tag( tag(why, reason), ended )
#    The store's key is worked out again from the fact; only when it cannot be
#    (the value was too big and kept as evidence) is it signed on as well.
#  User intention (Andrew, 2026-09-24): "All of the kg and its parts should be
#    in the form of the 3 tag types."
# ============================================================================
from __future__ import annotations

from warp2.tags.tree import Read, Tree

STATED, ENDED, KEPT = "stated", "ended", "kept"
# Intention (BUILD_LOG 908): a fact said again — the repeats reduced to the knowledge that it repeated.
REPEATED = "repeated"

# Intention: the details of a fact event that are signatures, in the order written.
DETAILS = ("confidence", "evidence", "run", "stamp", "seq", "proof")


def _key_of(subject, relation, obj, attr, value) -> str:
    """Intention: the key the store gives this fact."""
    from warp2.store.schema import fact_key
    return fact_key(subject, relation, obj, attr, value)


def _fact(tree: Tree, subject: str, relation: str, obj, attr, value) -> int:
    """The fact itself, as a tag on its thing.

    Intention: a plain property (has, a name, maybe a value, no object) is
    the short form. Anything else is the relation — with its object when it
    has one — and then, layer on layer, the property name and the value it
    also carries, so every field the store allows comes back.
    """
    thing = tree.tag("thing", tree.sig(subject))
    if relation == "has" and obj is None and attr not in (None, ""):
        name = tree.tag("attribute", tree.sig(attr))
        kind = name if value is None else tree.tag(name, tree.sig(value))
        return tree.tag(kind, thing)
    rel = tree.tag("relation", tree.sig(relation))
    kind = rel if obj is None else tree.tag(rel, tree.tag("thing", tree.sig(obj)))
    if attr not in (None, ""):
        kind = tree.tag(tree.tag("with_attr", tree.sig(attr)), kind)
    if value is not None:
        kind = tree.tag(tree.tag("valued", tree.sig(value)), kind)
    return tree.tag(kind, thing)


def stated(row: dict) -> tuple:
    """(records, act) for one fact becoming true, with all its details."""
    tree = Tree()
    subject, relation = str(row["subject"]), str(row["relation"])
    obj, attr, value = row.get("object"), row.get("attr"), row.get("value")
    fact = _fact(tree, subject, relation, obj, attr, value)
    event = tree.tag(tree.tag("stated_at", tree.sig(row.get("valid_from") or "")), fact)
    for name in DETAILS:
        if row.get(name) not in (None, ""):
            tree.on(name, row[name], event)
    if row.get("key") and row["key"] != _key_of(subject, relation, obj, attr, value):
        tree.on("key", row["key"], event)
    return tree.records, [STATED, event]


def ended(key: str, reason: str, at: str, row: dict | None) -> tuple:
    """(records, act) for one fact ending; `row` is the fact as it stood, when known."""
    tree = Tree()
    if row:
        fact = _fact(tree, str(row["subject"]), str(row["relation"]), row.get("object"),
                     row.get("attr"), row.get("value"))
        known = _key_of(row["subject"], row["relation"], row.get("object"), row.get("attr"), row.get("value"))
    else:
        fact, known = tree.tag("key", tree.sig(key)), ""
    end = tree.tag(tree.tag("ended_at", tree.sig(at or "")), fact)
    tree.on("why", reason or "", end)
    if key != known:
        tree.on("key", key, end)
    return tree.records, [ENDED, end]


def repeated(key: str, count: int, first: str, last: str, row: dict | None) -> tuple:
    """(records, act) for one fact said again `count` times between `first` and `last`; `row` is the fact when known.

    Intention (Andrew, 2026-10-29): "if there is repeated data, it should be the same tag over and over again. And
    there should be a system to handle times where it is just that same repeated, like a web tag ... to reduce that
    repeating down to just a knowledge of that it did repeat." This is that tag: tag( tag(repeated, count), the fact ),
    with first and last signed on.
    """
    tree = Tree()
    if row:
        fact = _fact(tree, str(row["subject"]), str(row["relation"]), row.get("object"),
                     row.get("attr"), row.get("value"))
        known = _key_of(row["subject"], row["relation"], row.get("object"), row.get("attr"), row.get("value"))
    else:
        fact, known = tree.tag("key", tree.sig(key)), ""
    event = tree.tag(tree.tag(REPEATED, tree.sig(str(int(count)))), fact)
    tree.on("first", first or "", event)
    tree.on("last", last or "", event)
    if key != known:
        tree.on("key", key, event)
    return tree.records, [REPEATED, event]


def kept(raw: str) -> tuple:
    """Intention: an old entry that was not a fact, kept as one signature."""
    tree = Tree()
    return tree.records, [KEPT, tree.tag("kept", tree.sig(raw))]


def _read_fact(read: Read, fact) -> dict:
    """Intention: subject, relation, object, attr and value back out of a fact tag."""
    thing = read.data(fact)
    row = {"subject": read.value(read.data(thing)), "object": None, "attr": None, "value": None}
    kind = read.type(fact)
    if read.base(read.type(kind)) == "attribute":
        row.update(relation="has", attr=read.value(read.data(kind)))
        return row
    if isinstance(read.type(kind), int) and read.base(read.type(read.type(kind))) == "attribute":
        row.update(relation="has", attr=read.value(read.data(read.type(kind))), value=read.value(read.data(kind)))
        return row
    # Intention: the layers peeled off, outermost first: the value, then the property name.
    while isinstance(read.type(kind), int) and read.base(read.type(read.type(kind))) in ("valued", "with_attr"):
        layer = read.type(kind)
        row["value" if read.base(read.type(layer)) == "valued" else "attr"] = read.value(read.data(layer))
        kind = read.data(kind)
    if read.base(read.type(kind)) == "relation":
        row["relation"] = read.value(read.data(kind))
    else:
        row.update(relation=read.value(read.data(read.type(kind))), object=read.value(read.data(read.data(kind))))
    return row


def read(records: list, act: list) -> dict:
    """The fact entry these records say, in the form the store's view applies.

    Intention: the exact row the store wrote — same fields, same absent ones.
    """
    tree = Read(records)
    kind, place = act[0], act[1]
    signed = tree.on(place)
    if kind == KEPT:
        return {"fact": KEPT, "raw": tree.value(tree.data(place))}
    at = tree.value(tree.data(tree.type(place)))
    fact = tree.data(place)
    if kind == REPEATED:
        if tree.base(tree.type(fact)) == "key":
            key = tree.value(tree.data(fact))
        else:
            row = _read_fact(tree, fact)
            key = signed.get("key") or _key_of(row["subject"], row["relation"], row["object"],
                                               row["attr"], row["value"])
        return {"fact": "repeated", "key": key, "count": int(at or 0),
                "first": signed.get("first") or None, "last": signed.get("last") or None}
    if kind == ENDED:
        if tree.base(tree.type(fact)) == "key":
            key = tree.value(tree.data(fact))
        else:
            row = _read_fact(tree, fact)
            key = signed.get("key") or _key_of(row["subject"], row["relation"], row["object"],
                                               row["attr"], row["value"])
        return {"fact": "invalidate", "key": key, "reason": signed.get("why", ""), "at": at}
    row = _read_fact(tree, fact)
    row["key"] = signed.get("key") or _key_of(row["subject"], row["relation"], row["object"],
                                              row["attr"], row["value"])
    row["valid_from"] = at
    for name in DETAILS:
        if name in signed:
            row[name] = int(signed[name]) if name in ("confidence", "seq", "proof") else signed[name]
    return {"fact": "assert", "row": {k: v for k, v in row.items() if v not in (None, "")}}


def said(records: list, act: list) -> dict:
    """What one entry says, part by part, for every kind of entry alike.

    Intention (BUILD_LOG 1656c; Andrew 2026-11-15 13:59: "The KG should be the dehydrated tag one"): the small KG
    answers from the record's own tags, so it reads where each part of a fact sits in a web form - the fact's
    subject, relation, object, attr and value for an end and a repeat too (`read` gives only their key), the time
    or count the event holds, its signed details, and the key when it is signed on. A kept entry gives its one
    signature; an end or repeat known only by its key gives the key and no row.
    """
    tree = Read(records)
    kind, place = act[0], act[1]
    if kind == KEPT:
        return {"kind": KEPT, "raw": tree.value(tree.data(place))}
    signed = tree.on(place)
    at = tree.value(tree.data(tree.type(place)))
    fact = tree.data(place)
    if kind != STATED and tree.base(tree.type(fact)) == "key":
        return {"kind": kind, "row": None, "key": tree.value(tree.data(fact)), "at": at, "signed": signed}
    return {"kind": kind, "row": _read_fact(tree, fact), "key": signed.get("key"), "at": at, "signed": signed}

