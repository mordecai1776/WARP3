# WARP3/warp2/store/calibration.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/calibration.py
#  Used by   : warp2/sweep/kg_sweep.py (by_models - the judges' own turn reckons what reality has settled since
#              last time); warp2/store/sureness.py reads `of_judge` when it comes to weigh who is judging; tests.
#  Uses      : warp2/integrity/agree.py (Agreement.on - every judge's reading of one thing, with the bytes it
#              read); warp2/tags/grounding.py (the ladder - what counts as reality); warp2/store/sureness.py
#              (MOST - the range a score is said in); warp2/chat_learning/ledger.py (JUDGING - a model's own
#              score book, which is where a judge's calibration belongs rather than in a second record).
#  Description:
#    CONFIDENCE TESTED AGAINST REALITY, AND THE JUDGE PAYS FOR IT.
#    A judge said 900 about a thing. The thing was later proven, or it was
#    taken out of the KG as wrong. Until now nothing ever went back and
#    compared the two: agree.py measured how far judges sat FROM EACH OTHER,
#    which catches a judge that is out of step but says nothing about a whole
#    bench that is confidently wrong together.
#    WHAT REALITY IS, AND IT IS READ AND NEVER GUESSED: a thing whose grade
#    has reached ground truth - Andrew said it, or a test passed on the exact
#    bytes - came true (1). A thing nothing is true of any more - every fact
#    about it invalidated, which is exactly what taking it out of the KG
#    leaves - came false (0). Anything else is NOT TESTED YET and is scored by
#    nobody; a thing nobody has settled must never be read as a thing that
#    came false.
#    HOW FAR OFF A JUDGE WAS: (what it said over the range - what happened)
#    squared. That is the Brier score, the standard measure of a stated
#    likelihood against an outcome, and it is the same measure the Eye already
#    keeps on its own gate predictions (`model_brier` in parts.json), so the
#    two agree on what "off" means. Nothing in it is chosen.
#    WHERE IT LANDS: the ledger, under `judging`, as that model's own running
#    mean - the same book that already holds what each model is worth at
#    teaching, conveying and tagging. A judge's score is its own; it is not a
#    fact about the thing it judged.
#    SCORED ONCE: the reckoning is written on the judgement itself
#    (`reckoned_against`), so a thing settled today is not paid for again
#    tomorrow, and the mark says what reality it was tested against.
#  User intention (Andrew, 2026-12-01 21:47): "confidence should be tested to
#    reality and affect a models personal score." BUILD_LOG 2511.
# ============================================================================
"""What a judge said, against what turned out to be true - and the judge's own score for it."""
from __future__ import annotations

from warp2.store.sureness import MOST
from warp2.tags import grounding

# Intention: written on a judgement once it has been paid for, so nothing is scored twice.
RECKONED = "reckoned_against"
# Intention: the ledger kind a judge's closeness to reality is kept under - ONE spelling of it, the ledger's own.
from warp2.chat_learning.ledger import JUDGING  # noqa: E402  (read here so the name is not spelled twice)
# Intention: what the reckoning calls the two outcomes, in words, on the judgement itself.
CAME_TRUE, CAME_FALSE = "came true", "came false"


def reality_of(store, about: str) -> tuple:
    """Intention: (what happened, in words) - 1.0 when the thing reached ground truth, 0.0 when nothing is true of
    it any more, and (None, why) while nothing has settled it. Read, never guessed."""
    on = str(about)
    held = store.current(subject=on)
    if not held:
        return 0.0, CAME_FALSE
    level = grounding.of_thing(store, on)
    if level >= grounding.GROUND:
        return 1.0, f"{CAME_TRUE}: {grounding.NAMES.get(level, level)}"
    return None, "not tested yet: nothing has proven it and nothing has taken it out"


def how_far_off(said: int, happened: float) -> float:
    """Intention: how far one reading was from what happened - its own likelihood over the range, minus the
    outcome, squared. The Brier score: 0 is exactly right, 1 is as wrong as a reading can be."""
    return (float(said) / float(MOST) - float(happened)) ** 2.0


def reckon_one(store, ledger, about: str) -> list:
    """Intention: every judge of this one thing paid for its reading, once. Nothing at all while the thing is not
    settled. What was scored, so a caller can say it."""
    from warp2.integrity.agree import Agreement
    happened, why = reality_of(store, about)
    if happened is None:
        return []
    paid = []
    for one in Agreement(store).on(str(about)):
        name = str(one["judgement"])
        if store.current(subject=name, attr=RECKONED):
            continue
        off = how_far_off(int(one["score"]), happened)
        if ledger is not None:
            # Intention: "*" is the thing this score is about, as the ledger's other kinds use it for a model's
            # standing across everything - a judge's calibration is one score, not one per subject.
            ledger.add(JUDGING, str(one["by"]), "*", off)
        store.assert_fact(name, "has", attr=RECKONED, value=why)
        paid.append({"judge": str(one["by"]), "said": int(one["score"]), "happened": happened,
                     "how_far_off": round(off, 6), "why": why})
    return paid


def waiting(store) -> list:
    """Intention: the things that have been judged and whose reality has since settled, with at least one judge
    not yet paid - the reckoning's own work list, read from the store and nowhere else."""
    from warp2.integrity.agree import JUDGEMENT
    about, done = {}, set()
    for fact in store.current(attr="about"):
        name = str(fact["subject"])
        if name.startswith(JUDGEMENT):
            about.setdefault(str(fact["value"]), []).append(name)
    for fact in store.current(attr=RECKONED):
        done.add(str(fact["subject"]))
    return sorted(thing for thing, names in about.items()
                  if any(name not in done for name in names) and reality_of(store, thing)[0] is not None)


def reckon(store, ledger, most: int = 0) -> dict:
    """Intention: the reckoning - as many settled things paid for as the caller has room for, oldest name first so
    the work goes round. With `most` left out, everything waiting."""
    work = waiting(store)
    taken = work if most <= 0 else work[:int(most)]
    paid = []
    for thing in taken:
        paid += reckon_one(store, ledger, thing)
    return {"settled": len(work), "reckoned": len(taken), "readings_paid": len(paid), "paid": paid}


def of_judge(ledger, model: str) -> dict:
    """Intention: A MODEL'S OWN SCORE FOR JUDGING - one less how far off it usually is, so 1 is a judge whose
    confidence has matched reality every time and 0 is one as wrong as a reading can be. A judge with nothing
    measured yet stands at one, the same shape the ledger uses for a tagger's trust: it is trusted until it has
    earned otherwise, and every reading moves it by what it was worth."""
    if ledger is None:
        return {"judge": str(model), "score": 1.0, "readings": 0, "usually_off_by": 0.0}
    mean, count = ledger.mean(JUDGING, str(model), "*")
    score = (1.0 - float(mean)) if count else 1.0
    return {"judge": str(model), "score": max(0.0, min(1.0, score)), "readings": int(count),
            "usually_off_by": round(float(mean), 6)}


def standing(ledger, models) -> list:
    """Intention: every judge's own score, worst first - what the model judging system reads."""
    return sorted((of_judge(ledger, model) for model in models), key=lambda one: one["score"])
