# WARP3/warp2/store/own_notes.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/own_notes.py
#  Used by   : warp2/work/side/kg_own_layers.py (the turn that writes the first layer); tests.
#  Uses      : warp2/store/notes.py (the shape a note comes in, and where it is written),
#              warp2/tags/grounding.py (the ladder - what is proven and what is only said),
#              warp2/store/layers.py (STANDS_ON); the store (current, payload).
#  Description:
#    THE FIRST LAYER, WRITTEN BY THE WARP'S OWN TOOLS. A model was asked for
#    these and measured 2026-12-02: one ask took 498 seconds and gave the
#    asking's own line back, and all fifteen notes it ever wrote were that
#    line. But everything a first note needs is ALREADY IN THE STORE, graded:
#      SAYS            - what is in there: its kind and the facts it holds,
#                        by name;
#      PROVES          - what is true of it that stands on ground: each fact
#                        graded checked, proven or stated, by its name;
#      DOES NOT PROVE  - what is only said of it: each fact graded below
#                        that, by its name and how it is known;
#      INFERS          - WHAT THE DATA TELLS US: what those facts say, and
#                        what it tells it about (the things it is linked to).
#    The parts name facts and do not copy them, so the note is the smallest
#    thing that says all four and no words are written twice. And A NOTE IS
#    AS SURE AS WHAT IT SAYS: it is written at the grade of the very fact its
#    SAYS was read from, so reading a thing never makes it surer than it was.
#  User intention (Andrew, 2026-12-02 15:01): "have it make the first layer
#    with the smallest note about said thing what it proves what it does not
#    and what it infers"; 15:14: "the warp should use the tools it already has".
#    BUILD_LOG 2534.
# ============================================================================
"""The warp's own first note on a thing, read out of what the store already holds and how it is graded."""
from __future__ import annotations

from warp2.store import notes
from warp2.tags import grounding

BY = "the warp's own reading"
# Intention: the grade from which a fact stands on ground - a source whose bytes were kept, a proof, Andrew's word.
ON_GROUND = grounding.CHECKED


def _text(store, fact: dict) -> str:
    """Intention: a fact's value as words - read from the evidence when that is where the store keeps it."""
    if fact.get("evidence"):
        return str(store.payload(fact) or "")
    return "" if fact.get("value") is None else str(fact.get("value"))


# Intention: which shape of note this file writes. A source whose note is of an older shape is read again, so a
# change to what a part means reaches the notes already written and not only the new ones.
FORM = "what the data tells us"
LINE = "\n"


def _told(store, fact: dict) -> str:
    """Intention: one thing the data says, as the store itself holds it - written out where the store keeps the
    value on the fact, and named only where the store keeps it apart as evidence (a whole text), so a note never
    carries a second copy of a long text."""
    if fact.get("evidence"):
        return f"{fact['attr']}: (kept whole in the evidence)"
    return f"{fact['attr']}: {' '.join(str(fact.get('value')).split())}"


def four_parts(store, source: str) -> dict:
    """Intention: the four parts of the smallest note on this thing, and the grade it is written at.
    SAYS is what is in there - its kind and which facts it holds, by name. INFERS IS WHAT THE DATA TELLS US
    (Andrew, 2026-12-02 15:39): what those facts actually say, and what it tells it ABOUT - the things it is
    linked to. Before, INFERS was only the list of links, which is where the data points and not what it says.
    A thing nothing is said of gives an empty SAYS, and no note is written for it."""
    said = [fact for fact in store.current(subject=str(source)) if fact.get("attr")]
    links = [fact for fact in store.current(subject=str(source)) if not fact.get("attr") and fact.get("object")]
    told = sorted((fact for fact in said if str(fact["attr"]) != "kind"), key=lambda fact: str(fact["attr"]))
    kind = next((str(fact.get("value")) for fact in said if str(fact["attr"]) == "kind"), "")
    if not told:
        return {"says": "", "proves": "", "does_not_prove": "", "infers": "", "grade": grounding.NOT_KNOWN}
    names = sorted({str(fact["attr"]) for fact in told})
    proves = sorted({str(fact["attr"]) for fact in told if grounding.of(fact) >= ON_GROUND})
    only_said = sorted({f"{fact['attr']} ({grounding.NAMES.get(grounding.of(fact), grounding.of(fact))})"
                        for fact in told if grounding.of(fact) < ON_GROUND})
    about = sorted({str(fact["object"]) for fact in links})
    tells = ([f"tells us about: {', '.join(about)}"] if about else []) + [_told(store, fact) for fact in told]
    return {"says": f"{kind or 'a thing'} holding: {', '.join(names)}",
            "proves": LINE.join(proves), "does_not_prove": LINE.join(only_said), "infers": LINE.join(tells),
            # Intention: as sure as the LEAST sure thing it tells - every fact it holds is in what it tells us.
            "grade": min(int(grounding.of(fact)) for fact in told)}


def write_first(store, source: str) -> str:
    """Intention: the warp's own note on one thing written; its name, or nothing when the thing says nothing."""
    parts = four_parts(store, source)
    if not parts["says"]:
        return ""
    # Intention: ONE HOLD OF THE LANE FOR THE WHOLE NOTE. A note is seven facts, and written one hold each they
    # measured 0.85 s a note on the live tree (71 a minute, 2026-12-02) - nearly all of it taking and giving back
    # the lane.
    with store.batch():
        note = notes.write(store, str(source), BY, parts["says"], parts["proves"], parts["does_not_prove"],
                           parts["infers"], level=parts["grade"])
        store.assert_fact(note, "has", attr="form", value=FORM)
    return note


def waiting(store, sources) -> list:
    """Intention: the sources the warp has not read yet - no note of its own on them - in order."""
    # Intention: only a note of the shape this file writes NOW counts as read (see FORM).
    shaped = {str(row["subject"]) for row in store.current(attr="form") if str(row.get("value")) == FORM}
    mine = {str(row["subject"]) for row in store.current(attr=notes.BY)
            if str(row.get("value")) == BY and str(row["subject"]) in shaped}
    read = {str(row["object"]) for row in store.current(relation=notes.ABOUT) if str(row["subject"]) in mine}
    return sorted(str(one) for one in sources if str(one) not in read)
