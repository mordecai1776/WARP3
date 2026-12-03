# WARP3/warp2/tags/proposals.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/proposals.py
#  Used by   : warp2/work/side/tag_types.py (a turn in general training).
#  Uses      : warp2/tags/{types,rules,families,dehydrate}.py,
#              warp2/chat_learning/asking.py (ask, json_in),
#              warp2/make/agents/who.py, warp2/make/{trust,ledger}.py,
#              warp2/webs/arbiter.py (the no-fight rules), warp2/webs/home.py.
#  Description:
#    New tag types, made by the models — never by code on its own:
#      1. one model (its turn, by how well it has done this before) looks at
#         what the KG has been given since the last turn and proposes one new
#         tag type: its name, family, rule and why;
#      2. code checks the rule is one it can apply and keeps the rules
#         layered (rules.py) — a proposal that fails is not asked about;
#      3. every other model says whether it is right, each weighted by how
#         often it was right before;
#      4. the arbiter takes it only if the weight says yes (proof level
#         "every model"), and then the book makes it. From then on code
#         applies it, always.
#  User intention (Andrew, 2026-09-24): "there is no real way to automate the
#    creation of them without building something on the same level of
#    complexity of a model but with more work."
# ============================================================================
from __future__ import annotations

import json

from warp2.tags import rules as rule_forms
from warp2.tags.families import FAMILIES

ROLE = "tag_types"
# Intention (BUILD_LOG 2471): how much of an unusable answer the proposals log keeps.
ANSWER_KEPT = 2000

ASK = (
    "A knowledge graph keeps everything as tags. Tag types are applied by code when their action happens.\n"
    "Families (the action that applies them): {families}\n"
    "Tag types there are now: {types}\n"
    "Names already taken (do not propose any of these again): {taken}\n"
    "What the graph was given lately (attribute or relation: how often): {seen}\n\n"
    "Propose ONE new tag type that would help find or group things. Its name must be new. "
    "Answer only with JSON in this shape (fill in each <...>; do not copy the words in it):\n"
    '{{"name": "<a new name>", "family": "<one family above>", "when": {{"<a when word>": "<what it must be>"}}, '
    '"gives": {{"attr": "<the same new name>", "value": "<a value word>"}}, "why": "<what it helps find>"}}\n'
    "The `when` words are exactly these and no others: {when_words}. Words like type, subject, context, related or "
    "similar are not allowed in `when`.\n"
    "The `gives` value is exactly one of {value_words}, or a plain word or two; "
    "nothing else that starts with $. A rule may not match the attribute it gives.")

# Intention (2026-11-21, Claude's list item 8): what each `when` word means, said to the proposing model. The words
# themselves come from rules.WHEN_KEYS - what code accepts - so the asking can never fall behind the rules again (it
# had: build 1580 added operation, has_tag, lacks_tag, after, before and value, and the asking still named five).
# A word with no meaning here is an error, never left out.
WHEN_MEANINGS = {
    "attr": "the attribute written, e.g. one named above",
    "relation": "the relation written, e.g. one named above",
    "value": "the value written",
    "subject_prefix": "what the thing's name starts with, e.g. \"skill:\"",
    "kind": "the kind of event",
    "passed": "true or false",
    "operation": "what was done to a file, e.g. create or modify (write means either)",
    "has_tag": "a tag the thing already has",
    "lacks_tag": "a tag the thing does not have",
    "after": "a time the event is at or after",
    "before": "a time the event is at or before",
}


def when_words() -> str:
    """Intention: every `when` word code accepts, each with what it means."""
    return ", ".join(f"{word} ({WHEN_MEANINGS[word]})" for word in rule_forms.WHEN_KEYS)

JUDGE = (
    "A knowledge graph keeps everything as tags, applied by code. A model proposes this new tag type:\n{rule}\n"
    "Would it help find or group things, without duplicating a type already there ({types})? "
    'Answer only with JSON like this example: {{"right": true, "why": "it groups what passed"}}')


def _log_path(store_dir):
    """Intention: state/store/tags/proposals.jsonl — every proposal and what came of it."""
    from pathlib import Path
    return Path(store_dir) / "tags" / "proposals.jsonl"


def _after(store_dir) -> int:
    """Intention: the last fact id already looked at by a proposal turn."""
    try:
        lines = _log_path(store_dir).read_text(encoding="utf-8").splitlines()
        return int(json.loads(lines[-1]).get("after", 0)) if lines else 0
    except (OSError, ValueError):
        return 0


def seen(store, after: int) -> tuple:
    """Intention: (the attributes and relations written since `after`, with counts; the newest fact id)."""
    # Intention (BUILD_LOG 1656c): asked of the KG held small - the live facts made after `after`, counted here.
    counted: dict = {}
    newest = int(after)
    for row in store.facts(after_id=int(after), subject_not_begins=("point:", "phrase:", "tag:")):
        name = str(row.get("attr") if row.get("attr") is not None else row.get("relation"))
        counted[name] = counted.get(name, 0) + 1
        newest = max(newest, int(row["id"]))
    return sorted(counted.items(), key=lambda pair: -pair[1]), newest


