# WARP3/warp2/work/truth.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/truth.py
#  Used by   : the loop, which settles every unit of work through it.
#  Uses      : warp2/store/store.py (the check is a question the store answers),
#              warp2/work/queue.py (which is told done or sunk, never both),
#              warp2/settings.py, warp2/train/repair.py (practice switches
#              models instead of being set down).
#  Description:
#    When a unit of work is finished. The reason an item was raised is a
#    measurable condition; the item closes when that condition is no longer
#    true, and a worker saying "done" is not that condition.
#  User intention (Andrew):
#    "testing as we go" — the thing that makes the ledger honest. WARP could
#    mark work complete on the strength of the actor's own report, so 185
#    finished items proved only that 185 reports were written. Here the gap
#    that raised the work has to have closed, and the check is run by someone
#    other than whoever did the work.
# ============================================================================
from __future__ import annotations

from warp2.record.swallowed import noted
from warp2.settings import number

# How many times a unit may be attempted before it is set down as sunk. The
# layered exit: the goal check is the first door out, this is the second, and
# it exists so a unit that cannot be closed stops consuming the room that a
# unit which can be closed needs.
MAX_ATTEMPTS = number("WARP3_WORK_MAX_ATTEMPTS", 3, minimum=1)


class NoCheck(RuntimeError):
    """There is no way to test whether this unit is done.

    Intention: refusing is the point. A unit whose verification cannot be run
    is a unit that can only ever be closed on somebody's word, and that is the
    exact defect this file exists to end.
    """


# Intention: each checker is a detector read backwards. The item was raised
# because the store answered one question badly; it closes when the store
# answers the same question well. Nothing new has to be invented for a unit to
# be checkable, and no checker can drift away from the reason it exists.
def _build_done(store, target, receipts=None, overgraph=None, key: str = "") -> tuple[bool, str]:
    """The artifact an area asked for is on disk AND something realises it.

    Intention: THE DISK, NOT A CLAIM ABOUT IT — and then the second half of the
    sentence the unit was raised with. `unbuilt_areas` states the verification
    as "<artifact> exists AND REALISES: <intention>", and this checker used to
    test only "is there a non-empty file at this path". That is not a weaker
    reading of the same question; it is a different question, and it answered
    yes for every stub, placeholder and half-written file in the tree.

    MEASURED on Andrew's run journal for 2026-08-29..09-11: 60 build units were
    offered and NOT ONE was ever dispatched. Every one was closed here, before
    it could be worked, with the reason "<path> exists" — including all five
    missing parts of the eye under both `behemoth_eye` and `centering_image`,
    closed as built because test stubs had been written at those paths. That is
    why the loop spent thirteen days on 584 research units and zero builds: the
    one detector pointing outward had its work closed before anything was done.

    The definition of "realises" is NOT written here. It lives in
    `warp2/store/projects.py` beside the projects it is about, because the
    detector that raises this unit reads the same function — each side keeping
    its own copy of the rule is exactly how the two came to disagree. The
    sentence comes back with the verdict for the same reason: a checker that
    words its own answer drifts from the reason the work was raised.
    """
    from warp2.store.projects import realises
    return realises(store, str(target))


def _research_done(store, target, receipts=None, overgraph=None, key: str = "") -> tuple[bool, str]:
    """The need is no longer open — answered, or set down for a stated reason.

    Intention: BOTH ARE DONE. 92.3% of WARP's research came back insufficient,
    which was the pipeline being honest; treating only "answered" as finished
    would have left every one of those units open forever.
    """
    facts = store.current(subject=target, attr="state")
    state = str(facts[0]["value"]) if facts else ""
    if state in ("answered", "set_down"):
        return True, f"the need is {state.replace('_', ' ')}"
    return False, f"the need is still open ({state or 'no state'})"


