# WARP2/warp2/progress/verdict.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/progress/verdict.py
#  Used by   : warp2/progress/gather.py, warp2/app/pages/improving.py.
#  Uses      : nothing — it reads the readings gather.py made.
#  Description:
#    The answer to "is it improving?" in plain words, from four signs read
#    from the record: training rounds (promoted, or getting closer), graded
#    answers (the daily pass share's heat), side steps (how many show
#    measured progress) and decision points (whether an action model is
#    right more often than its rule). Each sign says its own tone; the
#    answer is "Yes", "Starting to", or "Not yet". A sign with nothing behind
#    it says so — it is never counted as good.
#  User intention (Andrew, 2026-10-16): "I want to know if the entire system's
#    improving as a whole. Like, is there any indication that we're on that
#    route?" Muse, 2026-10-16: zero graduations is the loudest signal — said
#    first, not hidden.
# ============================================================================
from __future__ import annotations

GOOD, WARN, BAD, QUIET = "good", "warn", "bad", "quiet"
# Intention: how firm a heat must be to be called rising or falling; below it, "flat".
FIRM = 0.3
# Intention: the fewest settled cases before a decision point's rule-against-model reading means anything.
ENOUGH_CASES = 20


def _sign(name: str, tone: str, says: str) -> dict:
    """Intention: one sign: what it is about, its tone, and what it says."""
    return {"name": name, "tone": tone, "says": says}


def training_sign(training: dict) -> dict:
    """Intention: judge training by temperature delta and slope ('is it better than it previously was?', muse-83)."""
    total = int(training.get("total") or 0)
    promoted = int(training.get("promoted") or 0)
    improved = int(training.get("improved") or 0)
    score = training.get("score")
    prev = training.get("previous_score")
    delta = training.get("delta")
    slope = training.get("slope") if training.get("slope") is not None else training.get("margin_heat")
    if total == 0:
        return _sign("Training", QUIET, "No training round has finished yet.")
    detail = ""
    if type(score) in (int, float) and type(prev) in (int, float) and type(delta) in (int, float):
        detail = f" (temperature {score:.1%} vs previous {prev:.1%}, delta {delta:+.1%})"
    if (type(delta) in (int, float) and delta > 0.0) or improved > 0 or promoted > 0:
        return _sign("Training", GOOD, f"Improving over previous baseline{detail}.")
    if slope is not None and slope > FIRM:
        return _sign("Training", WARN, f"Temperature slope is rising across recent rounds{detail}.")
    return _sign("Training", BAD, f"No positive temperature delta over previous baseline yet{detail}.")


def graded_sign(graded: dict) -> dict:
    """Intention: the daily pass share's heat — rising, falling or flat; too few days says so."""
    days, heat = graded.get("days") or [], graded.get("pass_heat")
    if heat is None:
        return _sign("Graded answers", QUIET, "Too few days of graded answers to see a direction.")
    last = days[-1] if days else {}
    share = f" (last day {last.get('passed_share', 0):.0%} of {last.get('n', 0)})" if last else ""
    if heat > FIRM:
        return _sign("Graded answers", GOOD, f"Passing more over the last days{share}.")
    if heat < -FIRM:
        return _sign("Graded answers", BAD, f"Passing less over the last days{share}.")
    return _sign("Graded answers", QUIET, f"No clear direction{share}.")


def steps_sign(steps: dict) -> dict:
    """Intention: how many side steps show measured progress above nothing."""
    rows = steps.get("steps") or []
    measured = [s for s in rows if s.get("measured")]
    if not measured:
        return _sign("Side steps", QUIET, "No side step has measured progress yet.")
    moving = [s for s in measured if (s.get("progress") or 0.0) > 0.0]
    tone = GOOD if moving else WARN
    names = ", ".join(s["step"] for s in moving[:3])
    return _sign("Side steps", tone, f"{len(moving)} of {len(measured)} measured steps show progress"
                 + (f" ({names})." if names else "."))


def decisions_sign(decisions: dict) -> dict:
    """Intention: whether any action model is right more often than the rule it shadows."""
    points = [p for p in decisions.get("points") or []
              if (p.get("scored") or 0) >= ENOUGH_CASES and p.get("model_right") is not None
              and p.get("rule_right") is not None]
    if not points:
        return _sign("Action models", QUIET, "No decision point has enough settled cases yet.")
    ahead = [p for p in points if p["model_right"] > p["rule_right"]]
    if ahead:
        return _sign("Action models", GOOD, f"{len(ahead)} of {len(points)} beat their rule "
                     f"({ahead[0]['point']}: {ahead[0]['model_right']:.0%} vs {ahead[0]['rule_right']:.0%}).")
    best = max(points, key=lambda p: p["model_right"] - p["rule_right"])
    return _sign("Action models", WARN, f"None beats its rule yet ({best['point']}: model "
                 f"{best['model_right']:.0%} vs rule {best['rule_right']:.0%}).")


def verdict(reading: dict) -> dict:
    """The plain answer and its signs.

    Intention: "Yes" only when training promotes AND something else is good;
    "Starting to" when any sign is good or warming; otherwise "Not yet".
    """
    signs = [training_sign(reading.get("training") or {}), graded_sign(reading.get("graded") or {}),
             steps_sign(reading.get("steps") or {}), decisions_sign(reading.get("decisions") or {})]
    tones = [s["tone"] for s in signs]
    if signs[0]["tone"] == GOOD and tones[1:].count(GOOD) >= 1:
        answer, tone = "Yes", GOOD
    elif GOOD in tones or WARN in tones:
        answer, tone = "Starting to", WARN
    else:
        answer, tone = "Not yet", BAD
    return {"answer": answer, "tone": tone, "signs": signs}
