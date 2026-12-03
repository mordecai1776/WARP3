# WARP3/warp2/control/overdue.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/control/overdue.py
#  Used by   : warp2/control/status.py (status.json's workload),
#              warp2/control/supervisor.py (supervision.json).
#  Uses      : warp2/record/deadline.py (Deadlines.budget — a verb's usual cost
#              plus its spread), warp2/work/lanes.py (WEB_STEPS),
#              state/work/side_turns.json (when each side step last started),
#              state/journals/continuous.jsonl (when the runner last wrote),
#              state/lanes/continuous.now.json (the runner's own word on its step,
#              read with warp2/record/kept_file.py read_kept),
#              warp2/control/turn_given.py (the turn the side step was given).
#  Description:
#    Whether the card lane's step in flight has run far past its usual time.
#    The runner's beat comes from a side thread, so a runner stuck inside one
#    step still beats and was called "healthy". The step in flight is the side
#    step that started after the journal's last line; its usual time is its
#    own measured budget (mean plus spread), never a number set here. Read
#    only; it changes nothing and restarts nothing.
#    THE MAIN LANE TOO (BUILD_LOG 1961). When no side step started after the
#    journal's last line, the step in flight is the main lane's next verb: the
#    verb that has most often come right after the journal's last verb (more
#    than half the times, read from the journal's own tail - never a list set
#    here). Measured 2026-11-18: do_work ran 6720 s against a usual 3548 s
#    while status said "healthy", because only side steps were timed.
#    AN UNMEASURED SIDE STEP (BUILD_LOG 2517) is timed by the turn the lane gave
#    it plus the wait allowed any unmeasured step.
#  User intention (Andrew, 2026-10-31: "I want you to fix everything that is
#    wrong"). Measured that night: train_chat ran two hours against a usual
#    twenty minutes while status said "healthy".
# ============================================================================
"""Is the step in flight far past its usual time."""
from __future__ import annotations

import json
import time
from pathlib import Path

# Intention: how much of the journal's end is read to learn which verb follows which (enough for hundreds of turns).
TAIL_BYTES = 4 * 1024 * 1024


def _tail_verbs(journal: Path) -> list:
    """Intention: the verbs of the journal's last lines, in order (a half line at the cut is skipped)."""
    with journal.open("rb") as handle:
        size = handle.seek(0, 2)
        handle.seek(max(0, size - TAIL_BYTES))
        raw = handle.read()
    verbs = []
    for line in raw.splitlines()[1 if size > TAIL_BYTES else 0:]:
        try:
            verb = json.loads(line).get("verb")
        except (ValueError, AttributeError):
            continue
        if verb:
            verbs.append(str(verb))
    return verbs


def next_main_verb(journal) -> str | None:
    """Intention (BUILD_LOG 1961): the main lane's verb now running - the verb that came right after the journal's
    last verb more than half of the times it was seen there; None when the journal shows no such habit."""
    try:
        verbs = _tail_verbs(Path(journal))
    except OSError:  # fault: ok - an unreadable journal shows no habit; None is this answer's own "no guess" (BUILD_LOG 1968)
        return None
    if len(verbs) < 2:
        return None
    last, after = verbs[-1], {}
    for here, then in zip(verbs, verbs[1:]):
        if here == last:
            after[then] = after.get(then, 0) + 1
    if not after:
        return None
    best = max(after, key=after.get)
    return best if after[best] * 2 > sum(after.values()) else None


def _doing_now(state, wrote: float):
    """Intention (2026-11-22): (verb, since) from the runner's own now-file, when it names a step begun since the
    journal's last line; None otherwise."""
    from warp2.record.kept_file import read_kept
    said = read_kept(Path(state) / "lanes" / "continuous.now.json", None)
    if not isinstance(said, dict) or not said or not said.get("doing") or float(said.get("since") or 0.0) < wrote:
        return None
    return str(said["doing"]), float(said["since"])


def step_in_flight(state, now: float | None = None) -> dict:
    """Intention: the card lane's step in flight — verb (None when it is not a side step), since, running seconds,
    its usual seconds and whether it is past them ("overdue"); {} when the journal cannot be read."""
    state = Path(state)
    now = time.time() if now is None else float(now)
    journal = state / "journals" / "continuous.jsonl"
    try:
        wrote = journal.stat().st_mtime
    except OSError:
        return {}
    verb, since = None, wrote
    try:
        from warp2.work.lanes import WEB_STEPS
        book = json.loads((state / "work" / "side_turns.json").read_text(encoding="utf-8"))
        mine = {str(k): float(v) for k, v in (book or {}).items()
                if isinstance(v, (int, float)) and not str(k).startswith("phase:") and str(k) not in WEB_STEPS}
        if mine:
            latest = max(mine, key=mine.get)
            if mine[latest] >= wrote:
                verb, since = latest, mine[latest]
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    lane = "side"
    if verb is None:
        # Intention (2026-11-22, Andrew: "it says something is wrong again"): the runner says itself what it is
        # doing (state/lanes/continuous.now.json). A step that is neither a side step in the book nor the main lane's
        # next verb - wire_the_kg runs as the "wiring" phase - was named as the next main verb instead
        # ("take_what_was_asked_for" 13 times its usual, while wire_the_kg was 6 minutes into its usual 19).
        doing = _doing_now(state, wrote)
        if doing is not None:
            # Intention (BUILD_LOG 2192): the runner's own step (do_work, wire_the_kg) runs in the main lane, not a side one.
            (verb, since), lane = doing, "main"
    if verb is None:
        # Intention (BUILD_LOG 1961): no side step since the last line - the main lane's own step is running.
        verb, lane = next_main_verb(journal), "main"
    out = {"verb": verb, "since": round(since, 3), "running_seconds": round(max(0.0, now - since), 1), "lane": lane}
    if verb is None:
        return out
    try:
        from warp2.record.deadline import Deadlines
        budget = Deadlines(state / "deadlines.json").budget(verb)
    except Exception:  # noqa: BLE001 — no reading is no verdict
        return out
    out["usual_seconds"] = round(float(budget["seconds"]), 1)
    out["basis"] = budget.get("basis")
    out["overdue"] = bool(budget.get("basis") == "measured" and out["running_seconds"] > float(budget["seconds"]))
    if budget.get("basis") != "measured" and lane == "side":
        # Intention (BUILD_LOG 2517): A SIDE STEP WITH NO MEASURED USUAL IS TIMED BY THE TURN IT WAS GIVEN. It is past
        # due once it has run its whole turn and then the wait the warp allows any unmeasured step on top - both
        # numbers the warp already has, none set here. write_notes_on_the_sources, on its first turn, ran 4,220 s
        # while status said "healthy".
        from warp2.control.turn_given import turn_given
        given = turn_given(state)
        if given.get("verb") == verb and given.get("since", 0.0) >= since - 5.0 and given.get("turn_seconds", 0.0) > 0:
            allowed = float(given["turn_seconds"]) + float(budget["seconds"])
            out["turn_seconds"] = round(float(given["turn_seconds"]), 1)
            out["usual_seconds"] = round(allowed, 1)
            out["basis"] = "unmeasured, timed by its turn"
            out["overdue"] = bool(out["running_seconds"] > allowed)
    if out["overdue"]:
        out["times_usual"] = round(out["running_seconds"] / max(float(budget["seconds"]), 1e-9), 2)
    return out
