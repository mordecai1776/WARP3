# WARP2/projects/master/curriculum.py
#
# ============================================================================
#  Pathway   : WARP2/projects/master/curriculum.py
#  Used by   : projects/master/tests/test_curriculum.py; later, the master's
#              training loop, which asks this what it is allowed to work on and
#              how hard it is allowed to try.
#  Uses      : stdlib only (dataclasses). NOTHING from warp2 — the proof runner
#              puts only this folder and the test folder on the path.
#  Description:
#    The stages the master learns, in order, and the gate between them. The
#    order is by how well a stage can be CHECKED, not by how hard it is, and
#    the verifier class of a stage decides whether it may be trained until
#    right or only once.
#  User intention (Andrew, 2026-08-31):
#    "First we need it to learn basic knowledge so we need a training path for
#    it to know all of what the models in computer know." The basic knowledge
#    is the machine, the tree and the record — the three things that can be
#    checked exactly — and nothing from outside is learned until those are.
# ============================================================================
"""What the master learns and in what order, gated by what can be checked.

Two 2026 studies found that ordering training data easy-to-hard has no robust
advantage over random sampling. But Andrew's own rule already contains a better
ordering principle: train until right where the evaluator can be trusted, once
where it cannot. Order by verifier strength and the aggressive mode is spent
exactly where it is safe.
"""
from __future__ import annotations

from dataclasses import dataclass

# How well a stage can be checked. EXACT means the answer is already a fact in
# the store or the record and checking is a lookup. EXECUTABLE means something
# is run and the run decides. UNTRUSTED means nothing here can settle it.
EXACT = "exact"
EXECUTABLE = "executable"
UNTRUSTED = "untrusted"

# What each verifier class permits. UNTIL_RIGHT retries while the check says
# no; ONCE trains a single time and moves on. The mapping is the whole design:
# the expensive mode is spent only where being wrong is detectable.
UNTIL_RIGHT = "until_right"
ONCE = "once"

MODE = {EXACT: UNTIL_RIGHT, EXECUTABLE: UNTIL_RIGHT, UNTRUSTED: ONCE}

# The most a stage's examples may weigh, by verifier class. An exactly checked
# fact is worth its full weight; a run that passed is worth what its verifier
# is worth; something nothing can check is capped low however convincing it
# looked, because the cap is a statement about the CHECK and not the content.
WEIGHT_CEILING = {EXACT: 1.0, EXECUTABLE: 0.8, UNTRUSTED: 0.35}

# What share of a stage's held-out questions must come back right before it is
# passed. Higher for the exactly-checked stages, because there is no excuse
# there — the answer was already written down.
THRESHOLD = {EXACT: 0.98, EXECUTABLE: 0.75, UNTRUSTED: 0.0}

# How far below its threshold a passed stage may fall before it reopens. A
# little slack, because a stage that reopens on noise never stays closed and
# the loop spends its life revisiting settled ground.
REGRESSION_SLACK = 0.05


@dataclass(frozen=True)
class Stage:
    """One thing the master learns, and how anyone would know it had."""

    number: int
    name: str
    learns: str
    reads: str
    checked: str
    passed_when: str


# The path itself. Deliberately short: six stages, and the first three are the
# ones that can be checked by looking the answer up, which is what makes them
# the place to start rather than their being easy.
STAGES = (
    Stage(0, "the machine",
          "which models exist, how to reach them, what each costs, what each has done",
          "the roster, the fleet's standing, the learned measure, the deadlines",
          EXACT,
          "every roster and standing question answered without error on held-out facts"),
    Stage(1, "the tree",
          "what files exist, what each defines, what depends on what",
          "the structural index",
          EXACT,
          "which file defines a name, and what breaks if it changes, answered exactly"),
    Stage(2, "the record",
          "what was done, what closed, what sank and why, and how long each verb takes",
          "the action lane, the receipts, the queue's ledger",
          EXACT,
          "the outcome and the reason for held-out past units stated without error"),
    Stage(3, "the gate",
          "what each clause refuses, and predicting a refusal before the work is done",
          "the contracts, the checks, and every judgement in the record",
          EXECUTABLE,
          "accept or refuse predicted, and the clause named, better than its own prior"),
    Stage(4, "routing",
          "which model, which reading, which budget and which recipe for a kind of work",
          "the fleet's per-kind standing and every recorded choice and outcome",
          EXECUTABLE,
          "its choices beat the fleet's current weighted choice on held-out history"),
    Stage(5, "distilled competence",
          "what one chosen teacher knows about a task, by generating and being graded",
          "proven work, on-policy, routed to exactly one teacher",
          EXECUTABLE,
          "retention against the chosen teacher measured and stated per kind of work"),
    Stage(6, "the outside",
          "what the machine cannot find in itself",
          "online research, scored by the truth tag",
          UNTRUSTED,
          "never passed by a check; trained once, at a capped weight, and reviewed"),
)


