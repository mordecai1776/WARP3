# WARP3/projects/master/teachers.py
#
# ============================================================================
#  Pathway   : WARP3/projects/master/teachers.py
#  Used by   : projects/master/tests/test_teachers.py; later, the master's
#              distillation, which is where new capability actually comes from.
#  Uses      : stdlib only (dataclasses). NOTHING from warp2 — the fleet's real
#              standing is passed in, so this file can be proven on its own and
#              the fleet stays the one owner of what a model is worth.
#  Description:
#    Routing a task to exactly ONE teacher and being graded by it while
#    generating — never averaging several, because averaging teachers that
#    disagree was measured to make a small student monotonically worse.
#  User intention (Andrew, 2026-08-31):
#    "we need a training path for it to know all of what the models in computer
#    know." This is that path, and the shape of it is the whole finding: not
#    "learn from all of them" but "learn from the right one, one task at a time".
# ============================================================================
"""How the master learns what the machine's other models already know.

Retrying against a verifier makes a model reliable at what it could already
sometimes do; it was measured NOT to add capability. New capability comes from
distillation, and the measured shape of it is narrow: on students of 77M, 248M
and 783M — the closest published scale to this master — adding teachers made
the student monotonically WORSE at every size, because teachers hallucinate
differently and the student averages the contradiction.
"""
from __future__ import annotations

from dataclasses import dataclass, field

# How much a teacher's record is worth against its prior when it has barely
# been used. The same shape as everywhere else in this tree: a short record
# moves the number a little, a long one moves it a lot.
PRIOR_WEIGHT = 5.0

# What a teacher is assumed to be worth at a kind of work nobody has watched it
# do. Deliberately middling — not so low that a new teacher can never be tried,
# not so high that it displaces one that has actually proven itself.
UNPROVEN = 0.5


class Ensembled(ValueError):
    """Raised when more than one teacher is offered for one task.

    Intention: A REFUSAL AND NOT A WARNING, because the failure it prevents is
    invisible. A student averaging two teachers that disagree does not produce
    an error — it produces a confident answer that is neither teacher's, and
    the damage only shows up much later as a student that is quietly worse than
    any of the models it learned from.
    """


@dataclass(frozen=True)
class Teacher:
    """One model that could teach, and what it is known to be good at."""

    name: str
    kinds: tuple = ()

    def can_teach(self, kind: str) -> bool:
        return not self.kinds or str(kind) in self.kinds


@dataclass(frozen=True)
class Choice:
    """Which teacher was chosen for one task, and why that one."""

    kind: str
    teacher: str
    standing: float
    considered: tuple
    why: str


@dataclass(frozen=True)
class Graded:
    """One thing the student produced and one teacher's verdict on it.

    Intention: ON-POLICY. The student generates and the teacher grades what the
    student actually said — not a pre-generated corpus of what the teacher would
    have said. That ordering was measured roughly ten times cheaper than the
    alternative and better, and it is also the best available repair for
    forgetting.
    """

    kind: str
    teacher: str
    produced: str
    accepted: bool
    weight: float


@dataclass
class Roster:
    """The teachers available, and what each has been worth per kind of work."""

    teachers: tuple = ()
    seen: dict = field(default_factory=dict)
    helped: dict = field(default_factory=dict)

    # Intention: what this teacher is worth at this kind, from its own record,
    # smoothed toward the prior. Per KIND and never overall: a model that is
    # excellent at tests and poor at prose has no single number, and giving it
    # one is how the wrong teacher gets picked for half the work.
    def standing(self, teacher: str, kind: str) -> float:
        key = (str(teacher), str(kind))
        looked = self.seen.get(key, 0)
        good = self.helped.get(key, 0)
        return round((good + UNPROVEN * PRIOR_WEIGHT) / (looked + PRIOR_WEIGHT), 6)

    # Intention: the record moves on what HAPPENED, not on what the teacher
    # claimed. `helped` counts the times the student's work, graded by this
    # teacher, actually held up afterwards — so a teacher that waves work
    # through loses standing exactly as fast as one that teaches badly.
    def record(self, teacher: str, kind: str, helped: bool) -> None:
        key = (str(teacher), str(kind))
        self.seen[key] = self.seen.get(key, 0) + 1
        if helped:
            self.helped[key] = self.helped.get(key, 0) + 1


# Intention: THE ROUTER, AND IT RETURNS ONE. Not a ranked list a caller might
# be tempted to blend, not a shortlist — one teacher, or nothing. The return
# type is the safeguard: there is no shape here that an ensemble could be built
# out of by accident.
def choose(kind: str, roster: Roster):
    able = [teacher for teacher in roster.teachers if teacher.can_teach(kind)]
    if not able:
        return None
    ranked = sorted(able, key=lambda t: (-roster.standing(t.name, kind), t.name))
    best = ranked[0]
    return Choice(kind=str(kind), teacher=best.name,
                  standing=roster.standing(best.name, kind),
                  considered=tuple(t.name for t in ranked),
                  why=(f"{best.name} stands at {roster.standing(best.name, kind):.2f} "
                       f"for {kind}, ahead of {len(ranked) - 1} other(s)"))


# Intention: THE REFUSAL, and it is a function so that the mistake has a place
# to happen loudly. Anything that wants several teachers for one task is asking
# for the thing that was measured to make a small student worse, and it should
# find that out here rather than in a training run three days long.
def grade(choice: Choice, produced: str, accepted: bool, weight: float = 1.0,
          teachers=None) -> Graded:
    if teachers is not None and len(list(teachers)) > 1:
        raise Ensembled(
            f"{len(list(teachers))} teachers were offered for one {choice.kind} "
            f"task; route to exactly one — averaging teachers that disagree was "
            f"measured to make a small student monotonically worse")
    return Graded(kind=choice.kind, teacher=choice.teacher, produced=str(produced),
                  accepted=bool(accepted),
                  weight=round(max(0.0, min(1.0, float(weight))), 6))


# Intention: what was learned from one graded attempt, and from whom. Kept as a
# record rather than folded straight into a number, because "which teacher did
# this come from" is the question that has to be answerable when a student
# turns out to have learned something wrong.
def lesson(graded: Graded) -> dict:
    return {
        "kind": graded.kind,
        "from": graded.teacher,
        "body": graded.produced,
        "weight": graded.weight if graded.accepted else 0.0,
        "keep": bool(graded.accepted and graded.weight > 0.0),
    }


# Intention: how the roster looks per kind, so a person can see whether the
# routing is actually discriminating or whether one teacher is taking
# everything. A router that always picks the same name is not routing.
def coverage(roster: Roster, kinds) -> dict:
    picked: dict = {}
    for kind in kinds:
        choice = choose(kind, roster)
        picked[str(kind)] = choice.teacher if choice else ""
    distinct = {name for name in picked.values() if name}
    return {
        "kinds": len(picked),
        "teachers_used": len(distinct),
        "by_kind": picked,
        "why": (f"{len(distinct)} teacher(s) cover {len(picked)} kind(s) of work"
                if distinct else "no teacher can take any of these kinds"),
    }
