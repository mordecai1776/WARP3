# WARP3/warp2/store/sureness.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/sureness.py
#  Used by   : warp2/research/look.py and warp2/research/carried.py (a finding's sources are written at the
#              confidence their evidence supports, not at a magnitude chosen in a setting);
#              warp2/work/side/research_reliability.py (_join - the confidence re-measured the moment every model
#              has said); and EVERY decision that would rest on how sure a thing is; tests.
#  Uses      : warp2/integrity/agree.py (Agreement.spread - how far apart the judges are ON THE BYTES THEY
#              SHARED, and ENOUGH_JUDGES/FAR_APART, which are its rules and not a second copy of them);
#              warp2/tags/grounding.py (the ladder: stated, proven, checked, judged, one model, not known);
#              warp2/store/schema.py (RANGE - a confidence is a magnitude 1..1000, which is the schema's own
#              range and not a number chosen here).
#  Description:
#    HOW SURE A THING IS, MEASURED - AND NOT SURE AT ALL UNTIL MANY HAVE SAID.
#    What confidence was: a magnitude someone typed. Every source behind every
#    finding was written at 700 (WARP3_RESEARCH_MOST_CONFIDENCE), and research
#    concepts at 700, and that number never moved again - whether two judges
#    had agreed at 900 or sat 800 apart on the same bytes. It said nothing
#    about the thing. It was a size.
#    What confidence is now, in one sentence: THE MIDDLE OF WHAT ENOUGH JUDGES
#    SAID ABOUT THE SAME BYTES WHEN THEY AGREE, THE LOWEST OF WHAT THEY SAID
#    WHEN THEY DO NOT, AND, UNTIL THEN, ONLY WHAT THE THING'S OWN GROUNDING
#    SUPPORTS. Nothing in it is chosen:
#      - the judges' scores are their own measurements, grouped by the bytes
#        they actually read (agree.py: two readings of two versions are not a
#        disagreement);
#      - how many judges are enough, and how far apart is too far, are
#        agree.py's own rules;
#      - a thing nobody has judged, or that one judge alone has read, is not
#        raised by judgement at all - it carries what its grounding grade is
#        worth and says so. A reading is not a verdict.
#      - WHEN THEY DISAGREE THE LOWEST READING STANDS. At least one judge is
#        not measuring what it claims to, and picking the flattering one would
#        make a disagreement look like a verdict.
#    AND BEFORE A DECISION. `may_decide_on` is the gate: a decision may rest on
#    ground truth (Andrew said it, or a test passed on the exact bytes - those
#    need no jury) or on a thing enough judges have agreed on. Anything else is
#    a CONTENDER, not a ground, and the gate says which it is and why.
#  User intention (Andrew, 2026-12-01 21:27): "confidence should be measured
#    not just size it should be judged by many before and decisions". And
#    (2026-09-25) "no single opinion settles anything". BUILD_LOG 2510.
# ============================================================================
"""How sure a thing is, measured from the judges and its grounding - and whether a decision may rest on it."""
from __future__ import annotations

from warp2.tags import grounding

# Intention: the range a confidence is written in - the schema's own (schema.py refuses anything outside it).
LEAST, MOST = 1, 1000


def _in_range(value: float) -> int:
    """Intention: a magnitude the schema will accept, by the schema's own ends and nothing else."""
    return int(max(LEAST, min(MOST, round(float(value)))))


def grounded(store, subject: str) -> int:
    """Intention: what the thing's own grounding alone supports - the ladder's weight for where it came from, read
    across the whole range. Andrew's word is the whole range; a finding nothing has checked is the bottom step of
    it. This is the answer while nothing has judged the thing, and it is an honest one: it says where it came
    from, which is all that is known."""
    return _in_range(grounding.weight(grounding.of_thing(store, str(subject))) * MOST)


def judged(store, subject: str) -> dict:
    """Intention: how the judges stand on this thing, asked of the one place that measures it (agree.py) so there
    is one rule for how many are enough and how far apart is too far."""
    from warp2.integrity.agree import Agreement
    return Agreement(store).spread(str(subject))


def readings_of(store, subject: str) -> list:
    """Intention: each judge's reading of this thing, on the bytes most of them shared - (who, what it said)."""
    from warp2.integrity.agree import Agreement
    held = Agreement(store).on(str(subject))
    by_bytes: dict = {}
    for one in held:
        by_bytes.setdefault(str(one["saw"]), []).append(one)
    best = max(by_bytes.values(), key=len) if by_bytes else []
    return [(str(one["by"]), int(one["score"])) for one in best]