@dataclass(frozen=True)
class Standing:
    """Where a stage stands, and what that permits right now."""

    stage: Stage
    score: float
    passed: bool
    mode: str
    ceiling: float
    why: str


# Intention: the stage with that number, because callers hold numbers and a
# lookup that raises on an unknown one is better than a silent None that turns
# into a crash three frames away.
def stage_at(number: int) -> Stage:
    for stage in STAGES:
        if stage.number == int(number):
            return stage
    raise KeyError(f"there is no stage {number}; the path has {len(STAGES)}")


# Intention: how hard the master may try at this stage, and how much what it
# learns there may weigh. Both come from the verifier class and nothing else —
# not from how important the stage looks, and not from how well it is going.
def permits(stage: Stage) -> tuple:
    return (MODE[stage.checked], WEIGHT_CEILING[stage.checked])


# Intention: whether a score passes THIS stage, against a threshold that
# belongs to its verifier class. The untrusted stage has a threshold of zero
# because nothing there can be passed — it is trained once and reviewed, and
# pretending a score closes it would be the dishonesty the whole file avoids.
def is_passed(stage: Stage, score: float) -> bool:
    if stage.checked == UNTRUSTED:
        return False
    return float(score) >= THRESHOLD[stage.checked]


# Intention: a stage that was passed and has fallen back REOPENS. Without this
# the path is a ratchet that records a stage as done long after it stopped
# being true, which is the shape of every stale dashboard in the audit. The
# slack exists so noise does not reopen settled ground on every pass.
def has_regressed(stage: Stage, score: float) -> bool:
    if stage.checked == UNTRUSTED:
        return False
    return float(score) < (THRESHOLD[stage.checked] - REGRESSION_SLACK)


# Intention: where each stage stands, given the scores measured so far. A
# stage nobody has scored is not passed — absence of a measurement is not a
# pass, which is the same rule the gate uses for a clause it could not decide.
def standing(scores) -> list:
    out = []
    for stage in STAGES:
        score = float(scores.get(stage.number, 0.0))
        mode, ceiling = permits(stage)
        passed = is_passed(stage, score)
        out.append(Standing(
            stage=stage, score=round(score, 6), passed=passed,
            mode=mode, ceiling=ceiling,
            why=_why(stage, score, passed)))
    return out


def _why(stage: Stage, score: float, passed: bool) -> str:
    if stage.checked == UNTRUSTED:
        return "nothing here can check it; trained once and reviewed"
    if passed:
        return f"{score:.2f} against a threshold of {THRESHOLD[stage.checked]:.2f}"
    if has_regressed(stage, score):
        return f"reopened: {score:.2f} has fallen below {THRESHOLD[stage.checked]:.2f}"
    return f"not yet: {score:.2f} against {THRESHOLD[stage.checked]:.2f}"


# Intention: THE GATE BETWEEN STAGES. The first stage that is not passed, and
# nothing after it may be worked on — which is what makes this a path rather
# than a list. The untrusted stage is reachable only when everything checkable
# is already known, which is the whole ordering argument in one line.
def next_stage(scores):
    for row in standing(scores):
        if row.stage.checked == UNTRUSTED:
            return row
        if not row.passed:
            return row
    return None


# Intention: whether a stage may be worked on at all right now. Asked rather
# than assumed, because a caller holding a stage number from a previous pass
# must not be able to keep training a stage whose foundation has reopened
# underneath it.
def may_work_on(stage: Stage, scores) -> bool:
    for row in standing(scores):
        if row.stage.number >= stage.number:
            return row.stage.number == stage.number
        if not row.passed:
            return False
    return False


# Intention: the one thing stage 4 is allowed to do before it has earned the
# right to decide. Until its choices beat the fleet's existing weighted choice
# on history it has not seen, it advises — because a controller that routes
# worse than the thing it replaced is a regression wearing a new name.
def may_decide(scores) -> bool:
    routing = stage_at(4)
    return is_passed(routing, float(scores.get(4, 0.0)))
