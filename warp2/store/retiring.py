# WARP3/warp2/store/retiring.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/retiring.py
#  Used by   : warp2/sweep/kg_sweep.py (take_out - the slop sweep), warp2/store/overgraph.py
#              (retire_empty, retire_unspeakable - a term that covers nothing or that the tokenizer disowns),
#              and EVERY path written after this that takes a thing out of the KG; tests.
#  Uses      : warp2/store/bottom.py (INTENTIONS, RESULTS, PAPERS, PAPER_LINK - what the bottom layer is made of);
#              the store (current, attributed, pairs, assert_fact).
#  Description:
#    THE ONE GATE EVERY RETIRING ASKS. Taking a thing out of the KG is not the
#    same question for every kind of thing, and until now nothing asked which
#    kind it was:
#      A USER INTENTION IS NEVER RETIRED. Not when it covers nothing, not when
#      a model judges it wrong, not when it says the same as something else,
#      not ever. It is the one thing in the KG that is not the machine's to
#      take back: everything the machine does is answerable to it.
#      GATHERED DATA AND RESEARCH IS RETIRED ONLY WHEN IT NO LONGER TELLS
#      SOMETHING OTHERS DO NOT. Not when it is old, not when it is unpopular,
#      not when a judge dislikes it - only when every single thing it states
#      is also stated by something else that is kept, so that taking it out
#      loses nothing at all. One statement of its own is enough to keep it.
#      And a thing the layers above STAND ON is still telling them what they
#      rest on, so it is kept while anything derives from it or depends on it.
#      ANYTHING ELSE goes on as it did - a concept a model echoed out of the
#      warp's own prompt, a term the tokenizer would not make today. Those are
#      not gathered data; they are the machine's own guesses about it.
#    `may_retire` is the whole gate: (yes or no, and the reason either way).
#    A refusal is also stated ON the thing (retire_refused), so the reason is
#    in the KG where it can be read and asked about, not only in a log.
#  User intention (Andrew, 2026-12-01 21:08): "we need to make sure it can
#    retire user intentions at all and can only retire gathered data and
#    research if it no longer tells something others do not" - with his
#    standing rule behind it (2026-11-20): "it should keep all research papers
#    and users intentions no matter what". BUILD_LOG 2509.
# ============================================================================
"""Whether a thing in the KG may be retired at all, and why."""
from __future__ import annotations

from warp2.store import bottom

# Intention: a paper's own sections are the paper's contents, so they are research like the paper itself.
PAPER_PARTS = ("paper_section",)
# Intention: what "gathered data and research" means, said once, from the bottom layer's own names.
GATHERED = tuple(bottom.RESULTS) + tuple(bottom.PAPERS) + PAPER_PARTS
# Intention: the relations by which a layer above stands on a thing (the same two layers.py walks).
STANDS_ON = ("derives", "depends_on")
# Intention: where a refusal is written on the thing itself, so the KG holds the reason too.
REFUSED = "retire_refused"


def kind_of(store, subject: str) -> str:
    """Intention: what the writer of this thing SAID it is, or an empty string when it said nothing."""
    said = store.current(subject=str(subject), attr="kind")
    return str(said[0]["value"]) if said else ""


def is_a_user_intention(store, subject: str) -> bool:
    """Intention: whether this is one of the things a person told the machine to want - a need, a question to ask,
    a question the person asked. Judged by the kind the writer gave it, because that is the only thing that says
    where it came from."""
    return kind_of(store, subject) in bottom.INTENTIONS


def is_gathered(store, subject: str) -> bool:
    """Intention: whether this is gathered data or research - a finding, something learned, a judgement, a proof, a
    paper or a part of one. A paper is known by the attribute it carries (bottom.PAPER_LINK) because the research
    lane writes a paper with a link and no kind at all."""
    if kind_of(store, subject) in GATHERED:
        return True
    return bool(store.current(subject=str(subject), attr=bottom.PAPER_LINK))


def stood_on_by(store, subject: str) -> list:
    """Intention: the things that stand on this one - anything that derives from it or depends on it. A note in the
    inference web derives from the source it is about, so retiring the source would leave the note standing on
    nothing."""
    on = str(subject)
    above = []
    for relation in STANDS_ON:
        above += [a for a, b in store.pairs(relation) if str(b) == on and str(a) != on]
    return sorted(set(above))


def _its_statements(store, subject: str) -> list:
    """Intention: everything this thing states now, longest value first. Longest first because a long value (a
    finding's own words, a paper's digest) is the least likely to be said by anything else, so the search for one
    statement of its own usually ends on the first look instead of reading an attribute out of the whole store
    for every fact the thing holds."""
    rows = []
    for fact in store.current(subject=str(subject)):
        attr, value = fact.get("attr"), fact.get("value")
        if attr:
            rows.append((("attr", str(attr), str(value)), len(str(value))))
        elif fact.get("object"):
            rows.append((("link", str(fact.get("relation") or ""), str(fact["object"])), 0))
    return [row for row, _size in sorted(rows, key=lambda pair: -pair[1])]


def only_it_says(store, subject: str):
    """Intention: THE FIRST STATEMENT THIS THING MAKES THAT NOTHING ELSE KEPT MAKES, as (its name, its value), or
    None when there is none. It stops at the first one found, because one is the whole answer: a thing with a
    statement of its own still tells something others do not, and nothing more needs reading."""
    on = str(subject)
    for what, name, value in _its_statements(store, on):
        if what == "attr":
            if not any(str(s) != on and str(v) == value for s, v in store.attributed(name)):
                return name, value
        elif not any(str(a) != on and str(b) == value for a, b in store.pairs(name)):
            return name, value
    return None


def may_retire(store, subject: str) -> tuple:
    """Intention: the gate. (whether this thing may be taken out of the KG, and the reason either way)."""
    on = str(subject)
    if is_a_user_intention(store, on):
        return False, "a user intention is never retired"
    if not is_gathered(store, on):
        return True, "not gathered data or research: the usual rules decide"
    above = stood_on_by(store, on)
    if above:
        return False, f"{len(above)} thing(s) stand on it (first: {above[0]})"
    alone = only_it_says(store, on)
    if alone is not None:
        # Intention: the reason names the statement and HOW LONG it is, never the words themselves - a reason is
        # written as a fact's value, and a finding's own words or a paper's text would be a second copy of them.
        name, value = alone
        return False, f"it still tells something others do not: {name} ({len(value)} characters of its own)"
    return True, "every statement it makes is also made by something else kept"


def refuse(store, subject: str, why: str) -> None:
    """Intention: a refusal stated on the thing itself, so the KG holds the reason and not only a log. A
    restatement of what is already true is dropped by the lane, so this is written once and not every pass."""
    store.assert_fact(str(subject), "has", attr=REFUSED, value=str(why))


def may_go(store, subject: str, say=None) -> bool:
    """Intention: THE GATE AS ONE QUESTION, with the refusal recorded and said - what a retiring path calls. Named
    `may_go` and not `allowed` because two of the places that have to call it already hold a local `allowed` of
    their own (the per-pass limit in overgraph.py), and a gate that can be shadowed by a number is no gate."""
    yes, why = may_retire(store, subject)
    if yes:
        return True
    refuse(store, subject, why)
    if say is not None:
        say(f"  {subject} is not retired: {why}")
    return False