def weight_of(ledger, judge: str) -> float:
    """Intention: how much this judge's word weighs - its own measured score for judging (calibration.of_judge),
    which is one for a judge nothing has tested yet and zero for one as wrong as a reading can be."""
    from warp2.store.calibration import of_judge
    return float(of_judge(ledger, judge)["score"])


def weighted_middle(readings: list, ledger=None) -> tuple:
    """Intention: THE MIDDLE OF WHAT THE JUDGES SAID, EACH WEIGHTED BY HOW RIGHT IT HAS BEEN (BUILD_LOG 2524). The
    reading at which more than half the weight has been counted, walking from the lowest - which is the plain
    middle agree.py already reports when every judge weighs the same, and leans away from a judge whose confidence
    has not matched reality when they do not. Gives (the middle, the weight behind it); a bench that carries no
    weight at all gives (None, 0.0), because judges who have each been as wrong as a reading can be settle
    nothing.
    """
    weighed = sorted(((said, weight_of(ledger, who)) for who, said in readings), key=lambda pair: pair[0])
    whole = sum(weight for _said, weight in weighed)
    if whole <= 0.0:
        return None, 0.0
    so_far = 0.0
    for said, weight in weighed:
        so_far += weight
        if so_far > whole / 2.0:
            return int(said), whole
    return int(weighed[-1][0]), whole


def measured(store, subject: str, ledger=None) -> dict:
    """Intention: THE WHOLE ANSWER - the confidence and what it rests on, so a reader never has the number without
    knowing whether anything judged it. With a `ledger` the judges are weighed by how right each has been
    (BUILD_LOG 2524); without one they all weigh the same and the answer is what it was."""
    on = str(subject)
    floor = grounded(store, on)
    stand = judged(store, on)
    level = grounding.of_thing(store, on)
    if level >= grounding.GROUND:
        # Intention: ground truth needs no jury. Andrew's word and a proof on the exact bytes ARE the measurement.
        return {"confidence": floor, "rests_on": grounding.NAMES.get(level, str(level)),
                "judges": int(stand.get("judges") or 0), "agree": stand.get("agree"),
                "says": f"{grounding.NAMES.get(level, level)}: it needs no jury"}
    if stand.get("agree") is True:
        middle, weight = weighted_middle(readings_of(store, on), ledger)
        if middle is None:
            # Intention: they agree, and not one of them has ever been right. That settles nothing.
            return {"confidence": floor, "rests_on": "its grounding alone", "judges": int(stand["judges"]),
                    "agree": True, "weight": 0.0,
                    "says": f"{stand['says']} - but no judge of it carries any weight"}
        return {"confidence": _in_range(middle), "rests_on": "the judges, weighed by how right each has been",
                "judges": int(stand["judges"]), "agree": True, "weight": weight, "says": stand["says"]}
    if stand.get("agree") is False:
        # Intention: the lowest reading stands. A disagreement is not a verdict, and the flattering reading would
        # make it look like one.
        return {"confidence": _in_range(min(stand["scores"])), "rests_on": "the lowest of judges who disagree",
                "judges": int(stand["judges"]), "agree": False, "says": stand["says"]}
    return {"confidence": floor, "rests_on": "its grounding alone",
            "judges": int(stand.get("judges") or 0), "agree": None, "says": stand.get("says", "")}


def of(store, subject: str, ledger=None) -> int:
    """Intention: the measured confidence on its own, for a writer that only needs the magnitude."""
    return int(measured(store, subject, ledger)["confidence"])


def unjudged(store, subject: str) -> int:
    """Intention: what to write a brand new thing at - what its grounding supports and not a step more. This is
    what replaced a setting that said 700 for everything, judged or not."""
    return grounded(store, subject)


def may_decide_on(store, subject: str, ledger=None) -> tuple:
    """Intention: THE GATE BEFORE A DECISION. (whether a decision may rest on this thing, and why either way)."""
    on = str(subject)
    level = grounding.of_thing(store, on)
    if level >= grounding.GROUND:
        return True, f"{grounding.NAMES.get(level, level)}: ground truth needs no jury"
    stand = judged(store, on)
    if stand.get("agree") is True:
        if weighted_middle(readings_of(store, on), ledger)[0] is None:
            return False, f"{stand['says']}, and no judge of it carries any weight - a contender, not a ground"
        return True, stand["says"]
    if stand.get("agree") is False:
        return False, f"the judges do not agree, so this is a contender, not a ground - {stand['says']}"
    return False, f"not judged by enough yet, so this is a contender, not a ground - {stand.get('says', '')}"


