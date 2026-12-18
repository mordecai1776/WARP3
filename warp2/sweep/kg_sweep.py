# WARP3/warp2/sweep/kg_sweep.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/sweep/kg_sweep.py
#  Used by   : warp2/work/side/doctor.py, warp2/run.py (`sweep`).
#  Uses      : warp2/store/store.py (current, pairs, invalidate — a fact is
#              marked untrue with its reason, never deleted),
#              warp2/store/retiring.py (may_go — the gate: a user intention is
#              never retired, gathered data only when it tells nothing others
#              do not),
#              warp2/store/calibration.py (reckon — what each judge said against
#              what turned out to be true, onto that model's own score),
#              warp2/store/sureness.py (grade_what_is_judged — the verdict put on
#              the grade, which is what reaches a model's context; measure_again —
#              the old unmeasured magnitudes restated),
#              warp2/make/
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
#  2026-11-17 (BUILD_LOG 1714): the judges see the state here, as everywhere
#    else they judge; a batch judged wrong is also noted as a mistake.
#  2026-12-09 (BUILD_LOG 2823): any_waiting_to_be_judged - a yes/no that stops
#    at the first concept waiting, for the doctor's `behind` between steps.
# ============================================================================
from __future__ import annotations

import contextlib
import re
import time

from warp2.record.swallowed import noted
from warp2.sweep.seen import Seen, looks_of

# Intention: the relations a concept is linked by, as the KG agents write them.
LINKS = ("contains", "depends_on", "supports", "contradicts", "defines", "triggers", "derives")

# Intention: how many concepts a batch holds when nothing can say what the models can take - only then.
A_HANDFUL = 10  # fault: ok no room could be read, so a few is the one honest guess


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


def take_out(store, cid: str, why: str, say=None) -> int:
    """Intention: every current fact about the concept, and every link to it, marked untrue - UNLESS THE RETIRING
    GATE REFUSES IT (warp2/store/retiring.py, BUILD_LOG 2509). A user intention is never taken out, and gathered
    data or research is taken out only when every statement it makes is also made by something else kept. A
    refusal writes nothing and is stated on the thing itself, so the reason is in the KG."""
    from warp2.store.retiring import may_go
    if not may_go(store, cid, say):
        return 0
    count = 0
    for fact in store.current(subject=cid) + store.current(obj=cid):
        store.invalidate(str(fact["key"]), reason=f"kg sweep: {why}")
        count += 1
    return count


def by_code(store, apply: bool = True) -> dict:
    """Intention: echoes and orphans taken out (or only listed).
    Intention (BUILD_LOG 3058): it also says where its seconds went - reading the prompts, the concepts, the links,
    the definition asks (and how many), taking out - because measured 2026-12-18 13:23 UTC it took 421.6 s and
    found nothing (0 echoes, 0 orphans over 2,487 concepts), and no part of that time had a name."""
    began = time.monotonic()
    clock = PartClock()
    with clock.timing("prompts"):
        prompts = _own_prompts()
    with clock.timing("concepts"):
        concepts = _concepts(store)
    with clock.timing("linked"):
        linked = _linked(store)
    echoes, orphans = [], []
    definition_asks = 0
    for cid, row in concepts.items():
        name = " ".join(re.sub(r"[^a-z0-9]+", " ", row["name"].lower()).split())
        # Intention: three words or more, word for word from a prompt — two
        # words ("knowledge graph") are too often a real concept that a prompt
        # also happens to name.
        if len(name.split()) >= 3 and f" {name} " in f" {prompts} ":
            echoes.append(cid)
        elif cid not in linked:
            definition_asks += 1
            with clock.timing("definition_asks"):
                has_definition = bool(store.current(subject=cid, attr="definition"))
            if not has_definition:
                orphans.append(cid)
    taken, refused = 0, []
    if apply:
        for cid in echoes:
            got = take_out(store, cid, "an echo of the warp's own prompt, not a concept")
            taken += got
            if not got:
                refused.append(cid)
        for cid in orphans:
            got = take_out(store, cid, "an orphan: a name with no definition and no link")
            taken += got
            if not got:
                refused.append(cid)
    # Intention (2509): what the gate refused is said here too, so a sweep that took nothing says why rather than
    # looking as though it found nothing.
    return {"concepts": len(concepts), "echoes": echoes, "orphans": orphans, "facts_taken_out": taken,
            "the_gate_refused": refused, "definition_asks": definition_asks,
            "part_seconds": _code_check_seconds(clock, began)}


