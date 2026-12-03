# WARP3/warp2/work/side/tests/test_behind_is_weighed_against_waiting.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_behind_is_weighed_against_waiting.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : warp2/work/side/turns.py (SideTurns._behind_first, _claim);
#              warp2/work/side/turn_book.py (TurnBook).
#  Description:
#    BEING BEHIND IS A CLAIM, NOT A TRUMP. 2261 gave the behind steps one slot
#    a round, 2274 every other slot, and the same starvation was measured a
#    third time on 2026-12-01: the KG-keeping family had all run within the
#    hour while fourteen other steps had waited 33 to 65 hours. Maintenance
#    steps are behind by nature, so a flag that always wins always wins. Both
#    claims are now weighed the same dimensionless way - how many of its own
#    waits a step has waited - and the greatest goes.
#  User intention (Andrew, project rules): "instead of hard limits there
#    should be a design to make the need to have said limit not exist"; and
#    "a gradient that can be weighted or done by exact mathematical principal
#    for the situation." BUILD_LOG 2481.
# ============================================================================
"""A behind step's claim weighed against a waiting step's, both as fractions of their own."""
import time

from warp2.work.side.turns import SideTurns


class _Step:
    """Intention: the little of a side step this rule reads - its name, whether it learns, whether it is behind."""

    def __init__(self, verb: str, behind: bool = False, learning: bool = False) -> None:
        self.verb, self._behind, self.learning = verb, behind, learning

    def behind(self) -> bool:
        """Intention: what the step says about its own upkeep."""
        return self._behind


class _Book:
    """Intention: a turn book that answers from given seconds-waited."""

    def __init__(self, waited: dict) -> None:
        self.waited_by = waited

    def waited(self, verb, now=None) -> float:
        """Intention: the seconds this step has waited."""
        return float(self.waited_by.get(str(verb), 0.0))

    def longest_waiting(self, verbs) -> list:
        """Intention: longest waiting first, as the real book does."""
        given = list(verbs)
        return sorted(given, key=lambda v: (-self.waited(v), given.index(v)))


class _Cadence:
    """Intention: the wait each step must leave between turns, and whether it is due."""

    def __init__(self, waits: dict, due=None) -> None:
        self.waits, self._due = waits, due

    def wait(self, verb) -> float:
        """Intention: its cost over its share of the machine."""
        return float(self.waits.get(str(verb), 0.0))

    def due(self, verb) -> bool:
        """Intention: whether its wait has been served."""
        return True if self._due is None else bool(self._due.get(str(verb), True))


def _turns(waited: dict, waits: dict, due=None):
    """Intention: a SideTurns with only what this rule needs, no loop and no lane."""
    lane = object.__new__(SideTurns)
    lane.book = _Book(waited)
    lane._round_ran = set()
    lane._in_round = False
    lane._gave_behind = False
    return lane, _Cadence(waits, due)


def test_a_step_waiting_a_thousand_of_its_own_gaps_beats_one_behind_by_a_little():
    """Intention: the measured case. keep_papers_whole costs 4.2 s, so its gap is 85 s and 65 hours of waiting is
    2,700 of its own gaps; keep_the_kg_small, behind, had run 9 hours ago against a gap of 200 minutes - 2.8."""
    lane, cadence = _turns({"keep_papers_whole": 65 * 3600, "keep_the_kg_small": 9 * 3600},
                           {"keep_papers_whole": 85.0, "keep_the_kg_small": 12000.0})
    mine = [_Step("keep_the_kg_small", behind=True), _Step("keep_papers_whole")]
    assert lane._claim("keep_papers_whole", cadence) > lane._claim("keep_the_kg_small", cadence)
    assert lane._behind_first(mine, cadence) is None      # the slot is left for the one really waiting


def test_a_step_badly_behind_still_takes_the_slot():
    """Intention: being behind is not ignored - a step far past its own gap still wins."""
    lane, cadence = _turns({"keep_the_kg_small": 36 * 3600, "house_draw": 300.0},
                           {"keep_the_kg_small": 1200.0, "house_draw": 600.0})
    mine = [_Step("keep_the_kg_small", behind=True), _Step("house_draw")]
    chosen = lane._behind_first(mine, cadence)
    assert chosen is not None and chosen.verb == "keep_the_kg_small"
    assert lane._gave_behind is True


def test_the_most_overdue_behind_step_goes_not_the_first_one_looked_at():
    lane, cadence = _turns({"a_little_behind": 4000.0, "far_behind": 4000.0},
                           {"a_little_behind": 2000.0, "far_behind": 20.0})
    mine = [_Step("a_little_behind", behind=True), _Step("far_behind", behind=True)]
    chosen = lane._behind_first(mine, cadence)
    assert chosen is not None and chosen.verb == "far_behind"


def test_a_step_that_is_not_due_cannot_take_the_slot_from_a_behind_one():
    """Intention: the waiting step's claim counts only while it is due; one that is not stays out of the weighing."""
    lane, cadence = _turns({"keep_papers_whole": 65 * 3600, "keep_the_kg_small": 9 * 3600},
                           {"keep_papers_whole": 85.0, "keep_the_kg_small": 12000.0},
                           due={"keep_papers_whole": False, "keep_the_kg_small": True})
    mine = [_Step("keep_the_kg_small", behind=True), _Step("keep_papers_whole")]
    chosen = lane._behind_first(mine, cadence)
    assert chosen is not None and chosen.verb == "keep_the_kg_small"


def test_nothing_behind_is_still_nothing():
    lane, cadence = _turns({"house_draw": 300.0}, {"house_draw": 600.0})
    assert lane._behind_first([_Step("house_draw")], cadence) is None


def test_a_step_whose_wait_cannot_be_measured_has_waited_forever():
    """Intention: an unmeasured gap is not a free pass for everyone else - that step goes first."""
    lane, cadence = _turns({"never_measured": 10.0}, {})
    assert lane._claim("never_measured", cadence) == float("inf")


def test_a_learning_step_is_never_the_behind_choice():
    lane, cadence = _turns({"train_eye": 99 * 3600}, {"train_eye": 10.0})
    assert lane._behind_first([_Step("train_eye", behind=True, learning=True)], cadence) is None


def test_a_step_already_run_this_round_is_not_put_first_again():
    lane, cadence = _turns({"keep_the_kg_small": 36 * 3600}, {"keep_the_kg_small": 1200.0})
    lane._round_ran = {"keep_the_kg_small"}
    assert lane._behind_first([_Step("keep_the_kg_small", behind=True)], cadence) is None


def test_with_no_cadence_the_behind_step_goes_as_it_did_before():
    """Intention: a caller with no cadence to weigh with keeps the old behaviour rather than nothing at all."""
    lane, _cadence = _turns({"keep_the_kg_small": 60.0}, {})
    chosen = lane._behind_first([_Step("keep_the_kg_small", behind=True)], None)
    assert chosen is not None and chosen.verb == "keep_the_kg_small"