def restate(store, subject: str, ledger=None) -> dict:
    """Intention: the measurement written onto the thing, so the KG holds how sure it is and what that rests on -
    this is what "confidence tags redone in the upkeep" means. A restatement of what is already true is dropped by
    the lane, so a thing nothing has changed about costs one read and no write."""
    said = measured(store, str(subject), ledger)
    store.assert_fact(str(subject), "has", attr="sureness", value=str(said["confidence"]))
    store.assert_fact(str(subject), "has", attr="sureness_rests_on", value=str(said["rests_on"]))
    return said

# -- the grade, and the old magnitudes ---------------------------------------
# Intention (BUILD_LOG 2524, Andrew 2026-12-02 09:03: "then get it done"): WHY THE GRADE AND NOT ONLY THE
# MAGNITUDE. Measured 2026-12-02: what actually governs what a model is handed, and what a training row weighs, is
# the GROUNDING GRADE (store/context.py weights every fact by grounding.weight, and so do train/dataset.py and
# train/tag_skill.py). The confidence magnitude is read by the screens, the shared feed and the procedural layer's
# own separate measure - by nothing that decides. So measuring confidence made the record honest and changed
# nothing about what reaches a model. The ladder has a rung that says "2 judged - every model judged it right",
# and ALMOST NOTHING EVER CLIMBED IT: rule() hands out that grade only for a fact that says told_by: make:..., and
# research review raises a finding to "checked". A bench could agree at 900 on the same bytes and the thing stayed
# at "not known". `confer` is that rung, reached the way it says: enough judges, agreeing, carrying weight.

# Intention: why a grade was raised, kept on the facts that were ended so the history answers for itself.
BECAUSE = "the judges agreed on the same bytes, weighed by how right each has been"


def confer(store, subject: str, ledger=None) -> dict:
    """Intention: THE JUDGES' VERDICT PUT ON THE THING'S GRADE. When enough of them agree on the same bytes and
    they carry weight, every fact of it that stands BELOW "judged" is stated again at "judged" - which is what
    makes the verdict reach the context a model is handed and the weight of a training row. NOTHING IS EVER
    LOWERED: a fact already proven, stated or checked is left exactly as it is, and a thing whose own grade is
    already at least "judged" is not touched at all."""
    on = str(subject)
    may, why = may_decide_on(store, on, ledger)
    if not may:
        return {"subject": on, "raised": 0, "why": why}
    # Intention: FACT BY FACT AND NOT BY THE THING'S GRADE. A thing's grade is the best grade of anything true of
    # it, so one proven fact would have said "already judged" and left every other fact of it sitting at "not
    # known" - still weighted at a sixth in every context and every training row. The filter is per fact.
    below = [fact for fact in store.current(subject=on) if grounding.of(fact) < grounding.JUDGED]
    if not below:
        return {"subject": on, "raised": 0, "why": "nothing of it stands below judged"}
    from warp2.research.grade import restate
    raised = restate(store, below, grounding.JUDGED, f"graded judged: {BECAUSE}")
    return {"subject": on, "raised": int(raised), "why": why}


def waiting_to_be_graded(store, most: int = 0) -> list:
    """Intention: the things enough judges have agreed on whose grade has not caught up - the conferring's own work
    list, read from the store. Oldest name first so the work goes round."""
    from warp2.integrity.agree import JUDGEMENT
    about = set()
    for fact in store.current(attr="about"):
        if str(fact["subject"]).startswith(JUDGEMENT):
            about.add(str(fact["value"]))
    # Intention (2524): STOPS AS SOON AS IT HAS WHAT IT WAS ASKED FOR. Asking how the judges stand on one thing
    # reads every fact that says `about`, so walking all of them to fill a list of ten was ten times the work and
    # a hundred times the wait - measured 105 seconds over 196 judged things.
    found = []
    for thing in sorted(about):
        if not any(grounding.of(fact) < grounding.JUDGED for fact in store.current(subject=thing)):
            continue
        if judged(store, thing).get("agree") is not True:
            continue
        found.append(thing)
        if 0 < int(most) <= len(found):
            break
    return found


