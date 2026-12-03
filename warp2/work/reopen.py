# WARP3/warp2/work/reopen.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/reopen.py
#  Used by   : warp2/work/loop.py (once at the start of every run; and
#              reopen_learned each pass beside reopen_false_builds),
#              WARP3/reopen_false_builds.py (the same answer, printed, by hand).
#  Uses      : warp2/train/code_front.py, warp2/train/rule_scores.py,
#              warp2/train/outputs.py (reopen_learned — BUILD_LOG 911),
#              warp2/store/projects.py (`realises` — the ONE definition of
#              whether an area has actually been built),
#              warp2/work/queue.py (`WorkQueue.reopen` — the ONE writer of a
#              work item's state, and the reading that held it down).
#  Description:
#    Ask the current question of every old answer. Every completed `build` unit
#    whose area is not realised is put back to open, and the closure and the
#    reading that held it down are ended with a stated reason.
#  User intention (Andrew):
#    2026-09-11: "fold it into the loop instead." This began as a program he
#    would run by hand, on the argument that editing the record of what was
#    finished is his to look at first. He reversed that after the run of
#    2026-09-11, where the record shows the program was never run and the pass
#    went straight back to research with two build units open out of sixty-two.
#    A correction that depends on somebody remembering is not a correction.
#
#    It is safe to ask on every start, and that is why there is no "already
#    done" flag to keep. The question only matches a unit that is DONE and
#    whose area is NOT realised. A unit this reopens is open, so it cannot
#    match again; a unit that later closes on a realised area cannot match
#    either, because `_build_done` now asks this same question through the
#    same function. Nothing is remembered because nothing needs to be.
# ============================================================================
from __future__ import annotations

from warp2.store.projects import realises

# Intention: the one sentence this correction puts into the record, so the
# closure and the hold it ends are both explained by the same words.
WHY = ("completed without passing behavior proof bound to current source and test bytes")


def false_builds(store) -> list:
    """Every completed build unit whose area is not realised.

    Intention: the unit points at its artifact with `derives`, written when the
    unit was offered. That is the same reading `truth.py` and `settled.py` both
    make, so a renamed id cannot make this look at the wrong thing.
    """
    out = []
    for fact in store.current(attr="state"):
        subject = str(fact["subject"])
        if not subject.startswith("work:build:"):
            continue
        # Intention: sunk is an honest failure, not a false success.
        if str(fact["value"]) != "done":
            continue
        derives = store.current(subject=subject, relation="derives")
        target = str(derives[0]["object"]) if derives else ""
        # Intention: an artifact a person retired is not a false build; it
        # was taken out on purpose (warp2/projects/retired.py).
        if not target or store.current(subject=target, attr="retired_because"):
            continue
        done, why = realises(store, target)
        if not done:
            out.append({"item": subject, "state": str(fact["value"]),
                        "target": target, "why": why})
    return sorted(out, key=lambda row: row["item"])


def reopen(queue, rows: list) -> int:
    """Put each unit back to open, through the door that owns its state.

    Intention: THE QUEUE IS THE ONE WRITER OF A WORK ITEM'S STATE. Asserting
    `state` here would be a second writer on one lane — the standing rule of
    2026-09-04, taken after 118 subject/attribute pairs were found holding two
    live answers — so this asks `WorkQueue.reopen` and knows nothing about how
    a closure is ended or what else has to be ended with it.
    """
    moved = 0
    for row in rows:
        queue.reopen(row["item"], WHY)
        moved += 1
    return moved


def reopen_false_builds(queue) -> dict:
    """Ask, correct, and say what moved.

    Intention: one call for the loop and one for the person, answering the same
    question the same way, so the hand-run program can never drift from what
    the run actually does.
    """
    rows = false_builds(queue.store)
    if not rows:
        return {"found": 0, "reopened": 0, "units": []}
    return {"found": len(rows), "reopened": reopen(queue, rows),
            "units": [{"item": row["item"], "target": row["target"],
                       "was": row["state"], "why": row["why"]} for row in rows]}


