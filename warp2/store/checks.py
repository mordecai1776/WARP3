# WARP3/warp2/store/checks.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/checks.py
#  Used by   : warp2/work/side/kg_checks.py (the turn that walks the notes through all three);
#              warp2/store/tests/test_the_three_passes_read_the_notes.py.
#  Uses      : warp2/store/notes.py (a finding is written as a note, so it contends like any other);
#              warp2/store/layers.py (stands_on - for the ring a logic pass has to find);
#              (stdlib) re.
#  Description:
#    THE THREE PASSES OVER THE INFERENCE WEB: LOGIC, MATHS, AND THE COMMON ERRORS THAT ARE NEITHER.
#    Andrew, 2026-12-01: "This inference web should also passed over by the logic system that looks for errors in
#    logic and is kept in the same kg, the math system that is the same, and the common error system that dose
#    that for nonlogic errors."
#    WHAT A FINDING IS: ANOTHER NOTE. A pass that finds something writes a note about the note, `by` the pass -
#    so it is kept in the same KG, graded as it is written, tagged in the upkeep like everything else, read as a
#    CONTENDER against what the note says, and judged by the judging system that already chooses between
#    contenders. Nothing here reports anywhere else, and nothing here changes a note it disagrees with: it says
#    what it found and stands beside it.
#    WHAT EACH PASS CAN HONESTLY SEE, with no model asked and nothing guessed:
#      * LOGIC  - a note that proves and does not prove the same thing; an inference resting on nothing the note
#                 states; and a RING, which layers.py leaves to this pass on purpose, because a note standing on
#                 a note that stands on it proves nothing.
#      * MATHS  - a share or a percentage in the words that NO TWO of the note's own numbers give. The tolerance
#                 is the share's own precision, so "0.7" is checked loosely and "0.7051" tightly, and no number
#                 is chosen by anyone.
#      * COMMON - what is wrong without being wrong in logic: a reading that states a proof and no limit; two of
#                 the four parts saying the same words; an inference that only repeats the description; and a
#                 note about something the store does not hold.
#    A pass that finds nothing writes nothing. Silence from a pass is the pass agreeing.
#  User intention (Andrew, 2026-12-01): the three systems reading the inference web, kept in the same KG, their
#    findings contenders for what should be there. BUILD_LOG 2500.
# ============================================================================
"""The logic, maths and common-error passes over a note - each finding written as a contender note."""
from __future__ import annotations

import re

from warp2.store import notes

LOGIC = "check:logic"
MATHS = "check:maths"
COMMON = "check:common"
PASSES = (LOGIC, MATHS, COMMON)

# Intention: a number as it is written in a note - thousands grouped, a decimal part, a sign. It is a reading of
# words people wrote, so it has to take the shapes people write.
NUMBER = re.compile(r"-?\d[\d,]*(?:\.\d+)?%?")


def numbers_in(text: str) -> list:
    """Intention: the numbers a note's words hold, as plain values, with a percentage read as the share it is -
    so "47%" and "0.47" are the same number to the maths pass."""
    out = []
    for found in NUMBER.findall(str(text)):
        held = found.replace(",", "")
        try:
            if held.endswith("%"):
                out.append(float(held[:-1]) / 100.0)
            else:
                out.append(float(held))
        except ValueError:  # fault: ok a run of digits that is not a number after all, such as a bare comma
            continue
    return out


def _same_words(one: str, other: str) -> bool:
    """Intention: two parts saying the same thing, read loosely enough that spacing and case do not hide it and
    tightly enough that two real sentences are never called the same."""
    first = " ".join(str(one).lower().split())
    second = " ".join(str(other).lower().split())
    return bool(first) and first == second


def logic_faults(held: dict, stands: dict | None = None, note: str = "", stood_on: dict | None = None) -> list:
    """Intention: what is wrong in the logic of one note, as plain sentences. `held` is notes.read's answer.
    `stood_on` (BUILD_LOG 2844), when given, is what stands on each thing: the ring is then looked for from both
    sides at once, and the side that runs out first answers."""
    out = []
    if _same_words(held.get(notes.PROVES, ""), held.get(notes.DOES_NOT_PROVE, "")):
        out.append("it says it proves and does not prove the same thing")
    if str(held.get(notes.INFERS, "")).strip() and not (str(held.get(notes.PROVES, "")).strip()
                                                        or str(held.get(notes.DOES_NOT_PROVE, "")).strip()):
        out.append("it infers something while stating nothing it proves or does not prove")
    if stands and note:
        # Intention: THE RING layers.py leaves here on purpose. A note standing on a note that stands on it
        # proves nothing, and the only place that can be said is a pass that reads logic.
        if _ring(note, stands, stood_on):
            out.append("it stands on something that stands on it")
    return out


