# WARP3/warp2/research/weak_spots.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/research/weak_spots.py
#  Used by   : warp2/research/wonder.py (frontier_wonder — asked first),
#              warp2/work/sources.py (unanswered_needs — the lift on a weak
#              spot's research), warp2/work/research_lift.py (rerank keeps it).
#  Uses      : warp2/gate/checks.py (every Clause and the line it asks for),
#              warp2/gate/scoreboard.py (fired / passed counts, read from the
#              store), warp2/capability/notes.py (TaskNotes — how the Eye did
#              at each task it tried).
#  Description:
#    The eighth reason to look something up: what the warp is bad at. Two
#    places say so — the gate's rules that refuse work most often, and the
#    tasks the Eye tried and could not do. Each becomes a question, with a
#    weakness from 0 to 1 (how often that rule refuses; how far the Eye is
#    from getting it right). The weaker the spot, the higher its research is
#    ranked, so the worst gaps are read about first.
#    2026-10-23: a third place — the decision points (state/decisions/) that
#    have not graduated. Each is read from its own ledger: what the model
#    said when asked, before it learned the outcome, against what the rule
#    said, by Brier score. Weakness is the model's share of the two errors
#    (a half when they are equal; near 1 when the rule is much closer),
#    drawn toward 1 while the record is thin (n/(n+1)); a
#    point with no rule to be measured against can never graduate, so it is
#    fully weak. These flow on to self-improvement (make/self_improve.py)
#    like the other two, so a point that is not earning its place becomes a
#    project through the make cycle.
#  User intention (Andrew):
#    2026-09-24: research "should be trying to add capability"; the system
#    should "look for anything a model has been trained to do and try to get
#    the eye to do it and take notes on how it does."
#    2026-10-16: "the self-improvement of the system itself should be the
#    thing that improves those systems" (the decision points).
# ============================================================================
from __future__ import annotations

# Intention: the attribute a need carries its weakness under, so the rank
# can read it back without asking where the question came from.
WEAKNESS = "weakness"

# Intention: the seed every weak-spot need is raised with, so the record
# says why it was asked.
SEED = "weak spot"


def _clauses() -> dict:
    """Intention: every gate rule by name, with the line it asks the work for."""
    from warp2.gate import checks
    from warp2.gate.clause import Clause
    return {one.name: one.intention for one in vars(checks).values() if isinstance(one, Clause)}


def _number(store, subject: str, attr: str) -> float:
    """Intention: one counter, read as a number; a missing or torn one is none."""
    facts = store.current(subject=subject, attr=attr)
    try:
        return float(facts[0]["value"]) if facts else 0.0
    except (TypeError, ValueError):
        return 0.0


def boost(store, need: str) -> float:
    """How much a need's research is lifted: 1 + its weakness (1 when it has none).

    Intention: smooth — a rule that refuses half the time lifts its question
    by half, not into a separate class.
    """
    if store is None or not need:
        return 1.0
    return 1.0 + max(0.0, min(1.0, _number(store, need, WEAKNESS)))


