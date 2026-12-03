# WARP3/warp2/wise_men/ballot.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/wise_men/ballot.py
#  Used by   : warp2/wise_men/rounds.py (WiseRound).
#  Uses      : warp2/chat_learning/asking.py (ask, json_in), the fleet's
#              `chance` when it has one (warp2/models/fleet.py).
#  Description:
#    One voter's ballot: the items (questions, or answers) numbered from 1,
#    scored in as many categories as the voter can tell apart, each score
#    from -1 to 1. "correct" — how right it is against logic, maths and known
#    results — is always asked for, so being right is always one of the
#    things voted on. A voter that fails or says nothing gives an empty
#    ballot; one model's trouble never stops the others.
#    Item f (2026-10-23): "correct" is read by fixed-option scoring when the
#    fleet gives token chances — one yes/no question per item, scored from
#    the chance of "yes" — so that category cannot be unread. The other
#    categories are open (the voter names them), so they stay on the text
#    path. Each ballot says which path its "correct" came from.
#    BUILD_LOG 2277: a ballot also keeps the id of the house attempt its text
#    ask was ("sent"), so a vote the house cut joins the house's line by id.
#    BUILD_LOG 2278: a ballot also says how its text was heard ("heard"):
#    "read" (votes came out of it), "unread" (an answer came but no vote
#    could be read from it) or "no answer: <why>" (the ask failed or was
#    empty), so a parse rejection is told apart from a cut or lost answer.
#  User intention (Andrew, 2026-10-08):
#    "all models vote to see what question is best in as many categories as
#    it can determine." "the training in logic math and known results will
#    dig it out ... and since that will be one of the categories then it
#    will have that too."
# ============================================================================
from __future__ import annotations

from warp2.chat_learning.asking import ask_why_id, json_in

# Intention: the category every ballot must score — being right against logic,
# maths and known results.
CORRECT = "correct"

PROMPT = (
    "You are one of several judges. {task}\n\n{context}"
    "Here are the {kind}, numbered from 1:\n{items}\n\n"
    "Score every one of them in as many categories as you can tell apart "
    "(for example clear, useful, hard, new, kind). Always include the category "
    '"correct": how right it is against logic, mathematics and known results.\n'
    'Answer only with JSON like {{"category": {{"1": score, "2": score}}}}, '
    "each score from -1 (bad) to 1 (good).")


# Intention (item f): the fixed-option question for "correct", one item at a time.
CHECK = ("You are one of several judges. {task}\n\n{context}"
         "Here is one of the {kind}:\n{item}\n\n"
         "Is it right against logic, mathematics and known results? Answer only yes or no.")

# Intention (item f): which way a ballot's "correct" was read.
CHANCE, TEXT, MIXED, NONE = "chance", "text", "mixed", "none"

# Intention (BUILD_LOG 2278): how a ballot's text answer was heard.
READ, UNREAD, NO_ANSWER = "read", "unread", "no answer"


def numbered(items: list) -> str:
    """Intention: the items as a numbered list, one per line, each on one line."""
    return "\n".join(f"{at}. {' '.join(str(text).split())}" for at, text in enumerate(items, 1))


def parse(text: str, count: int) -> dict:
    """The votes in one answer: {category: {item number: score}}.

    Intention: categories trimmed and lowered; item numbers kept only when
    they name a real item; scores kept inside -1..1; anything else dropped.
    """
    found = json_in(text, "{", "}")
    out: dict = {}
    for name, scores in (found.items() if isinstance(found, dict) else []):
        category = " ".join(str(name).lower().split())
        if not category or not isinstance(scores, dict):
            continue
        kept = {}
        for key, value in scores.items():
            try:
                at, score = int(str(key).strip().strip(".")), float(value)
            except (TypeError, ValueError):
                continue
            if 1 <= at <= count and score == score:
                kept[at] = max(-1.0, min(1.0, score))
        if kept:
            out[category] = kept
    return out


def chances(fleet, voter: str, task: str, kind: str, items: list, lead: str = "") -> dict:
    """{item number: score from -1 to 1} for "correct", read from the chance of "yes"; {} with no token chances.

    Intention (item f): a fleet without `chance`, or an item the model gave no
    token chances for (or could not be asked about), is simply left out, so
    the text path covers it; one item's trouble never stops the others.
    """
    reader = getattr(fleet, "chance", None)
    if reader is None:
        return {}
    out = {}
    for at, text in enumerate(items, 1):
        prompt = CHECK.format(task=task, context=lead, kind=kind, item=" ".join(str(text).split()))
        try:
            found = reader(voter, prompt)
        except Exception:
            found = None
        if found is not None:
            out[at] = round(2.0 * max(0.0, min(1.0, float(found))) - 1.0, 6)
    return out


def path_of(read: dict, count: int, text_read: bool) -> str:
    """Intention (item f): "chance" when every item's "correct" came from token chances, "mixed" when some did, else "text" or "none"."""
    if count and len(read) == count:
        return CHANCE
    if read:
        return MIXED
    return TEXT if text_read else NONE


def heard(text: str, why: str, ballot: dict) -> str:
    """Intention (BUILD_LOG 2278, Codex 629): "read" when votes came out of the text, "unread" when text came but
    no vote could be read from it, else "no answer: <why>" - so a parse rejection is never mistaken for a cut."""
    if ballot:
        return READ
    if text:
        return UNREAD
    return f"{NO_ANSWER}: {why}" if why else NO_ANSWER


def vote_read(fleet, voter: str, task: str, kind: str, items: list, context: str = "") -> dict:
    """One voter's ballot and the path its "correct" came from: {"ballot": {...}, "path": ...}.

    Intention (item f): the open categories from the text answer, as before;
    "correct" from the fixed-option chances wherever there are some, the text
    score kept only for items with none.
    Intention (BUILD_LOG 2277, Codex 627 / Grok 800): the id of the house attempt the text ask was is kept as
    "sent" (left out when the fleet keeps no ids), so a ballot lost to a cut answer can be paired by id with the
    house's residency line (on 2026-11-26 18:27 UTC the house cut a coder vote, request f2320bdf..., and the
    wise men's record had no id to join it).
    """
    lead = f"{context}\n\n" if context else ""
    prompt = PROMPT.format(task=task, context=lead, kind=kind, items=numbered(items))
    text, why, sent = ask_why_id(fleet, voter, prompt)
    ballot = parse(text, len(items))
    how = heard(text, why, ballot)
    read = chances(fleet, voter, task, kind, items, lead)
    path = path_of(read, len(items), CORRECT in ballot)
    if read:
        ballot[CORRECT] = {**ballot.get(CORRECT, {}), **read}
    answer = {"ballot": ballot, "path": path, "heard": how}
    if sent:
        answer["sent"] = sent
    return answer


def vote(fleet, voter: str, task: str, kind: str, items: list, context: str = "") -> dict:
    """Intention: one voter's scores for the items, or {} when it could not vote."""
    return vote_read(fleet, voter, task, kind, items, context)["ballot"]
