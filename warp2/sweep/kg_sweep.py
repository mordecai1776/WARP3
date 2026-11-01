# WARP2/warp2/sweep/kg_sweep.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/sweep/kg_sweep.py
#  Used by   : warp2/work/side/doctor.py, warp2/run.py (`sweep`).
#  Uses      : warp2/store/store.py (current, pairs, invalidate — a fact is
#              marked untrue with its reason, never deleted), warp2/make/
#              {judges,scoring,agents/*}.py (the prompts, and every model
#              judging), warp2/sweep/seen.py.
#  Description:
#    Slop taken out of the knowledge graph. There is no list of junk words
#    (Andrew's rule, 2026-09-08); what is taken out is found three ways:
#      1. echoes — a concept whose name is words from the warp's own prompts,
#         which a model copied back instead of saying something;
#      2. orphans — a concept with a name and nothing else: no definition,
#         no link to anything, nothing that supports it;
#      3. judged wrong — the newest concepts, a batch a turn, with their
#         definitions and links, judged by every model; the items most of the
#         judges' weight calls wrong are taken out.
#    Taken out means marked untrue with the reason (store.invalidate): the
#    record keeps them, and they can be put back.
#  User intention (Andrew, 2026-09-24): "a doctor sweep of the work and the kg
#    to get rid of slop." Chose: mark untrue, keep the history.
# ============================================================================
from __future__ import annotations

import re

from warp2.sweep.seen import Seen, looks_of

# Intention: the relations a concept is linked by, as the KG agents write them.
LINKS = ("contains", "depends_on", "supports", "contradicts", "defines", "triggers", "derives")


# Intention: prompts the warp used before and no longer does — still its own
# words, and what was copied back while they were in use (the judges' old
# field descriptions, 2026-09-24, before scoring.py showed an example instead).
PAST_PROMPTS = (
    'Then tag it. Answer only with one JSON object: {"score": a number from 0 to 1, "right": true or false, '
    '"wrong_items": [numbers of the items that are wrong, empty if none], "why": "one line", "tags": '
    '[{"name": "a short concept the answer is or does", "says": "what in it shows that", "why": "why it '
    'matters", "weight": a number from -1 to 1, below 0 when the answer fails at it}]}',
)


def _own_prompts() -> str:
    """Intention: the warp's own prompt texts, now and before, lower-cased — what an echo would copy."""
    from warp2.chat_learning import tagging
    from warp2.make import scoring
    from warp2.make.agents import (common_problems, kg_plan, proposal, research, socratic, wiring)
    texts = [m.PROMPT for m in (tagging, scoring, common_problems, kg_plan, proposal, research, socratic, wiring)]
    texts += list(PAST_PROMPTS)
    return " ".join(" ".join(re.sub(r"[^a-z0-9]+", " ", t.lower()).split()) for t in texts)


def _concepts(store) -> dict:
    """Intention: every concept's name and when it was last stated."""
    out = {}
    for fact in store.current(attr="name"):
        subject = str(fact["subject"])
        if subject.startswith("concept:"):
            out[subject] = {"name": str(fact["value"]), "at": str(fact.get("valid_from") or "")}
    return out


def _linked(store) -> set:
    """Intention: every concept that is linked to anything, read once per relation."""
    found = set()
    for relation in LINKS:
        for a, b in store.pairs(relation):
            found.update(x for x in (a, b) if str(x).startswith("concept:"))
    return found


def take_out(store, cid: str, why: str) -> int:
    """Intention: every current fact about the concept, and every link to it, marked untrue."""
    count = 0
    for fact in store.current(subject=cid) + store.current(obj=cid):
        store.invalidate(str(fact["key"]), reason=f"kg sweep: {why}")
        count += 1
    return count


def by_code(store, apply: bool = True) -> dict:
    """Intention: echoes and orphans taken out (or only listed)."""
    prompts = _own_prompts()
    concepts = _concepts(store)
    linked = _linked(store)
    echoes, orphans = [], []
    for cid, row in concepts.items():
        name = " ".join(re.sub(r"[^a-z0-9]+", " ", row["name"].lower()).split())
        # Intention: three words or more, word for word from a prompt — two
        # words ("knowledge graph") are too often a real concept that a prompt
        # also happens to name.
        if len(name.split()) >= 3 and f" {name} " in f" {prompts} ":
            echoes.append(cid)
        elif cid not in linked and not store.current(subject=cid, attr="definition"):
            orphans.append(cid)
    taken = 0
    if apply:
        for cid in echoes:
            taken += take_out(store, cid, "an echo of the warp's own prompt, not a concept")
        for cid in orphans:
            taken += take_out(store, cid, "an orphan: a name with no definition and no link")
    return {"concepts": len(concepts), "echoes": echoes, "orphans": orphans, "facts_taken_out": taken}


def _line(store, cid: str, name: str) -> str:
    """Intention: one concept as the judges see it: name, definition, and its links."""
    said = store.current(subject=cid, attr="definition")
    links = [f"{f['relation']} {str(f['object']).replace('concept:', '').replace('_', ' ')}"
             for f in store.current(subject=cid) if f.get("relation") in LINKS and f.get("object")]
    return (f"{name}: {said[0]['value'] if said else '(no definition)'}"
            + (f" (links: {'; '.join(links[:6])})" if links else ""))


def by_models(state, store, fleet, ledger, room: int = 0) -> dict:
    """Intention: the newest unjudged concepts, a batch that fits the room, judged by every model."""
    from warp2.make.judges import Judges
    seen = Seen(state, "kg_judged")
    concepts = _concepts(store)
    batch, used = [], 0
    for cid, row in sorted(concepts.items(), key=lambda kv: kv[1]["at"], reverse=True):
        line = _line(store, cid, row["name"])
        if not seen.fresh(cid, looks_of(line)):
            continue
        if batch and room and used + len(line) > room:
            break
        batch.append((cid, line))
        used += len(line) + 3
        if not room and len(batch) >= 10:
            break
    if not batch:
        return {"did": "nothing", "why": "every concept has been judged as it is"}
    answer = "\n".join(f"{at}. {line}" for at, (_cid, line) in enumerate(batch, start=1))
    verdict = Judges(fleet, ledger).judge(
        "kg", "concepts in the knowledge graph, each with its definition and links", answer,
        ["each item is a real concept, not a phrase copied from somewhere",
         "each definition is true", "each link is true"], everyone=True)
    taken = []
    if verdict["by"]:
        for at in verdict["wrong_items"]:
            if 1 <= at <= len(batch):
                cid = batch[at - 1][0]
                take_out(store, cid, f"judged wrong by the models (item {at} of a batch of {len(batch)})")
                taken.append(cid)
    for cid, line in batch:
        seen.looked(cid, looks_of(line), "taken out" if cid in taken else "kept")
    seen.save()
    return {"did": "judged", "judged": len(batch), "taken_out": taken, "score": verdict["score"]}
