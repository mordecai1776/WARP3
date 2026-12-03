# WARP3/warp2/tags/rules.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/rules.py
#  Used by   : warp2/tags/{types,apply,proposals}.py.
#  Uses      : warp2/tags/families.py.
#  Description:
#    What a tag type's rule may say, so code can always apply it. A rule is
#    one Datalog-like line: when an event of its family matches `when`, the
#    thing it is about gets the tag named in `gives`:
#      {"when": {"attr": "status"} | {"relation": "supports"} |
#               {"subject_prefix": "skill:"} | {"kind": "build", "passed": true},
#       "gives": {"attr": "<the tag type's name>", "value": "$value" |
#                 "$object" | "$attr" | "$kind" | "<a plain word>"}}
#    Two checks keep the automatic application from running away:
#      - a rule may not match what it gives (it would feed itself);
#      - rules are layered: a new rule is refused if what it gives is read,
#        directly or through other rules, by a rule it reads from — so every
#        round of applying ends (stratified, as in Datalog).
#  User intention (Andrew, 2026-09-24): "their application should be
#    automatic".
# ============================================================================
from __future__ import annotations

from warp2.tags.families import known

WHEN_KEYS = ("attr", "relation", "value", "subject_prefix", "kind", "passed", "operation", "has_tag", "lacks_tag", "after", "before")
VALUES = ("$value", "$object", "$attr", "$kind", "$operation", "$after", "$before", "$at")
MECHANISMS = ("attribute", "time", "exclude", "relation", "mandatory", "connection", "alteration")


def mechanism_of(rule: dict) -> str:
    """Intention: which specialty mechanism a rule executes ('attribute' when not stated)."""
    gives = rule.get("gives") or {}
    mech = str(gives.get("mechanism") or rule.get("mechanism") or "attribute")
    return mech if mech in MECHANISMS else "attribute"


def check(family: str, rule: dict, name: str) -> str:
    """Intention: "" when the rule is one code can apply, else why not."""
    if not known(family):
        return f"no family named {family!r}"
    when, gives = rule.get("when"), rule.get("gives")
    if not isinstance(when, dict) or not when or any(k not in WHEN_KEYS for k in when):
        return f"`when` must use only {', '.join(WHEN_KEYS)}"
    if not isinstance(gives, dict):
        return "`gives` must be a dict"
    mech = str(gives.get("mechanism") or rule.get("mechanism") or "attribute")
    if mech not in MECHANISMS:
        return f"`mechanism` must be one of {', '.join(MECHANISMS)}"
    if mech in ("connection", "relation"):
        rel = str(gives.get("relation") or "")
        obj = str(gives.get("object") or gives.get("value") or "")
        if not rel or not obj:
            return "`connection`/`relation` mechanism must state `relation` and `object` (or `value`)"
        return ""
    if mech in ("exclude", "time", "mandatory", "alteration"):
        attr = str(gives.get("attr") or name)
        if not attr:
            return "`gives` must state an attribute name"
    elif gives.get("attr") != name:
        return "`gives` must give this tag type's own name as its attr"
    value = str(gives.get("value") or "")
    if not value or (value.startswith("$") and value not in VALUES) or len(value.split()) > 6:
        return f"`gives` value must be one of {', '.join(VALUES)} or a plain word or two"
    if when.get("attr") == name:
        return "a rule may not match the tag it gives — it would feed itself"
    return ""


def reads(rule: dict) -> set:
    """Intention: the attributes a rule reads (what can set it off)."""
    when = rule.get("when") or {}
    out = set()
    for key in ("attr", "has_tag", "lacks_tag"):
        if key in when and when[key]:
            out.add(str(when[key]))
    return out


def layered(rules: dict, name: str, rule: dict) -> bool:
    """Whether adding this rule keeps the rules layered — no loop through any chain of rules.

    Intention: a rule reads attributes and gives one; draw an arrow from each
    read to what it gives; a loop means applying could go round for ever.
    """
    arrows: dict = {}
    for _other, one in list(rules.items()) + [(name, rule)]:
        gave = str((one.get("gives") or {}).get("attr") or _other)
        for read in reads(one):
            arrows.setdefault(read, set()).add(gave)
    start = str((rule.get("gives") or {}).get("attr") or name)
    seen, frontier = set(), [start]
    while frontier:
        at = frontier.pop()
        for nxt in arrows.get(at, ()):
            if nxt in reads(rule) or nxt == start:
                return False
            if nxt not in seen:
                seen.add(nxt)
                frontier.append(nxt)
    return not (reads(rule) & {start})


def matches(rule: dict, event: dict, present_tags: set | None = None) -> bool:
    """Intention: whether one event (a fact, a file touch, a time check, or a settled piece of work) sets this rule off."""
    tags = present_tags if present_tags is not None else set(event.get("present_tags") or ())
    for key, want in (rule.get("when") or {}).items():
        if key == "subject_prefix":
            if not str(event.get("subject") or "").startswith(str(want)):
                return False
        elif key == "passed":
            if bool(event.get("passed")) != bool(want):
                return False
        elif key == "has_tag":
            if str(want) not in tags:
                return False
        elif key == "lacks_tag":
            if str(want) in tags:
                return False
        elif key == "after":
            at = str(event.get("at") or "")
            if not at or at < str(want):
                return False
        elif key == "before":
            at = str(event.get("at") or "")
            if not at or at > str(want):
                return False
        elif key == "operation":
            op = str(event.get("operation") or "")
            if op != str(want) and not (str(want) == "write" and op in ("create", "modify")):
                return False
        elif str(event.get(key) or "") != str(want):
            return False
    return True


def value_of(rule: dict, event: dict) -> str:
    """Intention: the value the tag is given, from the event or as written."""
    gives = rule.get("gives") or {}
    raw = str(gives.get("value") or gives.get("object") or "")
    return str(event.get(raw[1:]) or "") if raw.startswith("$") else raw