class RingWalk:
    """Intention (BUILD_LOG 2844): one side of the look for a ring - everything reached from a note by one kind of
    link, a step at a time, so two sides can be walked in turn."""

    def __init__(self, note: str, links) -> None:
        """Intention: nothing reached yet but the note's own links waiting to be walked."""
        self.note, self.links, self.seen, self.edge = note, links, set(), [note]

    def step(self):
        """Intention: one thing walked - True when it leads back to the note, False when nothing is left to walk
        (no ring), None when there is more to walk."""
        if not self.edge:
            return False
        thing = self.edge.pop()
        for ground in self.links.get(thing, ()):
            if ground == self.note:
                return True
            if ground not in self.seen:
                self.seen.add(ground)
                self.edge.append(ground)
        return None if self.edge else False


def _ring(note: str, stands, stood_on=None) -> bool:
    """Intention (BUILD_LOG 2844): whether the note stands on something that stands on it. A ring through the note
    is reached from what it stands on exactly when it is reached from what stands on it, so both sides are walked a
    step each in turn and the first side to end answers. Seen 2026-12-09: walking only down what a note stands on
    reached the whole tag web (check_the_inference_web held the runner over 90 minutes); what stands on a new note
    is a handful of things."""
    sides = [RingWalk(note, stands)] + ([RingWalk(note, stood_on)] if stood_on is not None else [])
    while True:
        for side in sides:
            said = side.step()
            if said is not None:
                return said


def maths_faults(held: dict) -> list:
    """Intention: a share or a percentage in the words that no two of the note's own numbers give.

    The tolerance is the share's OWN PRECISION - a share written to one place is checked to one place - so no
    number is chosen by anyone and a rounder claim is not called wrong for being round.
    """
    out = []
    text = " ".join(str(held.get(part, "")) for part in notes.PARTS)
    held_numbers = numbers_in(text)
    shares = [one for one in held_numbers if 0.0 < one < 1.0]
    others = [one for one in held_numbers if one >= 1.0 or one <= 0.0]
    if not shares or len(others) < 2:
        return out
    for share in shares:
        places = len(f"{share}".split(".")[-1]) if "." in f"{share}" else 1
        near = 0.5 * 10.0 ** -places
        if any(abs(share - (top / bottom)) <= near
               for top in others for bottom in others if bottom and top != bottom):
            continue
        out.append(f"the share {share:g} is not what any two of its own numbers come to")
    return out


def common_faults(store, held: dict, about: list) -> list:
    """Intention: what is wrong without being wrong in logic - the ordinary ways a reading goes wrong."""
    out = []
    if str(held.get(notes.PROVES, "")).strip() and not str(held.get(notes.DOES_NOT_PROVE, "")).strip():
        out.append("it states what it proves and no limit on it")
    parts = [(part, str(held.get(part, "")).strip()) for part in notes.PARTS]
    for at, (part, text) in enumerate(parts):
        for other, more in parts[at + 1:]:
            if text and _same_words(text, more):
                out.append(f"its {part} and its {other} say the same words")
    if not about:
        out.append("it is about nothing the store names")
    for one in about:
        if not store.current(subject=one):
            out.append(f"it is about {one}, which the store holds nothing of")
    return out


def over(store, note: str, stands: dict | None = None, level: int | None = None,
         stood_on: dict | None = None) -> dict:
    """Intention: one note read by all three passes, and a contender written for each pass that found something.

    A pass that finds nothing writes nothing - silence from a pass is the pass agreeing, and a note saying "I
    found no fault" would fill the web with agreement nobody can use.
    """
    held = notes.read(store, note)
    about = notes.about(store, note)
    found = {LOGIC: logic_faults(held, stands, note, stood_on), MATHS: maths_faults(held),
             COMMON: common_faults(store, held, about)}
    wrote = {}
    for pass_name, faults in found.items():
        if not faults:
            continue
        wrote[pass_name] = notes.write(
            store, note, pass_name,
            says="; ".join(faults),
            proves="that this much of the note is wrong as it stands",
            does_not_prove="that the rest of the note is wrong, or that this pass has found everything",
            infers="the note wants writing again before anything is built on it",
            level=level)
    return {"note": note, "found": {name: list(faults) for name, faults in found.items() if faults},
            "wrote": wrote, "clean": not wrote}
