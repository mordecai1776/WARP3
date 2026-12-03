# WARP3/warp2/train/proving.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/proving.py
#  Used by   : warp2/run.py (`skills`), warp2/train/practice.py, the loop when
#              it wants to know what a worker is allowed to be given.
#  Uses      : warp2/train/bible.py, warp2/store/store.py, warp2/settings.py,
#              warp2/util.py.
#  Description:
#    A learner's standing at a skill, and a skill's own standing, kept as facts
#    in the store rather than in a file beside it.
#  User intention (Andrew):
#    "Curriculum = ability scale from 0." A model repeats a task until it is
#    mastered, and what it is allowed to do next is decided by that and by
#    nothing else.
# ============================================================================
"""The old curriculum's standing half, moved off disk and into the record.

WHERE THE NUMBERS COME FROM. Every threshold here is the one the old tree ran
on, in `warp/models/curriculum.py`: three passes to probation, five to proven,
ten to trusted, a score that rises 0.05 a pass, falls 0.15 a failure and 0.4 a
bad one, and decays 0.02 a day. They are not re-derived, because changing a bar
and a record at the same time makes the record unreadable.

WHAT CHANGED IS WHERE IT LIVES. The old standing was `state/models/proofs.json`
— one file, rewritten whole, guarded by a mutex, holding nineteen rows on
2026-08-20. A subject in the store is temporal, so "when did this model stop
being able to do this" is a question the record answers instead of something a
person remembers. It also means the standing is in the same graph as the work
that earned it, which is the whole reason WARP3 has one lane.

ONE WRITER. Everything under `skill:` and `proof:` is written here and nowhere
else, so a count can never be moved two different ways by two callers.
"""
from __future__ import annotations

from datetime import datetime, timezone

from warp2.settings import fraction, number
from warp2.train import bible
from warp2.util import now_iso

# The subject prefixes. A learner's standing is about the PAIR, so the pair is
# the subject; the skill's own standing is about the skill.
SKILL = "skill:"
PROOF = "proof:"

UNPROVEN, PROBATION, PROVEN, TRUSTED = (
    "UNPROVEN", "PROBATION", "PROVEN", "TRUSTED")

# The three ceilings, from the old tree unchanged.
UNPROVEN_UNDER = fraction("WARP3_UNPROVEN_UNDER", 0.3, minimum=0.0)
PROBATION_UNDER = fraction("WARP3_PROBATION_UNDER", 0.6, minimum=0.0)
PROVEN_UNDER = fraction("WARP3_PROVEN_UNDER", 0.85, minimum=0.0)

PASSES_TO_PROBATION = number("WARP3_PASSES_TO_PROBATION", 3, minimum=1)
PASSES_TO_PROVEN = number("WARP3_PASSES_TO_PROVEN", 5, minimum=1)
PASSES_TO_TRUSTED = number("WARP3_PASSES_TO_TRUSTED", 10, minimum=1)

PASS_REWARD = fraction("WARP3_PASS_REWARD", 0.05, minimum=0.0)
FAILURE_COST = fraction("WARP3_FAILURE_COST", 0.15, minimum=0.0)
BAD_FAILURE_COST = fraction("WARP3_BAD_FAILURE_COST", 0.4, minimum=0.0)
DECAY_PER_DAY = fraction("WARP3_SKILL_DECAY_PER_DAY", 0.02, minimum=0.0)

# Intention: a skill nothing has ever failed is not a skill, it is a line in a
# curriculum doing no work — the gate's own `inert` finding, said about skills.
QUIET_BEFORE_DOUBT = number("WARP3_SKILL_QUIET_BEFORE_DOUBT", 20, minimum=1)


def level_of(score: float) -> str:
    """The name for a score. One place, so two readings cannot disagree."""
    if score < float(UNPROVEN_UNDER):
        return UNPROVEN
    if score < float(PROBATION_UNDER):
        return PROBATION
    if score < float(PROVEN_UNDER):
        return PROVEN
    return TRUSTED


def review_rate(score: float) -> float:
    """How much of the work at this standing still has to be checked.

    Intention: UNPROVEN and PROBATION are both "all of it". They are different
    facts about progress, not different amounts of trust, and quietly reviewing
    half of a probationary model's output is how unproven work reaches a
    project.
    """
    if score < float(PROBATION_UNDER):
        return 1.0
    if score < float(PROVEN_UNDER):
        return 0.2
    return 0.0


# Intention: a missing or unreadable time is treated as long ago, so decay
# never quietly preserves a score whose age cannot be established.
def _days_since(when: str) -> float:
    if not when:
        return 999.0
    try:
        then = datetime.fromisoformat(str(when).replace("Z", "+00:00"))
    except ValueError:
        return 999.0
    if then.tzinfo is None:
        then = then.replace(tzinfo=timezone.utc)
    return max(0.0, (datetime.now(timezone.utc) - then).total_seconds() / 86400.0)