def _code_check_seconds(clock: "PartClock", began: float) -> dict:
    """Intention (BUILD_LOG 3058): the code check's named parts and what is left unnamed (taking out, mostly)."""
    out = {name: round(spent, 3) for name, spent in clock.kept.items()}
    out["unnamed"] = round(max(0.0, time.monotonic() - began - sum(clock.kept.values())), 3)
    return out


def _line(store, cid: str, name: str) -> str:
    """Intention: one concept as the judges see it: name, definition, and its links."""
    said = store.current(subject=cid, attr="definition")
    links = [f"{f['relation']} {str(f['object']).replace('concept:', '').replace('_', ' ')}"
             for f in store.current(subject=cid) if f.get("relation") in LINKS and f.get("object")]
    return (f"{name}: {said[0]['value'] if said else '(no definition)'}"
            + (f" (links: {'; '.join(links[:6])})" if links else ""))


def _keep_the_readings(store, batch: list, verdict: dict) -> int:
    """Intention (2524): one judgement per judge per thing - its own sureness that THAT thing is right, and the
    exact line it read. A judge that called the item wrong is recorded as that much UNsure of it; one that did not
    is recorded at its own score. How many readings were written."""
    from warp2.integrity.agree import Agreement
    said = Agreement(store)
    wrote = 0
    for at, (cid, line) in enumerate(batch, start=1):
        for model, score in (verdict.get("by") or {}).items():
            called_wrong = at in set((verdict.get("wrong_by") or {}).get(model) or [])
            sure = (1.0 - float(score)) if called_wrong else float(score)
            try:
                # Intention: the reason is given whole; how much of it is kept is agree.py's own rule, said in
                # one place there and not again here.
                said.judged(cid, model, int(round(sure * 1000.0)), saw=line.encode("utf-8"),
                            why=(verdict.get("why") or {}).get(model, ""))
                wrote += 1
            except Exception as exc:  # fault: ok a judge that already scored these exact bytes is not recorded twice
                noted("warp2/sweep/kg_sweep.py:_keep_the_readings", exc)
    return wrote


def waiting_to_be_judged(state, store) -> int:
    """Intention (BUILD_LOG 2525): how many concepts have not been judged AS THEY LOOK NOW - what the step reads to
    say whether its own work is piling up. Counted off the same two things the judging itself reads, so there is
    one answer and not two."""
    seen = Seen(state, "kg_judged")
    return sum(1 for cid, row in _concepts(store).items()
               if seen.fresh(cid, looks_of(_line(store, cid, row["name"]))))


def any_waiting_to_be_judged(state, store) -> bool:
    """Intention (BUILD_LOG 2823): WHETHER ANYTHING IS WAITING, NOT HOW MUCH. The doctor's `behind` only needs
    yes or no, and it is asked between steps, every other slot of a round. Counting read every concept's
    definition and links (two KG reads a concept, over thousands of concepts): measured 2026-12-09, three of
    five 2-minute silences caught between steps were inside this count. Same rule as `waiting_to_be_judged`:
    a concept never judged answers at once with no read of its lines; then the rest are looked at oldest first
    (the judging takes the newest first, so the oldest are the likeliest to wait) and the first one waiting
    ends the look. Agrees with `waiting_to_be_judged(...) > 0` always."""
    seen = Seen(state, "kg_judged")
    concepts = _concepts(store)
    if any(cid not in seen.rows for cid in concepts):
        return True
    for cid, row in sorted(concepts.items(), key=lambda kv: kv[1]["at"]):
        if seen.fresh(cid, looks_of(_line(store, cid, row["name"]))):
            return True
    return False


def _a_batch(store, seen, concepts: dict, room: int) -> list:
    """Intention: the next batch of concepts nobody has judged as they look now - as many as the room the models
    can really take allows, newest first. The room comes from the models' own prompt window (doctor.py); only when
    nothing can say what that is does it fall back to a handful."""
    batch, used = [], 0
    for cid, row in sorted(concepts.items(), key=lambda kv: kv[1]["at"], reverse=True):
        line = _line(store, cid, row["name"])
        if not seen.fresh(cid, looks_of(line)):
            continue
        if batch and room and used + len(line) > room:
            break
        batch.append((cid, line))
        used += len(line) + 3
        if not room and len(batch) >= A_HANDFUL:
            break
    return batch


