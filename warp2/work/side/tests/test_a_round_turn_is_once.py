# WARP3/warp2/work/side/tests/test_a_round_turn_is_once.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_a_round_turn_is_once.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : warp2/work/side/turns.py (SideTurns.take_round, _untrained_first).
#  Description:
#    A TRAINING ROUND IS EVERY DUE STEP ONCE. Measured 2026-12-01: after the
#    round's first list had run the picture steps, the worst one was picked
#    again, ran a second turn, and the round ended on the repeat - so each
#    round gave the steps that are not training one slot between them, and
#    keep_papers_whole, say_how_reliable_research_is and the pieces book still
#    waited 70 hours after BUILD_LOG 2481.
#  User intention (Andrew, 2026-10-29, BUILD_LOG 903): "It should constantly
#    train everything" - every step, one turn each in its round, the worst
#    training step first among those not yet run. BUILD_LOG 2484.
# ============================================================================
"""A training round runs no step twice and gives every due step that is not training its turn."""
import itertools

from warp2.work.side.turns import SideTurns


class _Step:
    """Intention: the little of a side step a round reads - its name and whether it learns."""

    def __init__(self, verb: str, learning: bool = False) -> None:
        self.verb, self.learning = verb, learning

    def urgent(self) -> bool:
        """Intention: nobody is waiting on it."""
        return False

    def behind(self) -> bool:
        """Intention: its upkeep is not behind."""
        return False


class _Book:
    """Intention: a turn book where the step run longest ago has waited longest."""

    def __init__(self) -> None:
        self.last, self.clock = {}, itertools.count(1)

    def waited(self, verb, now=None) -> float:
        """Intention: larger for a step run longer ago; never run is longest."""
        return 1e9 - self.last.get(str(verb), 0)

    def longest_waiting(self, verbs) -> list:
        """Intention: longest waiting first."""
        return sorted(verbs, key=lambda v: -self.waited(v))

    def ran(self, verb) -> None:
        """Intention: note the turn."""
        self.last[str(verb)] = next(self.clock)


class _Cadence:
    """Intention: every step is due once a round, as right after a restart."""

    def __init__(self) -> None:
        self.ran = set()

    def due(self, verb) -> bool:
        """Intention: due until it has run this round."""
        return verb not in self.ran

    def wait(self, verb) -> float:
        """Intention: the same small gap for every step."""
        return 100.0

    def minds(self, failures) -> None:
        """Intention: no failure streaks here."""


class _Stop:
    """Intention: a stop never raised."""

    def raised(self) -> bool:
        """Intention: never."""
        return False


class _Loop:
    """Intention: no lane, a stop that never stops."""
    lane = None
    pathway = type("Pathway", (), {"stop": _Stop()})()


def _lane(steps):
    """Intention: a SideTurns with fake steps whose turns are only written down."""
    turns = object.__new__(SideTurns)
    turns.loop, turns.book, turns.failures, turns.steps = _Loop(), _Book(), None, steps
    turns.someone_waiting = lambda: False
    turns._take_what_was_asked = lambda occurrence: None
    turns._worst_first = lambda training: training[0].verb
    turns.ran = []

    def run(step, cadence, occurrence):
        turns.ran.append(step.verb)
        cadence.ran.add(step.verb)
        turns.book.ran(step.verb)
        return {"verb": step.verb}

    turns._run = run
    return turns


STEPS = [("learn_true_image", True), ("learn_depth", True), ("train_eye", True),
         ("keep_papers_whole", False), ("say_how_reliable_research_is", False), ("mine_the_lab", False)]


def test_no_step_runs_twice_in_one_round():
    """Intention: the measured fault - the worst picture step ran a second time and ended the round."""
    turns = _lane([_Step(v, l) for v, l in STEPS])
    turns.take_round(_Cadence(), first=("learn_depth",))
    assert len(turns.ran) == len(set(turns.ran)), turns.ran


def test_every_due_step_that_is_not_training_has_its_turn_in_the_round():
    """Intention: the starved steps are reached in the round, not one of them a round."""
    turns = _lane([_Step(v, l) for v, l in STEPS])
    turns.take_round(_Cadence(), first=("learn_depth",))
    assert {"keep_papers_whole", "say_how_reliable_research_is", "mine_the_lab"} <= set(turns.ran), turns.ran


def test_every_training_step_still_has_its_turn_and_they_alternate():
    """Intention: training is not starved in return - each training step runs once, one each with the rest.
    (Steps not named in Andrew's focus, which leads every round by its own rule.)"""
    steps = [("learn_a", True), ("learn_b", True), ("learn_c", True), ("keep_a", False), ("keep_b", False),
             ("keep_c", False)]
    turns = _lane([_Step(v, l) for v, l in steps])
    turns.take_round(_Cadence())
    assert sorted(turns.ran) == sorted(v for v, l in steps), turns.ran
    learning = {v for v, l in steps if l}
    kinds = [v in learning for v in turns.ran]
    assert all(not (a and b) for a, b in zip(kinds, kinds[1:])), turns.ran


def test_outside_a_round_the_worst_training_step_may_go_again():
    """Intention: the single side turn of a pass is not a round; the worst training step is not held back there."""
    turns = _lane([_Step(v, l) for v, l in STEPS])
    cadence = _Cadence()
    turns._in_round, turns._round_ran = False, {"learn_true_image"}
    turns.gave_untrained_turn = False
    turns.take(cadence)
    assert turns.ran == ["learn_true_image"], turns.ran