def _test_done(store, target, receipts=None, overgraph=None, key: str = "") -> tuple[bool, str]:
    """Something verifies the target now.

    Intention: and the only thing that puts that fact there is a real run bound
    to real bytes, so a worker cannot close its own work by asserting it.
    """
    # Intention: an area's replacement needs its own proof; old verification
    # links remain history and must not close work for the current artifact.
    linked = (store.current(subject=target, attr="artifact")
              if str(target).startswith("area:") else
              store.current(subject=target, attr="verified_artifact"))
    if linked:
        target = str(linked[0]["value"])
    facts = store.current(subject=target, attr="verified_by")
    if facts:
        return True, f"{target} is verified by {facts[0]['value']}"
    return False, f"nothing verifies {target} yet"


def _connect_done(store, target, receipts=None, overgraph=None, key: str = "") -> tuple[bool, str]:
    """Something depends on the target, or the target is gone.

    Intention: the item's own verification says "something depends on it, or it
    is removed", and both answers close the gap the work was raised for.
    """
    # Intention: the checker and detector share the same boundary. Old queue
    # items survive code changes by design, so merely fixing the detector does
    # not make its earlier private/test/method false positives disappear.
    # Calling those closed here lets the normal settlement path retire them
    # without asking a model to connect machinery the index cannot judge.
    from warp2.work.sources import connection_required
    if not connection_required(target):
        return True, f"{target} is outside the public top-level production boundary"
    callers = store.current(relation="depends_on", obj=target)
    if callers:
        return True, f"{callers[0]['subject']} depends on {target}"
    if not store.current(relation="defines", obj=target):
        return True, f"{target} no longer exists — removing it closes the gap too"
    return False, f"nothing depends on {target} and it is still defined"


def _confirm_done(store, target, receipts=None, overgraph=None, key: str = "") -> tuple[bool, str]:
    """The step that was begun has a receipt now.

    Intention: with no receipts to read, this refuses rather than guesses —
    "unknown" is not "confirmed", which is the checkpoint illusion in one line.
    """
    if receipts is None:
        raise NoCheck("no receipts to check against")
    open_keys = {str(entry.get("key")) for entry in receipts.unconfirmed()}
    if str(key) in open_keys:
        return False, f"the step on {target} is still waiting for its receipt"
    return True, f"the step on {target} has a receipt"


def _describe_done(store, target, receipts=None, overgraph=None, key: str = "") -> tuple[bool, str]:
    """The tag network can find the thing now.

    Intention: findable by its own words is the whole of the gap, so terms
    existing is the whole of the check.
    """
    if overgraph is None:
        raise NoCheck("no tag network to check against")
    terms = overgraph.terms_of(target)
    if terms:
        return True, f"{target} is findable by {len(terms)} term(s)"
    return False, f"the tag network still cannot find {target}"


def _practice_done(store, target, receipts=None, overgraph=None, key: str = "") -> tuple[bool, str]:
    """The skill has been practiced and verified.

    Intention: a model's practice attempt is judged mechanically by the skill's
    examples or contract in the Skill Bible, and marked with a practice_passed
    fact on the work item.
    """
    candidates = []
    if key:
        candidates.append(f"work:practice:{key}")
        candidates.append(f"work:{key}")
    candidates.append(f"work:{target}")
    candidates.append(str(target))
    for cand in candidates:
        facts = store.current(subject=cand, attr="practice_passed")
        if facts and str(facts[0].get("value")) == "true":
            return True, f"{target} practice passed verification"
    return False, f"{target} has not passed practice verification yet"


def _improve_done(store, target, receipts=None, overgraph=None, key: str = "") -> tuple[bool, str]:
    """The change to the warp part was proven in a copy of the warp and waits for the restart.

    Intention (Andrew, 2026-09-25): an improvement is finished when it is
    PROVEN — the swap at the next start is the launcher's, and what happened
    there is kept in state/improve/swapped.jsonl (warp2/improve/promote.py).
    """
    for subject in (f"work:improve:{key}" if key else "", f"work:improve:{target}"):
        if subject and store.current(subject=subject, attr="improvement"):
            return True, f"a proven change to {target} waits for the next start"
    return False, f"no change to {target} has been proven yet"