class WeakSpots:
    """What the warp is bad at, as questions, worst first."""

    def __init__(self, store, state_dir=None) -> None:
        """Intention: keep the store the weak spots are read from and the state folder, if any."""
        self.store = store
        self.state_dir = state_dir

    def refusals(self) -> list:
        """The gate rules that have refused work, weakness = share of times they refused.

        Intention: a rule that refuses often is a thing the models do not know
        how to do; reading about how people do it gives the next build that
        knowledge in its context.
        """
        out = []
        for name, line in _clauses().items():
            fired = _number(self.store, f"clause:{name}", "fired")
            if fired <= 0:
                continue
            passed = _number(self.store, f"clause:{name}", "passed")
            out.append({"about": f"clause:{name}",
                        "question": f"how do experienced programmers {line} in python code",
                        "weakness": fired / (fired + passed),
                        "why": f"the gate rule {name} refused {int(fired)} times"})
        return out

    def capability(self) -> list:
        """The tasks the Eye tried, weakness = how far it is from right beyond guessing.

        Intention: a task it could not even try ("not yet") is fully weak;
        one it does well is barely weak at all.
        """
        if self.state_dir is None:
            return []
        from warp2.capability.notes import TaskNotes
        notes = TaskNotes(self.state_dir)
        out = []
        for task in dict.fromkeys(str(row.get("task") or "") for row in notes.rows()):
            if not task:
                continue
            said = notes.summary(task)
            best = said.get("best_over_guessing")
            weakness = 1.0 if best is None else 1.0 - max(0.0, min(1.0, float(best)))
            if weakness <= 0:
                continue
            name = " ".join(task.replace("-", " ").replace("_", " ").split())
            out.append({"about": f"task:{task}",
                        "question": f"what methods let a small model learn {name} well from few examples",
                        "weakness": weakness,
                        "why": f"the Eye tried {name}: {said.get('last_said') or 'below guessing'}"})
        return out

    def decisions(self) -> list:
        """The decision points that have not graduated, weakness = the model's share of the error.

        Intention: a decision point exists to replace a hand-written rule with
        a learned one; one that is not beating its rule is a thing the warp
        cannot yet do for itself. Read from what was recorded when each
        decision was asked — the model's answer before it saw the outcome —
        so the reading is held-out and needs no model loaded. A graduated
        point is not weak and is left out.
        """
        if self.state_dir is None:
            return []
        from pathlib import Path
        from warp2.decide.ledger import DecisionLedger
        home = Path(self.state_dir) / "decisions"
        out = []
        for point in (sorted(p.stem for p in home.glob("*.jsonl")) if home.is_dir() else []):
            spot = _decision_spot(point, DecisionLedger(self.state_dir, point).history())
            if spot is not None:
                out.append(spot)
        return out

    def questions(self) -> list:
        """Intention: all three kinds together, weakest first; ties keep the rules first."""
        found = self.refusals() + self.capability() + self.decisions()
        return sorted(found, key=lambda one: -one["weakness"])


def _decision_spot(point: str, settled: list) -> dict | None:
    """One decision point's weak spot from its settled rows, or None when it has graduated or never decided.

    Intention: the same Standing the live decider keeps, fed with what the
    model said at the time it was asked (calibrated), so this agrees with the
    record rather than with a re-run.
    """
    from warp2.decide.standing import Standing
    if not settled:
        return None
    name = " ".join(point.replace("_", " ").split())
    standing = Standing()
    for row in settled:
        rule = row.get("rule") or {}
        said = ((row.get("model") or {}).get("calibrated")) or {}
        outcome = row.get("outcome")
        if not rule or not said or outcome is None:
            continue
        try:
            standing.add(float(said.get(outcome, 0.0)), float(rule.get(outcome, 0.0)), True)
        except (TypeError, ValueError):
            continue
    question = f"how can a small learned model decide {name} better than a hand-written rule"
    if standing.n == 0:
        return {"about": f"decision:{point}", "question": question, "weakness": 1.0,
                "why": f"the decision point {point} has {len(settled)} settled decisions but no rule "
                       f"to be measured against, so it can never graduate"}
    if standing.graduated():
        return None
    total = standing.model_brier + standing.rule_brier
    share = 0.5 if total <= 0 else standing.model_brier / total
    # Intention: a thin record counts for little either way (n/(n+1), as in
    # make/training_needs.py), so a point barely tried still reads as weak.
    weakness = (standing.n * share + 1.0) / (standing.n + 1.0)
    return {"about": f"decision:{point}", "question": question, "weakness": weakness,
            "why": f"the decision point {point} has not graduated: over {standing.n} decisions its "
                   f"error was {standing.model_brier / standing.n:.3f} against the rule's "
                   f"{standing.rule_brier / standing.n:.3f}"}
