# WARP2/warp2/store/formed.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/store/formed.py
#  Used by   : warp2/models/worker.py (what a model is actually handed),
#              warp2/store/context.py (a slice rendered to a budget).
#  Uses      : warp2/util.py, warp2/settings.py; stdlib json;
#              warp2/tags/dehydrate.py (each fact as its dehydrated tag).
#  Description:
#    The boundary a model's input is formed at: self-describing tags, a stated
#    budget, and — the part that matters — a list of what was dropped to fit.
#  User intention (Andrew):
#    "What the model sees is a line of pure intention without the gruff of
#    language. The pure intention can be tested."
#  THE MEASUREMENT THIS FILE EXISTS FOR. WARP recorded 2,516 model inputs
#    totalling 187.2 MB — an average of 74 KB each and a largest of 1.26 MB —
#    and its own `models/difficulty.py` names the consequence, dated
#    2026-08-16: whether the artifact "can even reach the model intact" was
#    "THE REAL CAUSE OF EVERY FAILED REVISE, NOT MODEL WEAKNESS." The same day,
#    the seated 7B scored 16/17 on the very tasks WARP was failing. The model
#    was never the problem; what it was handed was. A system that hands a model
#    more than it can hold and then scores it on the answer is measuring its
#    own packing.
# ============================================================================
from __future__ import annotations

import json

from warp2.settings import number
from warp2.util import sha256_hex

# What a model is handed, in characters, unless a caller knows better. Small,
# because the failure this file answers is being handed too much — and a budget
# that is generous by default is not a budget.
BUDGET = number("WARP2_FORMED_BUDGET", 8_000, minimum=1)

# How much dropping a tag's sub-tags must save before it is worth doing. Under
# this, the header is not buying enough room to be worth the second pass, and
# the tag goes whole.
#
# NOT a floor on how small a kept tag may be: the first version had one, at 80
# characters, and it dropped a perfectly good header — name, what it says, why
# it is here — because that header rendered to 70 characters. A short tag is
# not a stub. A tag with nothing left to say is.
WORTH_TRIMMING = number("WARP2_FORMED_WORTH_TRIMMING", 200, minimum=1)


def tag(name: str, says: str, why: str = "", weight: float = 1.0,
        holds=()) -> dict:
    """One self-describing tag.

    Intention: a tag says WHAT IT IS, WHAT IT SAYS and WHY IT IS HERE. The last
    one is what makes a dropped tag reportable — "the thing itself" and "shares
    a term with it" are different losses and a caller has to be able to tell.
    """
    return {"name": str(name), "says": str(says), "why": str(why),
            "weight": float(weight),
            "holds": [dict(one) for one in holds]}


def render(tags) -> str:
    """The exact bytes a model is handed.

    Intention: one serialisation, so what is measured against the budget is
    what is sent. WARP's compaction measured a JSON encoding and the model was
    handed something else assembled elsewhere, which is how a bounded input
    still arrived over the bound.
    """
    return json.dumps(list(tags), ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), default=str)


def form(tags, budget: int = 0) -> dict:
    """Fit what a model is handed into what it can hold, and say what was lost.

    Intention: COMPACTION IS LOSSY OUT LOUD. The answer is not "here is your
    input" — it is "here is your input, and here is what did not survive". That
    is what makes the difference between *the model failed* and *the model was
    not shown the thing* visible at the moment it happens rather than a month
    later, which is exactly how long it took WARP to find it.

    Tags are dropped WHOLE, lightest first. A tag cut in half keeps its cost
    and loses its meaning; a tag dropped whole leaves the rest valid and still
    self-describing, which truncated prose never is.
    """
    limit = int(budget or BUDGET)
    kept = [dict(one) for one in tags]
    whole = render(kept)
    exact = sha256_hex(whole.encode("utf-8"))
    if len(whole) <= limit:
        return _answer(kept, [], limit, len(whole), exact)

    dropped = []
    # Lightest first, and ties broken by name so two runs on the same input
    # drop the same things. A packing that varies between runs makes every
    # result about that run.
    order = sorted(range(len(kept)),
                   key=lambda index: (kept[index].get("weight", 0.0),
                                      kept[index].get("name", "")))
    for index in order:
        if len(render([one for one in kept if one is not None])) <= limit:
            break
        losing = kept[index]
        # Intention: try the tag WITHOUT its children first. Its own line is
        # usually small and the sub-tags are the weight — keeping the header
        # keeps the fact that the thing exists, which is often the whole use.
        if losing.get("holds") and losing.get("says"):
            lighter = {**losing, "holds": []}
            trial = [lighter if one is losing else one for one in kept]
            saved = len(render([losing])) - len(render([lighter]))
            if len(render([one for one in trial if one is not None])) <= limit \
                    and saved >= int(WORTH_TRIMMING):
                dropped.append({"name": losing["name"],
                                "why": losing.get("why", ""),
                                "lost": f"{len(losing['holds'])} sub-tag(s)"})
                kept[index] = lighter
                continue
        dropped.append({"name": losing.get("name", ""),
                        "why": losing.get("why", ""), "lost": "the whole tag"})
        kept[index] = None

    left = [one for one in kept if one is not None]
    return _answer(left, dropped, limit, len(whole), exact)


# Intention: one shape for the answer, and `whole` is in it — so a caller can
# always tell that what it holds is not everything, and the exact digest says
# WHICH everything it is a part of.
def _answer(kept, dropped, limit, was, exact) -> dict:
    text = render(kept)
    return {
        "tags": kept, "text": text, "budget": limit,
        "characters": len(text), "was": was,
        "dropped": dropped, "whole": not dropped, "exact": exact,
        "says": ("all of it fits" if not dropped else
                 f"{len(dropped)} of {len(kept) + len(dropped)} tag(s) did not "
                 f"fit — THE MODEL IS NOT SEEING EVERYTHING"),
    }


def of_slice(sliced: dict, budget: int = 0) -> dict:
    """A context slice, formed into what a model is handed.

    Intention: the slice already knows the weight of every fact and WHY it is
    in the slice. Forming it is therefore a change of shape and not a second
    judgement about what matters — two rankers would be two opinions nobody
    arbitrates.
    """
    # Intention: each fact says itself as its dehydrated tag — the form the
    # KG is kept in and every model is trained on (warp2/tags/dehydrate.py).
    from warp2.tags.dehydrate import of_item
    tags = []
    for item in sliced.get("items") or []:
        holds = []
        if "web_tag" in item and item["web_tag"]:
            holds.append({"name": str(item["web_tag"]), "says": "web_tag", "why": "dehydrated web tag",
                          "weight": float(item.get("weight") or 0.0), "holds": []})
        if "alterations" in item and isinstance(item["alterations"], dict):
            for k, v in sorted(item["alterations"].items()):
                holds.append({"name": f"alt:{k}", "says": str(v), "why": "alteration",
                              "weight": float(item.get("weight") or 0.0), "holds": []})
        tags.append(tag(str(item.get("subject") or "?"), of_item(item),
                        why=str(item.get("why") or ""),
                        weight=float(item.get("weight") or 0.0),
                        holds=holds))
    for recipe in sliced.get("recipes") or []:
        # A recipe outweighs a fact on purpose: proven code that covers the
        # work is the one thing in a slice that has already been checked.
        tags.append(tag(str(recipe["recipe"]),
                        recipe.get("summary") or "code that already passed its test",
                        why="proven code for " + ", ".join(recipe.get("about") or []),
                        weight=2.0))
    formed = form(tags, budget)
    formed["focus"] = sliced.get("focus", "")
    return formed