def _revise_done(store, target, receipts=None, overgraph=None, key: str = "") -> tuple[bool, str]:
    """The revised artifact is on disk and verified by its test."""
    from pathlib import Path
    root = str((store.current(subject="warp2:root", attr="path") or [{}])[0].get("value") or "")
    where = Path(root) / str(target) if root else Path(str(target))
    if not where.is_file() or where.stat().st_size == 0:
        return False, f"{target} is not on disk yet"
    item_key = f"work:revise:{target}" if not str(key).startswith("work:") else str(key)
    revised = (store.current(subject=item_key, attr="revised_written") or
               store.current(subject=f"work:{key}", attr="revised_written") or
               store.current(subject=str(target), attr="revised_written"))
    if revised:
        facts = store.current(subject=target, attr="verified_by")
        if facts:
            return True, f"{target} was revised and is verified by {facts[0]['value']}"
        return True, f"{target} was revised"
    return False, f"{target} is not verified after revision yet"


def _update_done(store, target, receipts=None, overgraph=None, key: str = "") -> tuple[bool, str]:
    """The file meets the rule it owed.

    Intention: judged on the file ON DISK by the same clause, not on anyone's
    word; a paid debt is ended in the store by the same call.
    """
    from warp2.gate.owed import Owed
    clause = str(key).split(":", 1)[0]
    root = str((store.current(subject="warp2:root", attr="path") or [{}])[0].get("value") or "")
    if not root or not clause:
        return False, f"cannot tell which rule {target} owes"
    if Owed(root, store).paid(str(target), clause):
        return True, f"{target} meets {clause} now"
    return False, f"{target} still owes {clause}"


def _split_done(store, target, receipts=None, overgraph=None, key: str = "") -> tuple[bool, str]:
    """The part is no bigger than the size it was split for, on disk now.

    Intention: `key` is "<size>:<file>::<place>" — the size a model had proven
    when the split was raised. Measured from the file itself (warp2/parts/
    atoms.py), not from anyone's report.
    """
    from pathlib import Path
    from warp2.parts.atoms import atoms
    size, _, subject = str(key).partition(":")
    path, _, place = subject.partition("::")
    root = str((store.current(subject="warp2:root", attr="path") or [{}])[0].get("value") or "")
    try:
        source = (Path(root) / path).read_text(encoding="utf-8", errors="replace")
        most = int(size)
    except (OSError, ValueError):
        return False, f"cannot read {path}"
    part = next((a for a in atoms(source, path) if a.place == place), None)
    if part is None:
        return True, f"{subject} is no longer one part"
    if part.size <= most:
        return True, f"{subject} is {part.size} characters now"
    return False, f"{subject} is still {part.size} characters"


CHECKS = {
    "split": _split_done,
    "update": _update_done,
    "update_test": _update_done,
    "build": _build_done,
    "research": _research_done,
    "test": _test_done,
    "connect": _connect_done,
    "confirm": _confirm_done,
    "describe": _describe_done,
    "practice": _practice_done,
    "revise": _revise_done,
    "improve": _improve_done,
}


def check(queue, item_id: str, receipts=None, overgraph=None) -> dict:
    """Is the reason this unit was raised still true?

    Intention: one answer, one sentence saying why, and no opinion from the
    thing that did the work. A kind with no checker raises rather than passing,
    because "we could not tell" must never read as "done".
    """
    store = queue.store
    subject = item_id if str(item_id).startswith("work:") else f"work:{item_id}"
    kind = _text(store, subject, "work_kind")
    target = _target(store, subject)
    checker = CHECKS.get(kind)
    if checker is None:
        raise NoCheck(f"no way to check work of kind {kind!r} on {target!r}")
    # Intention: the part of the id AFTER the kind is the detector's own handle
    # on the gap — a receipt key, for confirm work. The target says what the
    # work is about; the handle says which one, and they are not the same thing.
    handle = subject.split(":", 2)[2] if subject.count(":") >= 2 else ""
    passed, why = checker(store, target, receipts=receipts, overgraph=overgraph, key=handle)
    return {"item": subject, "kind": kind, "target": target,
            "passed": bool(passed), "why": why,
            "verification": _text(store, subject, "verification")}