def grade_what_is_judged(store, ledger=None, most: int = 0) -> dict:
    """Intention: the conferring over as many waiting things as the caller has room for; what moved."""
    work = waiting_to_be_graded(store, most)
    raised, facts = [], 0
    for thing in work:
        said = confer(store, thing, ledger)
        if said["raised"]:
            raised.append(thing)
            facts += said["raised"]
    return {"waiting": len(work), "graded": len(raised), "facts_restated": facts, "things": raised}


class Measures:
    """Intention: what each thing measures, worked out ONCE for each and kept for the walk.

    Intention (BUILD_LOG 2524, measured 2026-12-02 - MY OWN DEFECT, FOUND BY RUNNING IT): asking `of(store,
    subject)` per fact read the judges of that subject, and reading the judges of one thing is a scan of every
    fact that says `about` in the whole store. Over twenty-one thousand facts that is twenty-one thousand scans:
    the first run did not finish a single bite in six minutes. The judged things are read ONCE here instead, so a
    subject nothing has judged costs only a read of its own facts, and a subject that has been judged costs the
    judges once however many of its facts carry a magnitude.
    """

    def __init__(self, store, ledger=None) -> None:
        """Intention: the store, the ledger the judges are weighed by, and the set of things anything has judged."""
        from warp2.integrity.agree import JUDGEMENT
        self.store, self.ledger = store, ledger
        self.judged_about = {str(fact["value"]) for fact in store.current(attr="about")
                             if str(fact["subject"]).startswith(JUDGEMENT)}
        self.held: dict = {}

    def of(self, subject: str) -> int:
        """Intention: what this thing measures - the judges' weighed middle when it has been judged, else what its
        own grounding supports, and each thing worked out once."""
        on = str(subject)
        if on not in self.held:
            self.held[on] = of(self.store, on, self.ledger) if on in self.judged_about else grounded(self.store, on)
        return self.held[on]


def not_measured_yet(store, most: int = 0, measures=None) -> list:
    """Intention: THE FACTS STILL CARRYING A MAGNITUDE NOBODY MEASURED. Measured 2026-12-02 on the live store:
    21,166 of 21,419 facts that carry a confidence carry exactly 700 - the number a setting used to hand out to
    every source behind every finding, judged or not - and none carried a measured one, because taking the setting
    out (2510) only changed what is written from then on. These are those facts: a `supports` edge whose
    confidence is not what its own subject measures now. Only `supports` is read, because that is the relation a
    confidence is written on, and reading every fact of the store to find them took six minutes."""
    knows = Measures(store) if measures is None else measures
    found = []
    for fact in store.current(relation="supports"):
        held = fact.get("confidence")
        if held is None:
            continue
        if int(held) != knows.of(str(fact["subject"])):
            found.append(fact)
            if 0 < int(most) <= len(found):
                break
    return found


def measure_again(store, ledger=None, most: int = 0, measures=None) -> dict:
    """Intention: those facts stated again at what their subject really measures - the old statement ended with the
    reason, so "why did this change" stays answerable. Bounded, because this is tens of thousands of lane writes
    on a tree where an append is not free. A caller doing this in bites hands the same `measures` back each time,
    so the judged things are read once for the whole walk and not once a bite."""
    knows = Measures(store, ledger) if measures is None else measures
    moved, was, now = 0, {}, {}
    for fact in not_measured_yet(store, most, knows):
        subject = str(fact["subject"])
        measure = knows.of(subject)
        held = int(fact["confidence"])
        store.invalidate(str(fact["key"]), reason=f"confidence {held} was never measured; it measures {measure}")
        store.assert_fact(subject, str(fact["relation"]), fact.get("object"), attr=fact.get("attr"),
                          value=fact.get("value"), confidence=measure)
        # Intention (BUILD_LOG 2564): the histograms are keyed by the confidence AS TEXT ("700", not 700). The sweep's
        # result is kept by exact persistence, which rightly refuses a number key (it would come back as text and the
        # kept copy would not be the thing made); main 23431 sealed on that refusal. Text keys keep exactly.
        was[str(held)], now[str(measure)] = was.get(str(held), 0) + 1, now.get(str(measure), 0) + 1
        moved += 1
    return {"restated": moved, "was": was, "now": now}
