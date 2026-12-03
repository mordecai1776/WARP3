# WARP3/warp2/store/bottom.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/bottom.py
#  Used by   : warp2/work/side/kg_notes.py (what a note is written about);
#              warp2/store/tests/test_the_bottom_layer_is_the_sources.py.
#  Uses      : warp2/store/store.py (current - which things are of a kind).
#  Description:
#    WHAT THE BOTTOM LAYER ACTUALLY IS IN THIS STORE, counted and not assumed.
#    Andrew, 2026-12-01: "the bottom layer that should try to stay compressed is the research papers users
#    intentions and data results."
#    warp2/store/layers.py answers a different question - which things stand on nothing in the GRAPH - and on the
#    live store that is millions of things, because every file and every phrase stands on nothing. The bottom
#    layer Andrew means is narrower: it is the things that came from OUTSIDE THE MACHINE'S OWN REASONING, and in
#    this store those are kinds with names. Counted on the live store, 2026-12-01 (13,376,942 facts):
#      * users intentions : need 4,494 | to_ask 385 | user_question 62
#      * data results     : finding 4,061 | learned 725 | judgement 670 | proof 74
#      * what it can do   : skill 441 | practice 394 - not sources, but data the web must see (see SKILLS)
#      * research papers  : 3,435 BY NAME, 1 by content (see PAPERS below) - found by attribute, not by kind There is no paper kind and no paper subject in the store at all. The Library
#                           and the whole-paper reading exist in warp2/research/, but a paper has never become a
#                           thing the KG holds. That is the first gap in "everything should be on a route to
#                           always being in the kg", and it is named here so it cannot be forgotten: when papers
#                           land, their kind goes in PAPERS below and nothing else changes.
#    WHY A LIST OF KINDS AND NOT A RULE: a kind is what the writer of a thing SAID it is, and the bottom layer
#    is a question about where a thing came from, which nothing about its shape can answer. The list is short,
#    it is in one place, and `missing` says which of its kinds the store has none of - so it tells on itself
#    when it goes stale instead of quietly noting nothing.
#  User intention (Andrew, 2026-12-01): the sources at the bottom, kept compressed, with a note written on each;
#    and "the skill system should be in there as well that trains out skills". BUILD_LOG 2500.
# ============================================================================
"""Which things are the bottom layer - the sources that came from outside the machine's own reasoning."""
from __future__ import annotations

# Intention: what the person asked for, in their own words or as the warp recorded the asking.
INTENTIONS = ("need", "to_ask", "user_question")
# Intention: what came out of doing something - measured, learned, judged or proven.
RESULTS = ("finding", "learned", "judgement", "proof")
# Intention: the papers. EMPTY, and now for a different reason than when this file was written - a paper in this
# store is not a thing with a KIND at all. Measured on the live store 2026-12-01: 3,435 papers are named as
# subjects, each with a `whole_link` saying where the whole of it can be read, and the kind `paper_section` -
# which is what a paper's CONTENTS are kept as - stands at ONE. So the papers are in the KG by name and almost
# none of them by content. They are found by their attribute instead (PAPER_LINK below), and the real gap is
# that warp2/work/side/whole_papers.py has read one paper of three and a half thousand.
PAPERS: tuple = ()
# Intention (BUILD_LOG 2506): the attribute that marks a paper. A paper is a source if anything is - it came from
# outside the machine entirely - so it belongs at the bottom layer, and it is named by what it HAS rather than by
# what it is, because that is how the research lane writes it (warp2/work/side/whole_papers.py LINK).
PAPER_LINK = "whole_link"
BY_ATTRIBUTE = (PAPER_LINK,)
# Intention (Andrew, 2026-12-01: "the skill system should be in there as well that trains out skills"): WHAT THE
# MACHINE CAN DO IS DATA THE WEB HAS TO BE ABLE TO REASON ABOUT. A skill is not a source - it came out of the
# machine's own practice, not from outside - but a web that cannot see what it can already do cannot infer what
# is worth learning next, and that is half of what the layers above are for. Counted on the live store
# 2026-12-01: skill 441, practice 394. The other half - a reading in the web becoming a skill to TRAIN - is
# owed: warp2/train/skills.py and warp2/makers/practise_skill.py are the door it goes through.
SKILLS = ("skill", "practice")
KINDS = INTENTIONS + RESULTS + PAPERS + SKILLS


def of_kind(store, kind: str, most: int | None = None) -> list:
    """Intention: the things of one kind, in order - asked of the store's own attribute index and not scanned."""
    return sorted(row["subject"] for row in store.current(attr="kind", value=kind, limit=most))


def with_attribute(store, attr: str) -> list:
    """Intention: the things that HAVE this attribute, in order - how a paper is found, because a paper in this
    store is a subject with a link to the whole of it and not a thing with a kind."""
    return sorted(subject for subject, _value in store.attributed(str(attr)))


def sources(store, kinds: tuple = KINDS, most_each: int | None = None,
            attributes: tuple = BY_ATTRIBUTE) -> list:
    """Intention: every thing of every bottom-layer kind AND everything marked by a bottom-layer attribute, in
    order, each named once.

    It is the whole bottom layer and it is a few thousand things, not millions, because it is asked by kind and
    by attribute rather than by walking the graph.
    """
    out: set = set()
    for kind in kinds:
        out.update(of_kind(store, kind, most_each))
    for attr in attributes:
        out.update(with_attribute(store, attr))
    return sorted(out)


def how_many(store, kinds: tuple = KINDS, attributes: tuple = BY_ATTRIBUTE) -> dict:
    """Intention: how many things of each bottom-layer kind and each bottom-layer attribute the store holds -
    what a turn says about its own ground, and the number that shows the list has gone stale when one is zero."""
    counted = {kind: len(of_kind(store, kind)) for kind in kinds}
    for attr in attributes:
        counted[f"has {attr}"] = len(with_attribute(store, attr))
    return counted


def missing(store, kinds: tuple = KINDS, attributes: tuple = BY_ATTRIBUTE) -> list:
    """Intention: THE KINDS AND ATTRIBUTES THIS FILE NAMES THAT THE STORE HAS NONE OF - so the list tells on
    itself.

    A kind with nothing in it is either a kind that has not arrived yet (papers) or a kind that was renamed and
    nobody told this file. Either way a turn should say it rather than quietly note nothing.
    """
    counted = how_many(store, kinds, attributes)
    return sorted(name for name, found in counted.items() if not found)