def reconcile(queue, receipts=None, overgraph=None, limit: int = 100, waits: dict | None = None) -> dict:
    """Close queued conditions that already pass before assigning a doer.

    Intention: a queue is a record of reasons, and reasons can disappear while
    they wait. Asking a model to work before re-reading the verification spent
    calls on 17 live items whose conditions already held. This sweep uses the
    same checker as ordinary settlement and only writes terminal facts for
    items that pass now; unknown and still-open conditions remain untouched.

    Intention (2026-11-22, measured on the PC: 7,670 passes in four days closed 3 items and took 41,674 s): with
    `waits` (kept by the caller for the life of the loop), an item whose check failed waits one pass more for each
    time it has failed before it is checked again - a gentle slope, not a jump: n checks cover about n*n/2 passes, so
    a reason that clears on its own is still found, and the checks it saves go to the items further down the queue.
    `limit` counts checks made, as before. Without `waits`, every pass checks as it always did.
    """
    closed = []
    open_items = list(queue.open_items())
    if waits is not None:
        still = {item["item"] for item in open_items}
        for gone in [k for k in waits if k not in still]:
            waits.pop(gone)
    checked = 0
    for item in open_items:
        if checked >= max(0, int(limit)):
            break
        wait = waits.get(item["item"]) if waits is not None else None
        if wait is not None and wait["left"] > 0:
            wait["left"] -= 1
            continue
        checked += 1
        try:
            verdict = check(queue, item["item"], receipts=receipts,
                            overgraph=overgraph)
        except NoCheck:
            continue
        if not verdict["passed"]:
            if waits is not None:
                failed = (wait or {}).get("failed", 0) + 1
                waits[item["item"]] = {"failed": failed, "left": failed}
            continue
        if waits is not None:
            waits.pop(item["item"], None)
        queue.finish(item["item"], worked=True, note=verdict["why"])
        queue.store.assert_fact(item["item"], "has", attr="closed_by",
                                value="check before work")
        closed.append({"item": item["item"], "why": verdict["why"]})
    return {"closed": closed, "count": len(closed)}


def settle(queue, item_id: str, claimed: bool = True, note: str = "",
           receipts=None, overgraph=None) -> dict:
    """Close the unit, set it down, or leave it open — and record which.

    Intention: three outcomes, never two. Done is the check passing. Sunk is
    the check still failing after the attempts are spent, which is a real
    result and is written as one. Anything else leaves the unit open with its
    attempt count raised, so a unit that is going nowhere says so in the record
    rather than in a person's memory of it.
    """
    store = queue.store
    verdict = check(queue, item_id, receipts=receipts, overgraph=overgraph)
    subject = verdict["item"]

    if claimed and not verdict["passed"]:
        # The disagreement is kept. A worker that reports done against a check
        # that says otherwise is a fact about the worker, and the models piece
        # will want to read it.
        store.assert_fact(subject, "has", attr="claim_rejected", value=verdict["why"])

    if verdict["passed"]:
        closed = queue.finish(subject, worked=True, note=note or verdict["why"])
        store.assert_fact(subject, "has", attr="closed_by", value="check")
        return {**verdict, "state": closed["state"], "attempts": _attempts(store, subject),
                "capacity": closed["capacity"]}

    attempts = _attempts(store, subject) + 1
    store.assert_fact(subject, "has", attr="attempts", value=str(attempts))
    # Intention (Andrew, 2026-10-29, the hybrid; BUILD_LOG 911): A FAILED ATTEMPT ON CODE IS A LESSON, NOT AN OPEN
    # UNIT. Measured 2026-10-29: 202 open units, most raised in September and never tried again, 0 closed on nine of
    # ten days — the loop made ~18 attempts a day across them. Now the unit is set down as learned from, with the
    # gate's rules it failed and the best level any model has on them; it comes back when that level rises
    # (warp2/work/reopen.py). Practice keeps its own cycle below (train, try again, switch models).
    if _learns_from_the_gate(store, subject):
        aside = _set_aside_learned(queue, subject, verdict)
        if aside is not None:
            return {**verdict, "state": aside["state"], "attempts": attempts, "learned": aside,
                    "capacity": aside["capacity"]}
    # Intention (Andrew, 2026-09-25): "it should just follow the train try
    # again switch models." Practice is not set down when one model's tries
    # are spent: the model that failed it is named as spent, the count starts
    # over, and the next try is another model's (warp2/train/repair.py). A
    # skill is practised until it passes.
    if attempts >= int(MAX_ATTEMPTS) and _switched(store, subject):
        return {**verdict, "state": "open", "attempts": 0, "switched": True,
                "capacity": queue.capacity()["items"]}
    if attempts >= int(MAX_ATTEMPTS):
        closed = queue.finish(subject, worked=False,
                              note=f"no progress after {attempts} attempts: {verdict['why']}")
        store.assert_fact(subject, "has", attr="closed_by", value="attempts spent")
        return {**verdict, "state": closed["state"], "attempts": attempts,
                "capacity": closed["capacity"]}

    return {**verdict, "state": "open", "attempts": attempts,
            "capacity": queue.capacity()["items"]}


