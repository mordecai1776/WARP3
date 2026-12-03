# WARP3/warp2/tags/types.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/types.py
#  Used by   : warp2/tags/{apply,proposals}.py, warp2/run.py (`tag_type`),
#              warp2/ui (read only).
#  Uses      : warp2/record/journal.py (the tag system's own lane),
#              warp2/tags/{tree,rules,families}.py, warp2/util.py.
#  Description:
#    The tag types: what each is, its family, its rule, and who made it. Kept
#    in the tag system's own lane (state/store/tags/types.jsonl), apart from
#    the KG, and in the three types like everything else:
#      the type      tag(tag_type, "its name")
#      its family    tag( tag(in_family, tag(family, "use")), the type )
#      its rule, who made it, why, when — signatures signed onto the type
#      retired       tag( tag(ended_at, time), the type ), with its why
#    The types the warp's own code already applies (the tag network's words,
#    phrases and categories, helped, proven, findings ...) are written in as
#    built in, so the book says every kind of tag there is.
#    Only models (through proposals.py and the arbiter) and Andrew make new
#    types; code only applies them.
#  User intention (Andrew, 2026-09-24): "there is no real way to automate the
#    creation of them without building something on the same level of
#    complexity of a model".
# ============================================================================
from __future__ import annotations

import json
from pathlib import Path

from warp2.record.journal import Journal
from warp2.tags import rules as rule_forms
from warp2.tags.tree import Read, Tree

# Intention: the kinds of tag the warp's own code already applies, by family.
# Their rule names the code that applies them, since that code IS the rule.
BUILT_IN = (
    ("point", "write", "warp2/store/overgraph.py — a single word of a fact's text"),
    # Intention (BUILD_LOG 2482; Andrew, 2026-12-01: "then lets get the sentence parts in"): the part a word plays
    # in its sentence, FOUND and not declared - warp2/tags/sentences/ grows the roles from where words sit in the
    # warp's own prose and names each by its commonest word, so a role reads `the`, `is`, `not`, `it`. Code has
    # carried its kinds since 2026-09-23 (warp2/parts/atoms.py: FunctionDef, Assign, If); this is the same for
    # words. Applied where `point` is, on the words of a thing's text.
    ("role", "write", "warp2/tags/sentences/ — the part a word plays in its sentence, found from where it sits"),
    ("phrase", "write", "warp2/store/overgraph.py — a short phrase of a fact's text"),
    ("category", "write", "warp2/store/overgraph.py — a short value carried by many things (kind=, status=)"),
    ("old_web", "write", "warp2/webs/eat_old.py — which old web a thing's facts were in"),
    ("helped", "use", "warp2/store/helped.py — how work went when this tag was in its context"),
    ("used_with", "use", "warp2/webs/use_links.py — two tags used together, by how the work went"),
    ("web", "use", "warp2/webs/web_tags.py — a web tag formed by use, meaning or a task"),
    ("proven", "check", "warp2/gate + tests — proved_by / verified_bytes on exact bytes"),
    ("refused", "check", "the gate — refusals and refused_for:"),
    ("finding", "research", "warp2/research/look.py — what a source said, with its digest"),
    ("judged", "make", "warp2/make — every model's verdict on a stage"),
    ("intention", "stated", "warp2/ask — what Andrew said a thing is for"),
    # Intention (Andrew, 2026-10-29; BUILD_LOG 908): repeated data is the same tag again, and the repeating itself is
    # reduced to the knowledge that it repeated.
    ("repeated", "write", "warp2/store/store.py — a fact said again: how many times, first and last"),
    # Intention (Andrew, 2026-11-10 19:03-19:15): specialty tags for automated mechanisms in the KG:
    # alteration logs on every touch of a file, time tags, exclusion tags, mandatory user-intention tags,
    # connection tags, and the temporary-until-proven safeguard tag on newly proposed types/builds.
    ("alteration", "touch", "warp2/record/writes.py, warp2/store/index.py — every time anything touches a file: when, how, before and after"),
    ("time", "time", "warp2/tags/apply.py — a time mechanism that goes off or expires when its time is reached"),
    ("exclusion", "write", "warp2/tags/apply.py — excludes a thing from a slice or action while the tag is in place"),
    ("mandatory_intention", "touch", "warp2/tags/apply.py — user_intention is a mandatory tag on a file"),
    ("connection", "write", "warp2/tags/apply.py — automates a one-way connection relation when a tag is in place"),
    ("temporary_until_proven", "write", "warp2/tags/types.py, warp2/tags/apply.py — limited-use safeguard on a newly proposed tag type or build until proven"),
)

# Intention (Andrew, 2026-11-10 19:08): "add in some safeguards, maybe a limited use until proven system, something
# of that nature, or maybe have a tag itself that's like, oh, this is still a temporary build until proven".
TEMPORARY_USE_LIMIT = 16


def book_path(store_dir) -> Path:
    """Intention: state/store/tags/types.jsonl."""
    return Path(store_dir) / "tags" / "types.jsonl"