def add_receipts(total: dict, more: dict) -> dict:
    """Intention (BUILD_LOG 2632, Codex 785): one panel's per-judge receipts added to the turn's - asks and seconds
    summed, request ids kept in order - so the whole turn's model calls can be joined to the house's lines."""
    for model, got in (more or {}).items():
        into = total.setdefault(model, {"model_asks": 0, "model_seconds": 0.0, "request_ids": []})
        into["model_asks"] += int(got.get("model_asks", 0))
        into["model_seconds"] = round(into["model_seconds"] + float(got.get("model_seconds", 0.0)), 3)
        into["request_ids"] += list(got.get("request_ids", []))
    return total


class PartClock:
    """Intention (BUILD_LOG 3057): seconds kept per named part of one judging turn, added up when a part runs more
    than once, and the rest of the turn (what no part names) shown as "unnamed" - so a slow turn
    says where its time went instead of only how long it took."""

    # Intention: an empty clock; nothing timed yet.
    def __init__(self) -> None:
        self.kept = {}

    # Intention: one part timed, its seconds added to the part's own total even if the part fails.
    @contextlib.contextmanager
    def timing(self, name: str):
        began = time.monotonic()
        try:
            yield
        finally:
            self.kept[name] = self.kept.get(name, 0.0) + (time.monotonic() - began)

    # Intention: every part's seconds; the batch split into the panel and the rest of the batch (writing the
    # readings, taking out, marking seen); and what is left of the whole turn once every named part is taken off.
    def seconds(self, began: float, panels: float) -> dict:
        whole = time.monotonic() - began
        out = {name: round(spent, 3) for name, spent in self.kept.items() if name != "batch"}
        batch = self.kept.get("batch", 0.0)
        out["panel"] = round(float(panels), 3)
        out["batch_outside_panel"] = round(max(0.0, batch - float(panels)), 3)
        out["unnamed"] = round(max(0.0, whole - sum(self.kept.values())), 3)
        return out


def by_models(state, store, fleet, ledger, room: int = 0, seconds: float = 0.0) -> dict:
    """Intention: the newest unjudged concepts judged by every model - BATCH AFTER BATCH WHILE THE TURN HAS TIME
    (BUILD_LOG 2525).
    WHY: measured 2026-12-02, the KG held 2,407 named concepts and this judged ONE batch per turn, on every OTHER
    turn of a step that comes round about once a day. That is months to go over the KG once, and the judging is
    what the grade, the confidence and every judge's own score all rest on. Nothing about one batch was wrong; one
    batch was the whole of it. So the turn now keeps going while it has time, and the concepts are read ONCE for
    the whole turn rather than once a batch. With no seconds given it does exactly one batch, as before."""
    from warp2.make.judges import Judges
    from warp2.store import calibration, sureness
    began = time.monotonic()
    seen = Seen(state, "kg_judged")
    concepts = _concepts(store)
    rounds, judged_now, taken_all, refused_all, readings = 0, 0, [], [], 0
    # Intention (BUILD_LOG 2632): every batch's panel receipts and seconds, summed for the turn.
    receipts, panels = {}, 0.0
    # Intention (BUILD_LOG 3057): THE TURN'S OWN SECONDS SPLIT INTO ITS PARTS, so the time outside the panel has a
    # name. Measured 2026-12-18: kg_by_models took 1,542 s to judge ONE concept; the panel was 617 s of it, and the
    # other 925 s had no name - choosing the batch, the three upkeep jobs, or saving what was seen.
    parts = PartClock()
    while True:
        with parts.timing("pick"):
            batch = _a_batch(store, seen, concepts, room)
        if not batch:
            break
        rounds += 1
        judged_now += len(batch)
        with parts.timing("batch"):
            answer = _one_batch(state, store, fleet, ledger, seen, batch)
        taken_all += answer["taken_out"]
        refused_all += answer["the_gate_refused"]
        readings += answer["readings"]
        add_receipts(receipts, answer.get("receipts", {}))
        panels += float(answer.get("panel_seconds", 0.0))
        if seconds <= 0.0 or time.monotonic() - began >= float(seconds):
            break
    with parts.timing("seen_save"):
        seen.save()
    # Intention: the three upkeep jobs once for the whole turn, not once a batch - each is a read of the store.
    with parts.timing("reckon"):
        reckoned = calibration.reckon(store, ledger, most=max(judged_now, 1))
    with parts.timing("grade"):
        graded = sureness.grade_what_is_judged(store, ledger, most=max(judged_now, 1))
    with parts.timing("remeasure"):
        remeasured = sureness.measure_again(store, ledger, most=max(judged_now, 1))
    part_seconds = parts.seconds(began, panels)
    if not rounds:
        return {"did": "nothing", "why": "every concept has been judged as it looks now", "reckoned": reckoned,
                "graded": graded, "remeasured": remeasured, "part_seconds": part_seconds}
    return {"did": "judged", "judged": judged_now, "batches": rounds, "readings": readings,
            "taken_out": taken_all, "the_gate_refused": refused_all, "reckoned": reckoned, "graded": graded,
            "remeasured": remeasured, "seconds": round(time.monotonic() - began, 1),
            "judge_receipts": receipts, "panel_seconds": round(panels, 3), "part_seconds": part_seconds}


