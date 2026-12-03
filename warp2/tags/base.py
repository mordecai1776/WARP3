# WARP3/warp2/tags/base.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/base.py
#  Used by   : warp2/tags/{tree,facts,types,families,dehydrate}.py.
#  Uses      : warp2/tags/ids.py.
#  Description:
#    The base tag types every other tag is built from. Each is a tag whose
#    type is the one root signature "type" and whose data is the signature of
#    its name, so even the base types are in the three-type form. In a stored
#    entry a base type is written by its name, since its id follows from it.
#  User intention (Andrew, 2026-09-24): "tags that hold tag type and one thing
#    of data".
# ============================================================================
from __future__ import annotations

from warp2.tags.ids import of_sig, of_tag

ROOT = "type"

# Intention: the base types, and what each is for.
NAMES = {
    "thing": "a thing the KG knows about; its data is the signature of its name",
    "relation": "a way two things are tied (supports, contains ...); its data is the relation's name",
    "attribute": "a property a thing has (status, kind ...); its data is the property's name",
    "stated_at": "a fact became true at this time",
    "ended_at": "a fact stopped being true at this time",
    "why": "the reason for what it is on",
    "run": "the run that wrote what it is on",
    "stamp": "the stamp of the process that wrote it",
    "confidence": "how strongly it is believed, 1 to 1000",
    "evidence": "the digest of the kept bytes behind it",
    "key": "the store's own key for a fact, kept when it cannot be worked out again",
    "kept": "an old record entry that was not a fact, kept as it was",
    "tag_type": "a tag type made in the tag system; its data is its name",
    "family": "a family of tag types, set by the action that applies them",
    "in_family": "the family a tag type belongs to",
    "rule": "when a tag type applies, as code can read it",
    "made_by": "who made a tag type (a model, every model, or Andrew)",
    "web": "a web tag: things joined by use, meaning or a task",
    "seq": "the order number a caller gave a fact",
    "use": "one settled piece of work, as the webs record it",
    "used_in": "a tag was in the context of this piece of work",
    "share": "how big a part a tag played in that context",
    "passed": "whether the work passed",
    "work_kind": "the kind of work",
    "valued": "a value carried by a fact that is not a plain property (a relation with a value)",
    "with_attr": "a property name carried by a fact that is not a plain property",
    "proof": "how the fact is known, 0 to 5 (warp2/tags/grounding.py); 5 and 4 are ground truth",
    # Intention (Andrew, 2026-10-29; BUILD_LOG 908): the repeating of a fact reduced to the knowledge that it repeated.
    "repeated": "a fact was said again this many times; its data is the count",
    "first": "the first time of what it is on",
    "last": "the last time of what it is on",
    "temporary_until_proven": "a newly proposed tag type or build under limited-use safeguard until proven",
    "use_limit": "the maximum uses allowed while a tag type is temporary_until_proven",
    "proven_at": "when a temporary_until_proven tag type was proven",
}


def id_of(name: str) -> str:
    """Intention: a base type's id — the tag of the root signature and its name."""
    return of_tag(of_sig(ROOT), of_sig(name))


BASE = {name: id_of(name) for name in NAMES}
BY_ID = {value: name for name, value in BASE.items()}