class Proving:
    """What a learner has shown at a skill, and what the skill has shown back."""

    def __init__(self, store) -> None:
        """Intention: keep the store and load the skills it describes into the bible before any standing is read."""
        self.store = store
        bible.load_skills_from_store(store)

    # -- reading -------------------------------------------------------------

    def _subject(self, learner: str, skill: str) -> str:
        """Intention: the store subject for one learner at one skill."""
        # Intention: the pair is the subject, and the separator is one that
        # cannot occur in either half, so a subject can always be read back
        # into the two names that made it.
        return f"{PROOF}{learner}/{skill}"

    def _value(self, subject: str, attr: str, fallback: str = "") -> str:
        """Intention: read the current value of one fact as text, or the fallback when there is none."""
        facts = self.store.current(subject=subject, attr=attr)
        return str(facts[0]["value"]) if facts else fallback

    def _count(self, subject: str, attr: str) -> int:
        """Intention: read a counter fact as a whole number; anything that is not a number reads as 0."""
        try:
            return int(self._value(subject, attr, "0") or 0)
        except ValueError:
            return 0

    def standing(self, learner: str, skill: str) -> dict:
        """Everything known about one learner at one skill, decay included.

        Intention: THE DECAY IS APPLIED WHEN READ, NEVER WRITTEN ON A TIMER.
        A score that falls because a clock ticked would need something running
        outside the pathway to write it, and nothing runs outside the pathway.
        Reading it is the same answer without the daemon.
        """
        subject = self._subject(learner, skill)
        raw = self._value(subject, "score", "0")
        try:
            score = float(raw or 0.0)
        except ValueError:
            score = 0.0
        last = self._value(subject, "last_tested")
        rested = _days_since(last) if last else 0.0
        # Intention: WHOLE DAYS, AND THE REASON IS A DEFECT THE SUITE CAUGHT.
        # Decaying by the fraction of a day meant the score read back a
        # microsecond after it was written was already lower than the score
        # written — a learner recorded at PROVEN read as PROBATION on the very
        # next line. A rate of "per day" decays once a day has passed.
        faded = (max(0.0, score - float(DECAY_PER_DAY) * float(int(rested)))
                 if last else score)
        return {
            "learner": learner, "skill": skill, "subject": subject,
            "score": round(faded, 4), "recorded_score": round(score, 4),
            "level": level_of(faded),
            "in_a_row": self._count(subject, "passes_in_a_row"),
            "failures_in_a_row": self._count(subject, "failures_in_a_row"),
            "attempts": self._count(subject, "attempts"),
            "passes": self._count(subject, "passes"),
            "last_tested": last, "last_pass": self._value(subject, "last_pass"),
            "last_fail": self._value(subject, "last_fail"),
            "described": bible.named(skill) is not None,
            "review_rate": review_rate(faded),
            "days_rested": round(rested, 2),
        }

    def can_work(self, learner: str, skill: str) -> bool:
        """May this learner be given real work of this kind, unsupervised?

        Intention: PROVEN, and described. A learner at PROVEN on a name the
        bible does not describe has been measured against nothing — that is
        the old `patch` and `breakdown` case, and it must not read as ability.
        """
        standing = self.standing(learner, skill)
        return bool(standing["described"]
                    and standing["level"] in (PROVEN, TRUSTED)
                    and standing["in_a_row"] >= int(PASSES_TO_PROVEN))

    def proven(self, learner: str) -> tuple:
        """Every skill this learner may work on now, settled order."""
        return tuple(skill.name for skill in bible.every()
                     if self.can_work(learner, skill.name))

    def next_to_practise(self, learner: str) -> str:
        """The skill to practise now: least attempted among those open.

        Intention: least attempted, not lowest scored. Lowest scored keeps
        sending a learner back to the one thing it cannot do while three
        skills it has never seen sit untouched — measured in the old tree,
        where `breakdown` took 39 consecutive attempts and nothing else moved.
        """
        open_now = bible.open_to(self.proven(learner))
        if not open_now:
            return ""
        return min(open_now, key=lambda skill: (
            self.standing(learner, skill.name)["attempts"], skill.name)).name

    # -- writing -------------------------------------------------------------

    def record(self, learner: str, skill: str, passed: bool,
               badly: bool = False, said: str = "") -> dict:
        """Fold one judged attempt into the standing of the learner and skill.

        Intention: BOTH SIDES, the same as the gate's scoreboard. The attempt
        says something about the learner AND something about the skill, and a
        curriculum that records only the first cannot tell an unlearnable
        skill from a learner that will not learn.
        """
        subject = self._subject(learner, skill)
        before = self.standing(learner, skill)
        score = before["score"]
        if passed:
            score = min(1.0, score + float(PASS_REWARD))
        else:
            score = max(0.0, score - float(
                BAD_FAILURE_COST if badly else FAILURE_COST))
        when = now_iso()
        in_a_row = before["in_a_row"] + 1 if passed else 0
        failures = 0 if passed else before["failures_in_a_row"] + 1
        # Intention: passes in a row can lift a level on their own. The score
        # is a smooth measure and the count is a gate; the old tree kept both
        # because a model that passes five straight has shown something a
        # slowly-climbing average has not.
        if passed and in_a_row >= int(PASSES_TO_TRUSTED):
            score = max(score, float(PROVEN_UNDER))
        elif passed and in_a_row >= int(PASSES_TO_PROVEN):
            score = max(score, float(PROBATION_UNDER))
        elif passed and in_a_row >= int(PASSES_TO_PROBATION):
            score = max(score, float(UNPROVEN_UNDER))
        self._state(subject, {
            "kind": "proof", "learner": learner, "skill": skill,
            "score": f"{score:.4f}", "level": level_of(score),
            "attempts": str(before["attempts"] + 1),
            "passes": str(before["passes"] + (1 if passed else 0)),
            "passes_in_a_row": str(in_a_row),
            "failures_in_a_row": str(failures),
            "last_tested": when,
            "last_pass": when if passed else before["last_pass"],
            "last_fail": before["last_fail"] if passed else when,
        })
        if said and not passed:
            self.store.assert_fact(subject, "has", attr="last_complaint",
                                   value=str(said)[:400])
        self.saw(skill, passed)
        return self.standing(learner, skill)

    def saw(self, skill: str, passed: bool) -> None:
        """Count the attempt against the SKILL, so the bible is measured too.

        Intention: a skill nothing ever passes is a stop, not a standard, and a
        skill nothing ever fails is a line doing no work. Neither is findable
        unless both halves are counted here.
        """
        subject = f"{SKILL}{skill}"
        entry = bible.named(skill)
        self._state(subject, {
            "kind": "skill",
            "described": "yes" if entry is not None else "no",
            "decided_by": entry.decided_by if entry is not None else "nothing",
            "attempted": str(self._count(subject, "attempted") + 1),
            "shown": str(self._count(subject, "shown") + (1 if passed else 0)),
            "refused": str(self._count(subject, "refused") + (0 if passed else 1)),
        })

    def state_bible(self) -> dict:
        """Put every entry of the bible in the record, and say what moved.

        Intention: THE BIBLE IS IN THE GRAPH OR IT IS NOT A BIBLE. The gate's
        clauses are `clause:` subjects, searchable and tagged like anything
        else, and Andrew's ask was for a skill bible "just like the code bible
        already in the kg". A skill nothing has attempted yet still has to be
        findable, so this states them all rather than waiting for a first try.

        Only what differs is written. An attribute fact supersedes the one
        before it, so restating an unchanged line would end a live fact and
        open an identical one every pass — a log in the fact lane wearing the
        clothes of a record.
        """
        bible.load_skills_from_store(self.store)
        moved = []
        for skill in bible.every():
            subject = f"{SKILL}{skill.name}"
            said = {
                "kind": "skill",
                "intention": skill.line(),
                "decided_by": skill.decided_by,
                "described": "yes",
                "entrypoint": skill.entrypoint,
                "examples": str(len(skill.examples)),
                "after": ", ".join(skill.after),
                "practice_seeds": str(len(skill.practice)),
            }
            changed = {attr: value for attr, value in said.items()
                       if value and self._value(subject, attr) != value}
            if changed:
                self._state(subject, changed)
                moved.append(skill.name)
        return {"skills": len(bible.every()), "stated": moved}

    def _state(self, subject: str, values: dict) -> None:
        """Intention: write a set of standing values for one subject, one fact each."""
        # Intention: one place a standing is written, so a new counter is one
        # line in a dict and cannot be written two different ways.
        for attr, value in values.items():
            self.store.assert_fact(subject, "has", attr=attr, value=str(value))

    # -- the bible's own health ----------------------------------------------

    def health(self) -> dict:
        """Which entries in the bible are doing their job, and which are not.

        Intention: THE SAME TWO FAULTS THE GATE LOOKS FOR IN ITSELF. An entry
        nothing has ever shown is a bar nobody can clear; an entry nothing has
        ever been refused by is a bar set on the floor. Both are defects in the
        bible, not in the learners.
        """
        report = {"skills": [], "unshowable": [], "inert": [], "undescribed": []}
        for skill in bible.every():
            subject = f"{SKILL}{skill.name}"
            attempted = self._count(subject, "attempted")
            shown = self._count(subject, "shown")
            refused = self._count(subject, "refused")
            report["skills"].append({
                "skill": skill.name, "decided_by": skill.decided_by,
                "attempted": attempted, "shown": shown, "refused": refused,
                "after": list(skill.after)})
            if refused and not shown:
                report["unshowable"].append(skill.name)
            if attempted >= int(QUIET_BEFORE_DOUBT) and not refused:
                report["inert"].append(skill.name)
        # Intention: asked of the bible, not re-derived here. The bible owns
        # the question "is this a name anything describes", and a second copy
        # of that judgement in the standing is a copy that can drift.
        report["undescribed"] = list(bible.undescribed(self._scored_names()))
        return report

    def _scored_names(self) -> tuple:
        """Intention: the skill names the store actually scores work on, to compare with what the bible describes."""
        # Intention: read the names something is actually being scored on, not
        # the names the bible knows. The gap between the two is the finding.
        facts = self.store.current(relation="has", attr="skill")
        return tuple(str(fact["value"]) for fact in facts if fact.get("value"))
