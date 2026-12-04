# WARP3/warp2/tags/repair.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/repair.py
#  Used by   : warp2/work/side/turn_judge.py (the newest things, as the judge reads them);
#              warp2/work/side/tag_repair.py (older things, the whole KG gone over in turn); tests.
#  Uses      : warp2/tags/apply.py (Applier - the tag types applied by code), warp2/tags/types.py (TypeBook);
#              the store (current, applier).
#  Description:
#    TAG REPAIR: A THING'S TAGS PUT RIGHT BY WHAT THE TAG TYPES SAY NOW. Tags are applied by code when a fact is
#    written (apply.py). But tag types go on being made, and a thing written before a type existed never got that
#    type's tag - and a thing written by a process with no applier got none. Repair offers every fact that is true
#    of the thing to the tag types again, as it was offered when it was written: each type whose rule matches and
#    whose tag is missing puts it on. What is already there is left as it is; nothing is taken off here.
#    A check's outcome (the judge's verdict on a turn) is offered the same way, to the types of the check family.
#  User intention (Andrew, 2026-12-04 01:17): "Let's have tag repair happen on the judge step and keep it elsewhere
#    in a deeper way the judge will be for the newest and the other will be for older things." BUILD_LOG 2613.
# ============================================================================
"""A thing's tags repaired: every fact true of it offered again to the tag types as they stand now."""
from __future__ import annotations

TAG_HEAD = "tag:"
STATED = "user_intention"


def applier_of(store):
    """Intention: the store's own applier; one made for it when it was opened without (a turn done in spare
    memory opens the store bare)."""
    if getattr(store, "applier", None) is None:
        from warp2.tags.apply import Applier
        from warp2.tags.types import TypeBook
        store.applier = Applier(store, TypeBook(store.state))
    return store.applier


def known(store, thing: str) -> bool:
    """Intention: whether the KG holds anything of this name - a name it holds nothing of is not a thing to repair."""
    return bool(thing) and not str(thing).startswith(TAG_HEAD) and bool(store.current(subject=str(thing)))


def repair_thing(store, thing: str) -> int:
    """Intention: every fact true of the thing now offered to the tag types again; how many tags were put on."""
    if not known(store, thing):
        return 0
    applier, put = applier_of(store), 0
    for row in list(store.current(subject=str(thing))):
        event = {"subject": str(thing), "relation": row.get("relation"), "object": row.get("object"),
                 "attr": row.get("attr"), "value": row.get("value")}
        put += int(applier.on("write", event) or 0)
        if row.get("attr") == STATED:
            put += int(applier.on("stated", event) or 0)
    return put


def after_a_check(store, thing: str, kind: str, passed: bool) -> int:
    """Intention: a judged outcome offered to the tag types of the check family for the thing it was about."""
    if not known(store, thing):
        return 0
    return int(applier_of(store).on("check", {"subject": str(thing), "kind": str(kind), "passed": bool(passed)}) or 0)
