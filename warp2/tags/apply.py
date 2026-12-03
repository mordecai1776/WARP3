# WARP3/warp2/tags/apply.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/apply.py
#  Used by   : warp2/store/store.py (after each fact — "write" and "stated"),
#              warp2/work/loop.py (after each settled unit — "use", "check"),
#              warp2/research/look.py (a finding — "research"),
#              warp2/make/stage.py (a judged stage — "make").
#  Uses      : warp2/tags/{types,rules}.py, the store's one door.
#  Description:
#    Tags applied, by code, always: when an action happens, every made tag
#    type of that action's family whose rule matches puts its tag on the
#    thing it is about (written through the store, so it is in tags like
#    everything else). What it writes is applied in rounds until nothing new
#    comes of it — the rules are layered (rules.py), so the rounds end. The
#    built-in types are applied by their own code already.
#  User intention (Andrew, 2026-09-24): "Most of all of their application
#    should be automated."
# ============================================================================
from __future__ import annotations

from warp2.tags import rules as rule_forms


def _asks_tags(kind: dict) -> bool:
    """Intention (BUILD_LOG 2264): whether a tag type's rule looks at the tags its thing already has."""
    when = (kind.get("rule") or {}).get("when") or {}
    return "has_tag" in when or "lacks_tag" in when


class Applier:
    """The tag types, applied when their action happens."""

    def __init__(self, store, book) -> None:
        """Intention: the store it writes through and the book of types it applies."""
        self.store, self.book = store, book
        self.busy = False
        self.applied = 0
        self.uses: dict[str, int] = {}

    def _present_tags(self, subject: str) -> set:
        """Intention: the attribute and relation names currently held on `subject` in the KG."""
        if not subject or self.store is None:
            return set()
        out = set()
        for row in self.store.current(subject=subject):
            if row.get("attr"):
                out.add(str(row["attr"]))
            if row.get("relation"):
                out.add(str(row["relation"]))
        return out

    def _apply_one(self, kind: dict, one: dict) -> dict | None:
        """Intention: apply one matching tag type rule (`attribute`, `connection`/`relation`, `exclude`, `time`,
        `mandatory`, or `alteration`), respecting the `temporary_until_proven` safeguard."""
        name = kind["name"]
        if kind.get("temporary_until_proven"):
            limit = int(kind.get("use_limit") or 16)
            if self.uses.get(name, 0) >= limit:
                return None
        rule = kind["rule"]
        subject = str(one.get("subject") or "")
        mech = rule_forms.mechanism_of(rule)
        gives = rule.get("gives") or {}
        if mech in ("connection", "relation"):
            rel = str(gives.get("relation") or "depends_on")
            obj = rule_forms.value_of(rule, one)
            if not obj:
                return None
            if any(r.get("object") == obj for r in self.store.current(subject=subject, relation=rel)):
                return None
            self.store.assert_fact(subject, rel, obj)
            wrote = {"subject": subject, "relation": rel, "object": obj}
        elif mech == "exclude":
            value = rule_forms.value_of(rule, one) or "excluded"
            existing = self.store.current(subject=subject, attr="excluded_from")
            if existing and existing[0].get("value") == value:
                return None
            self.store.assert_fact(subject, "has", attr="excluded_from", value=value)
            wrote = {"subject": subject, "relation": "has", "attr": "excluded_from", "value": value}
        elif mech == "mandatory":
            required = str(gives.get("value") or "user_intention")
            if not self.store.current(subject=subject, attr=required):
                self.store.assert_fact(subject, "has", attr="missing_mandatory", value=required)
                wrote = {"subject": subject, "relation": "has", "attr": "missing_mandatory", "value": required}
            else:
                return None
        elif mech == "alteration":
            op = str(one.get("operation") or gives.get("value") or "touch")
            before = str(one.get("before") or "")
            after = str(one.get("after") or "")
            span = f"{op}:{before}->{after}" if (before or after) else op
            attr = str(gives.get("attr") or "altered")
            self.store.assert_fact(subject, "has", attr=attr, value=span)
            wrote = {"subject": subject, "relation": "has", "attr": attr, "value": span}
        else:
            value = rule_forms.value_of(rule, one)
            if not value:
                return None
            attr = str(gives.get("attr") or name)
            existing = self.store.current(subject=subject, attr=attr)
            if existing and existing[0].get("value") == value:
                return None
            self.store.assert_fact(subject, "has", attr=attr, value=value)
            wrote = {"subject": subject, "relation": "has", "attr": attr, "value": value}
        self.uses[name] = self.uses.get(name, 0) + 1
        if kind.get("temporary_until_proven"):
            self.store.assert_fact(subject, "has", attr="temporary_until_proven", value=name)
        return wrote

    def _prove_temporary_on(self, subject: str) -> None:
        """Intention: when a check or make passes on `subject`, any `temporary_until_proven` tag type on it is proven."""
        if not subject or self.store is None or not hasattr(self.book, "prove"):
            return
        for row in self.store.current(subject=subject, attr="temporary_until_proven"):
            tag_name = str(row.get("value") or "")
            if tag_name and tag_name in self.book.types and self.book.types[tag_name].get("temporary_until_proven"):
                self.book.prove(tag_name, why=f"proven on {subject}")

    def on(self, family: str, event: dict) -> int:
        """Intention: every matching rule of this family applied to the event's thing, in rounds; how many tags."""
        if self.busy:
            return 0
        self.busy = True
        try:
            if family == "touch" and event.get("subject"):
                op = str(event.get("operation") or "touch")
                before = str(event.get("before") or "")
                after = str(event.get("after") or "")
                span = f"{op}:{before}->{after}" if (before or after) else op
                self.store.assert_fact(str(event["subject"]), "has", attr="altered", value=span)
                self.store.assert_fact(str(event["subject"]), "has", attr="alteration_op", value=op)
            if family in ("check", "make") and event.get("passed") and event.get("subject"):
                self._prove_temporary_on(str(event["subject"]))
            count, events = 0, [event]
            while events:
                fresh = []
                for one in events:
                    subject = str(one.get("subject") or "")
                    if not subject:
                        continue
                    kinds = self.book.by_family(family)
                    # Intention (BUILD_LOG 2264, measured: assemble_webs' "tags" 2,600-4,566 s a turn, about 1.7 s for
                    # each edge it wrote): the thing's present tags are read - every fact it stands under, thousands
                    # for a web's tag - only when a rule of this family asks about tags (has_tag / lacks_tag). No
                    # other rule reads them, so which rules match is the same; a write no such rule looks at no
                    # longer reads the whole thing back.
                    present = self._present_tags(subject) if any(_asks_tags(kind) for kind in kinds) else set()
                    for kind in kinds:
                        rule = kind["rule"]
                        if not rule_forms.matches(rule, one, present_tags=present):
                            continue
                        wrote = self._apply_one(kind, one)
                        if wrote is None:
                            continue
                        count += 1
                        if wrote.get("attr"):
                            present.add(str(wrote["attr"]))
                        if family == "write":
                            fresh.append(wrote)
                events = fresh
            self.applied += count
            return count
        finally:
            self.busy = False