def most_of(got: list) -> list:
    """Intention: the most written names that together make up nine tenths of what was written — the bulk, not the tail."""
    total = sum(n for _name, n in got) or 1
    out, held = [], 0
    for name, n in got:
        if held >= 0.9 * total:
            break
        out.append((name, n))
        held += n
    return out


def ask_text(book, got: list) -> str:
    """Intention: what the proposing model is asked — the families, the types there are, the names already taken,
    what was written lately, and the rule's exact words.

    Intention (Andrew, 2026-10-27: "go on and do both as long as you can do so without altering its form or
    function"; BUILD_LOG 794): only the asking is clearer; what code accepts is unchanged (rules.check). Measured:
    of 33 proposals 4 were made — 12 used `when` words that do not exist, 9 reused a taken name, and several copied
    the old example's own name ("tested_part").
    """
    types = ", ".join(f"{t['name']} ({t['family']})" for t in book.types.values())
    return ASK.format(families="; ".join(f"{k}: {v}" for k, v in FAMILIES.items()), types=types,
                      taken=", ".join(sorted(book.types)) or "none",
                      seen=", ".join(f"{name}: {n}" for name, n in most_of(got)),
                      when_words=when_words(), value_words=", ".join(rule_forms.VALUES))


def turn(store, fleet, book, ledger) -> dict:
    """Intention: one proposal made, checked by code, judged by every model and decided; what came of it."""
    from warp2.chat_learning.asking import ask, json_in
    from warp2.make import trust
    from warp2.make.agents.who import played, who
    from warp2.make.ledger import RIGHT
    from warp2.webs import arbiter, proof
    from warp2.webs.home import db
    store_dir = store.state
    state_dir = store_dir.parent if store_dir.name == "store" else store_dir
    got, newest = seen(store, _after(store_dir))
    if not got:
        return {"did": "nothing", "why": "nothing new was written since the last proposal"}
    model = who(fleet, ledger, ROLE)
    if not model:
        return {"did": "nothing", "why": "no model to propose"}
    types = ", ".join(f"{t['name']} ({t['family']})" for t in book.types.values())
    answer = ask(fleet, model, ask_text(book, got))
    said = json_in(answer, "{", "}")
    row = {"at_model": model, "after": newest}
    if not isinstance(said, dict) or not said.get("name"):
        # Intention (BUILD_LOG 2471): an unusable answer is kept as the model said it (its first ANSWER_KEPT
        # characters), so why it was unusable can be measured - 13 of the last 20 turns were unusable and
        # nothing showed what the model had said.
        row.update(did="unusable", why="the answer was not a proposal", answer=str(answer or "")[:ANSWER_KEPT])
        played(ledger, ROLE, model, 0.0)
    else:
        name = "_".join(str(said["name"]).lower().split())
        family, rule = str(said.get("family") or ""), {"when": said.get("when"), "gives": said.get("gives")}
        if isinstance(rule.get("gives"), dict):
            rule["gives"]["attr"] = name
        refused = rule_forms.check(family, rule, name) or ("there is already a tag type named that"
                                                           if name in book.types else "")
        if not refused and not rule_forms.layered({n: t["rule"] for n, t in book.made().items()}, name, rule):
            refused = "it would make the rules go round in a loop"
        row.update(name=name, family=family, rule=rule, why_given=str(said.get("why") or ""))
        if refused:
            row.update(did="refused by code", why=refused)
            played(ledger, ROLE, model, 0.0)
        else:
            yes = no = 0.0
            votes = {}
            for judge in fleet.names():
                if judge == model:
                    continue
                verdict = json_in(ask(fleet, judge, JUDGE.format(rule=json.dumps({"name": name, "family": family, **rule}),
                                                                 types=types)), "{", "}")
                if not isinstance(verdict, dict) or "right" not in verdict:
                    continue
                weight = 1.0 + trust.of(ledger, RIGHT, judge)
                votes[judge] = bool(verdict["right"])
                if verdict["right"]:
                    yes += weight
                else:
                    no += weight
            answer = "make" if votes and yes > no else "not"
            con = db(state_dir)
            with con:
                decided = arbiter.decide(state_dir, con, f"tag_type:{name}", answer, proof.JUDGED,
                                         json.dumps(votes, sort_keys=True), f"{len(votes)} models")
            con.close()
            made = decided["applied"] and decided["value"] == "make"
            if made:
                made = book.declare(name, family, rule, f"models ({len(votes)} judged)",
                                    row["why_given"]).get("made", False)
            row.update(did="made" if made else "not made", votes=votes, why=decided["why"])
            played(ledger, ROLE, model, 1.0 if made else 0.0)
    ledger.save()
    with _log_path(store_dir).open("a", encoding="utf-8") as out:
        out.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    return row