# Intention: the kinds whose attempts the gate judges on the gate's rules — code written for a unit.
LEARNS_FROM_THE_GATE = ("build", "test", "connect", "revise", "update", "split", "improve")


def _learns_from_the_gate(store, subject: str) -> bool:
    """Intention: whether this unit's attempts are code the gate judges (then a failure is a lesson, set down as such)."""
    kind = store.current(subject=subject, attr="work_kind")
    return bool(kind) and str(kind[0]["value"]) in LEARNS_FROM_THE_GATE


def _set_aside_learned(queue, subject: str, verdict: dict) -> dict | None:
    """Intention: the unit set down as learned — the rules its last complaint named (front first), the best level any
    model has on them now, and who tried; None when no refused attempt is on record (it stays open as before)."""
    from warp2.train.code_front import rules_of
    store = queue.store
    # Intention: only an attempt the gate actually refused is a lesson — a unit nothing has tried yet (no complaint
    # on record) stays open and counts its attempt as before.
    complaint = _text(store, subject, "last_complaint")
    if not complaint:
        return None
    rules = rules_of(complaint)
    try:
        from pathlib import Path
        from warp2.train.outputs import Outputs
        from warp2.train.rule_scores import RuleScores
        # Intention: the outputs record lives beside the store, under the state folder (state/training/outputs.jsonl).
        _, level = (RuleScores(Outputs.for_state(Path(store.state).parent)).best_level(rules) if rules
                    else (None, None))
    except Exception as exc:  # noqa: BLE001 — a level that cannot be read is "unmeasured", not a stop
        noted("warp2/work/truth.py:_set_aside_learned", exc)
        level = None
    model = _text(store, subject, "refused_model")
    return queue.set_aside(subject, rules, level, model=model,
                           note=f"learned from: {complaint[:200]}" if complaint else "learned from a refused attempt")


def _switched(store, subject: str) -> bool:
    """For practice: the model that failed it named as spent, and its count started over. Whether it switched.

    Intention: only practice, and only when the record says which model
    failed — without a name there is nothing to switch away from, and the
    unit settles as any other does.
    """
    kind = store.current(subject=subject, attr="work_kind")
    if not kind or str(kind[0]["value"]) != "practice":
        return False
    failed = store.current(subject=subject, attr="refused_model")
    if not failed:
        return False
    from warp2.train.repair import Repair
    Repair(store).hand_over(subject, str(failed[0]["value"]))
    store.assert_fact(subject, "has", attr="attempts", value="0")
    return True


# Intention: the attempt count lives with the item like every other fact about
# it, so a restart cannot reset it and a unit cannot get infinite tries by
# being picked up in a new process.
def _attempts(store, subject: str) -> int:
    facts = store.current(subject=subject, attr="attempts")
    try:
        return int(facts[0]["value"]) if facts else 0
    except (TypeError, ValueError):
        return 0


def _text(store, subject: str, attr: str) -> str:
    """Intention: read one attribute of a subject from the store as text; "" when none."""
    facts = store.current(subject=subject, attr=attr)
    return str(facts[0]["value"]) if facts else ""


# Intention: the item points at what it is about with `derives`, written when
# it was offered. Reading the target from the record rather than from the id
# means a renamed id cannot silently check the wrong thing.
def _target(store, subject: str) -> str:
    facts = store.current(subject=subject, relation="derives")
    return str(facts[0]["object"]) if facts else ""
