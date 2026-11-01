# WARP2/warp2/tags/rules.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/tags/rules.py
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

WHEN_KEYS = ("attr", "relation", "subject_prefix", "kind", "passed")
VALUES = ("$value", "$object", "$attr", "$kind")


def check(family: str, rule: dict, name: str) -> str:
    """Intention: "" when the rule is one code can apply, else why not."""
    if not known(family):
        return f"no family named {family!r}"
    when, gives = rule.get("when"), rule.get("gives")
    if not isinstance(when, dict) or not when or any(k not in WHEN_KEYS for k in when):
        return f"`when` must use only {', '.join(WHEN_KEYS)}"
    if not isinstance(gives, dict) or gives.get("attr") != name:
        return "`gives` must give this tag type's own name as its attr"
    value = str(gives.get("value") or "")
    if not value or (value.startswith("$") and value not in VALUES) or len(value.split()) > 4:
        return f"`gives` value must be one of {', '.join(VALUES)} or a plain word or two"
    if when.get("attr") == name:
        return "a rule may not match the tag it gives — it would feed itself"
    return ""


def reads(rule: dict) -> set:
    """Intention: the attributes a rule reads (what can set it off)."""
    return {str(rule["when"]["attr"])} if "attr" in (rule.get("when") or {}) else set()


def layered(rules: dict, name: str, rule: dict) -> bool:
    """Whether adding this rule keeps the rules layered — no loop through any chain of rules.

    Intention: a rule reads attributes and gives one; draw an arrow from each
    read to what it gives; a loop means applying could go round for ever.
    """
    arrows: dict = {}
    for other, one in list(rules.items()) + [(name, rule)]:
        for read in reads(one):
            arrows.setdefault(read, set()).add(str(one["gives"]["attr"]))
    start = str(rule["gives"]["attr"])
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


def matches(rule: dict, event: dict) -> bool:
    """Intention: whether one event (a fact, or a settled piece of work) sets this rule off."""
    for key, want in (rule.get("when") or {}).items():
        if key == "subject_prefix":
            if not str(event.get("subject") or "").startswith(str(want)):
                return False
        elif key == "passed":
            if bool(event.get("passed")) != bool(want):
                return False
        elif str(event.get(key) or "") != str(want):
            return False
    return True


def value_of(rule: dict, event: dict) -> str:
    """Intention: the value the tag is given, from the event or as written."""
    value = str(rule["gives"]["value"])
    return str(event.get(value[1:]) or "") if value.startswith("$") else value