class TypeBook:
    """Every tag type, read from the tag system's own lane."""

    def __init__(self, store_dir, seed: bool = True) -> None:
        """Intention: the lane opened and read; the built-in types written in the first time (not by a reader: seed=False)."""
        self.lane = Journal(book_path(store_dir))
        self.types: dict = {}
        self._read()
        missing = [row for row in BUILT_IN if row[0] not in self.types] if seed else []
        for name, family, what in missing:
            self._declare(name, family, {"code": what}, "code (built in)", what)

    def _read(self) -> None:
        """Intention: the types as they stand, from every entry in order."""
        for entry in self.lane.entries():
            if not isinstance(entry.get("tags"), list) or not entry.get("act"):
                continue
            read, (kind, place) = Read(entry["tags"]), entry["act"]
            if kind == "declared":
                signed = read.on(place)
                name = read.value(read.data(place))
                family = ""
                for record in entry["tags"]:
                    if record[0] == "t" and record[2] == place and isinstance(record[1], int):
                        inner = entry["tags"][record[1]]
                        if inner[0] == "t" and inner[1] == "in_family":
                            family = read.value(read.data(inner[2]))
                temp = str(signed.get("temporary_until_proven") or "").lower() in ("true", "1", "yes")
                limit_str = str(signed.get("use_limit") or "")
                use_limit = int(limit_str) if limit_str.isdigit() else (TEMPORARY_USE_LIMIT if temp else 0)
                self.types[name] = {"name": name, "family": family,
                                    "rule": json.loads(signed.get("rule") or "{}"),
                                    "made_by": signed.get("made_by", ""), "why": signed.get("why", ""),
                                    "at": signed.get("stated_at", ""), "id": read.id(place),
                                    "temporary_until_proven": temp,
                                    "use_limit": use_limit}
            elif kind == "proven":
                signed = read.on(place)
                name = read.value(read.data(read.data(place)))
                if name in self.types:
                    self.types[name]["temporary_until_proven"] = False
                    self.types[name]["use_limit"] = 0
                    self.types[name]["proven_at"] = signed.get("proven_at", "")
                    self.types[name]["proven_why"] = signed.get("why", "")
            elif kind == "retired":
                name = read.value(read.data(read.data(place)))
                self.types.pop(name, None)

    def _declare(self, name: str, family: str, rule: dict, made_by: str, why: str,
                 temporary: bool = False, use_limit: int = 0) -> dict:
        """Intention: one type written into the lane, in tags, and into the book."""
        from warp2.util import now_iso
        tree = Tree()
        kind = tree.tag("tag_type", tree.sig(name))
        tree.tag(tree.tag("in_family", tree.tag("family", tree.sig(family))), kind)
        if temporary:
            tree.tag("temporary_until_proven", kind)
            tree.on("temporary_until_proven", "true", kind)
            tree.on("use_limit", str(int(use_limit or TEMPORARY_USE_LIMIT)), kind)
        tree.on("rule", json.dumps(rule, sort_keys=True), kind)
        tree.on("made_by", made_by, kind)
        tree.on("why", why, kind)
        tree.on("stated_at", now_iso(), kind)
        self.lane.append({"tags": tree.records, "act": ["declared", kind]})
        self.types = {}
        self._read()
        return self.types[name]

    def made(self) -> dict:
        """Intention: the types made by a model or Andrew — the ones code applies by their rule."""
        return {n: t for n, t in self.types.items() if "when" in t["rule"]}

    def declare(self, name: str, family: str, rule: dict, made_by: str, why: str,
                temporary: bool | None = None, use_limit: int = TEMPORARY_USE_LIMIT) -> dict:
        """A new tag type, if its rule is one code can apply and keeps the rules layered.

        Intention: the one door for making a type. Called for a model's
        proposal the arbiter took, or for Andrew; never by code on its own.
        Model-proposed types carry the `temporary_until_proven` safeguard by
        default (Andrew, 2026-11-10 19:08) until proven in work.
        """
        if name in self.types:
            return {"made": False, "why": f"there is already a tag type named {name!r}"}
        refused = rule_forms.check(family, rule, name)
        if refused:
            return {"made": False, "why": refused}
        others = {n: t["rule"] for n, t in self.made().items()}
        if not rule_forms.layered(others, name, rule):
            return {"made": False, "why": "it would make the rules go round in a loop"}
        is_temp = (str(made_by) not in ("Andrew", "code (built in)") if temporary is None else bool(temporary))
        return {"made": True, **self._declare(name, family, rule, made_by, why,
                                              temporary=is_temp,
                                              use_limit=use_limit if is_temp else 0)}

    def prove(self, name: str, why: str = "proven by passing work") -> dict:
        """Intention (Andrew, 2026-11-10 19:08): lift the `temporary_until_proven` safeguard once the tag type is proven."""
        from warp2.util import now_iso
        if name not in self.types:
            return {"proven": False, "why": "no such tag type"}
        tree = Tree()
        kind = tree.tag("tag_type", tree.sig(name))
        mark = tree.tag(tree.tag("proven_at", tree.sig(now_iso())), kind)
        tree.on("why", why, mark)
        tree.on("proven_at", now_iso(), mark)
        self.lane.append({"tags": tree.records, "act": ["proven", mark]})
        self.types = {}
        self._read()
        return {"proven": True, **self.types[name]}

    def retire(self, name: str, why: str) -> dict:
        """Intention: a type retired — ended with its why, never deleted; built-in ones stay."""
        from warp2.util import now_iso
        if name not in self.types or self.types[name]["made_by"] == "code (built in)":
            return {"retired": False, "why": "no such made type"}
        tree = Tree()
        kind = tree.tag("tag_type", tree.sig(name))
        end = tree.tag(tree.tag("ended_at", tree.sig(now_iso())), kind)
        tree.on("why", why, end)
        self.lane.append({"tags": tree.records, "act": ["retired", end]})
        self.types.pop(name, None)
        return {"retired": True}

    def by_family(self, family: str) -> list:
        """Intention: the made types of one family, the ones the applier runs for that action."""
        return [t for t in self.made().values() if t["family"] == family]