# Intention (Andrew, 2026-10-29, the hybrid; BUILD_LOG 911): A UNIT SET DOWN AS LEARNED COMES BACK WHEN A MODEL'S
# LEVEL ON THE RULES IT FAILED HAS RISEN above the level it was set down at — the simplest rule nearest the front
# first, so the loop works on the simplest failing thing. A unit set down with no level (nothing measured then) comes
# back as soon as any model has a level on its rules at all. Nothing is a bar: nothing has to be proven for a unit to
# come back, only to have moved.
LEARNED_WHY = "a model's level on the rules this unit failed has risen since it was set down"


def risen_learned(queue, scores) -> list:
    """Intention: the learned units whose rules some model is now better at than when they were set down, with the
    rank they come back at (worst times front of the simplest rule they failed)."""
    from warp2.train.code_front import code_front, simplest
    front = code_front()
    out = []
    for row in queue.learned_items():
        rules = row["rules"]
        if not rules:
            continue
        model, level = scores.best_level(rules)
        if level is None:
            continue
        if row["level"] is not None and level <= float(row["level"]):
            continue
        first = simplest(rules)
        error = 1.0 - level
        rank = front.weight(first) * (1.0 + error) if first else error
        out.append({"item": row["item"], "rules": rules, "was": row["level"], "now": round(level, 6),
                    "model": model, "first": first, "rank": round(rank, 6)})
    return sorted(out, key=lambda r: (-r["rank"], r["item"]))


def set_aside_refused(queue, scores) -> list:
    """Intention: every OPEN code unit that already has a refused attempt behind it (a complaint on record) is set down
    as learned now, instead of waiting weeks for its next turn to fail the same way — measured 2026-10-29: 202 open
    units, ~18 attempts a day. The rules come from its last complaint; the level from the models' record now."""
    from warp2.train.code_front import rules_of
    from warp2.work.truth import LEARNS_FROM_THE_GATE
    store = queue.store
    moved = []
    for item in queue.open_items():
        if str(item.get("kind")) not in LEARNS_FROM_THE_GATE:
            continue
        complaint = _text(store, item["item"], "last_complaint")
        if not complaint:
            continue
        rules = rules_of(complaint)
        _, level = scores.best_level(rules) if rules else (None, None)
        said = queue.set_aside(item["item"], rules, level, model=_text(store, item["item"], "refused_model"),
                               note=f"learned from: {complaint[:200]}")
        moved.append({"item": item["item"], "rules": rules, "level": level, "state": said["state"]})
    return moved


def _text(store, subject: str, attr: str) -> str:
    """Intention: one attribute of a subject as text; "" when none."""
    facts = store.current(subject=subject, attr=attr)
    return str(facts[0]["value"]) if facts else ""


def reopen_learned(queue, scores=None) -> dict:
    """Intention: open code units with a refusal behind them set down as learned; the learned units that have moved
    put back to open through the queue, ranked front first."""
    if scores is None:
        from pathlib import Path
        from warp2.train.outputs import Outputs
        from warp2.train.rule_scores import RuleScores
        scores = RuleScores(Outputs.for_state(Path(queue.store.state).parent))
    aside = set_aside_refused(queue, scores)
    rows = risen_learned(queue, scores)
    for row in rows:
        queue.reopen(row["item"], f"{LEARNED_WHY}: {row['was']} -> {row['now']} ({row['model']} on {row['first']})")
        queue.rerank(row["item"], row["rank"], why="worst times front of the simplest rule it failed")
    return {"found": len(rows), "reopened": len(rows), "set_aside": len(aside),
            "set_aside_units": [{"item": a["item"], "rules": a["rules"], "level": a["level"]} for a in aside],
            "units": [{"item": r["item"], "first": r["first"], "was": r["was"], "now": r["now"], "rank": r["rank"]}
                      for r in rows]}