def note_file_alteration(store, path: str, operation: str, before: str = "",
                         after: str = "", kind: str = "", note: str = "",
                         at: str = "") -> int:
    """Record an automated file alteration log tag in the KG whenever anything touches a file.

    Intention (Andrew, 2026-11-10 19:13-19:15): "There should be alteration logs
    for every file. Are those in there, under the tag, under the knowledge
    graph? ... We need to automate it for every time anything touches a file."
    Each touch asserts the file's `alteration` attribute in the store (which
    supersedes the previous live `alteration` while keeping the entire history
    of alterations in `store.history(path)` and in the dehydrated tag lane),
    and fires the `touch` tag family on the store's applier.
    """
    if store is None or not path or not hasattr(store, "assert_fact"):
        return 0
    from warp2.util import now_iso
    when = str(at or now_iso())
    span = f"{str(before)}->{str(after)}" if (before or after) else "touched"
    tag_Part = f" ({kind})" if kind else ""
    note_part = f": {str(note)}" if note else ""
    summary = f"{when} {operation} {span}{tag_Part}{note_part}"
    store.assert_fact(str(path), "has", attr="alteration", value=summary, valid_from=when)
    store.assert_fact(str(path), "has", attr="alteration_op", value=str(operation), valid_from=when)
    store.assert_fact(str(path), "has", attr="altered", value=f"{operation}:{span}", valid_from=when)
    applier = getattr(store, "applier", None)
    if applier is not None:
        applier.on("touch", {
            "subject": str(path),
            "operation": str(operation),
            "before": str(before),
            "after": str(after),
            "kind": str(kind),
            "at": when,
            "value": summary,
        })
    return 1