def _one_batch(state, store, fleet, ledger, seen, batch: list) -> dict:
    """Intention: one batch asked of every model, each judge's reading written down, and what the panel's weight
    called wrong taken out (through the retiring gate). What it came to."""
    from warp2.make.judges import Judges
    # Intention (BUILD_LOG 2511, Andrew 2026-12-01 21:47: "confidence should be tested to reality and affect a
    # models personal score"): THIS TURN PAYS FOR THE LAST VERDICTS BEFORE IT MAKES NEW ONES. Everything already
    # judged whose reality has settled since - proven, or taken out of the KG with nothing true of it any more -
    # is compared with what each judge said about it, and the difference goes on that model's own score. This is
    # the right turn for it: the judges' own, already holding the store and the ledger.
    # AS MANY AS THIS TURN IS ABOUT TO JUDGE, and at least one so the work always moves on. The two then run in
    # step - a verdict made is a verdict paid for - and no number here is chosen. It is bounded at all because
    # reading every judge of one thing is a read of the store, so a backlog paid in one go would be a scan a
    # thing (agree.Agreement.on).
    answer = "\n".join(f"{at}. {line}" for at, (_cid, line) in enumerate(batch, start=1))
    # Intention (BUILD_LOG 1714): the judges are given the state here too, as staging, the agents' review, the
    # whole-file evaluation and practice give it (1713) - so each judge's sight (1708) counts in this verdict.
    verdict = Judges(fleet, ledger, state_dir=state).judge(
        "kg", "concepts in the knowledge graph, each with its definition and links", answer,
        ["each item is a real concept, not a phrase copied from somewhere",
         "each definition is true", "each link is true"], everyone=True)
    # Intention (BUILD_LOG 2524, measured 2026-12-02): EACH JUDGE'S OWN READING OF EACH THING, WRITTEN DOWN.
    # Until now the panel's verdict was used and thrown away: of 673 judgements in the live KG, every one was
    # signed "twin", and all 196 things that had been judged rested on a SINGLE reading - so nothing in the store
    # had ever been judged by many, agreement could never be measured, the grade could never be conferred and no
    # judge could ever be scored against reality. The panel reads each thing's own line, so each judge's reading
    # is recorded against THAT thing and against the bytes it actually read, which is what agree.py groups by.
    readings = _keep_the_readings(store, batch, verdict)
    taken, refused = [], []
    if verdict["by"]:
        for at in verdict["wrong_items"]:
            if 1 <= at <= len(batch):
                cid = batch[at - 1][0]
                # Intention (2509): a judge calling something wrong is not enough to take out a user intention or a
                # piece of gathered data that still tells something others do not. The gate answers first.
                if take_out(store, cid, f"judged wrong by the models (item {at} of a batch of {len(batch)})"):
                    taken.append(cid)
                else:
                    refused.append(cid)
    for cid, line in batch:
        seen.looked(cid, looks_of(line), "taken out" if cid in taken else "kept")
    return {"taken_out": taken, "the_gate_refused": refused, "readings": readings, "score": verdict["score"],
            "receipts": verdict.get("receipts", {}), "panel_seconds": verdict.get("panel_seconds", 0.0)}
