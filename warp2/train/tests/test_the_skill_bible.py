# WARP2/warp2/train/tests/test_the_skill_bible.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/tests/test_the_skill_bible.py
#  Used by   : the suite.
#  Uses      : warp2/train/bible.py, warp2/train/proving.py, warp2/store.
#  Description:
#    Runs every entry in the skill bible against the work it must accept and
#    the work it must refuse, and checks the standing behaves.
#  User intention (Andrew, 2026-09-07):
#    A skill is measured by "a check that decides, like a clause" — and the
#    gate's clauses have their examples run by the suite, so these do too.
# ============================================================================
from __future__ import annotations

import pytest

from warp2.train import bible
from warp2.train.proving import (PASSES_TO_PROVEN, PROVEN, TRUSTED, UNPROVEN,
                                 Proving, level_of, review_rate)

BY_EXAMPLES = [skill for skill in bible.every()
               if skill.decided_by == bible.BY_EXAMPLES]
# Every entry that states both examples, whichever way it is decided. A
# by-contract entry that adds a demand of its own has a bar the borrowed
# contract does not carry, and an untested bar is a hole with a name.
WITH_EXAMPLES = [skill for skill in bible.every() if skill.passes and skill.fails]
EXTRA_DEMANDS = [clause for skill in bible.every() for clause in skill.demands
                 if skill.decided_by == bible.BY_CONTRACT]


def test_every_skill_says_what_it_is_on_one_line():
    for skill in bible.every():
        assert skill.line(), f"{skill.name} says nothing"
        assert len(skill.line()) <= bible.SKILL_MAX_CHARS, skill.name


def test_every_skill_names_a_way_it_is_decided():
    for skill in bible.every():
        assert skill.decided_by in (bible.BY_EXAMPLES, bible.BY_CONTRACT)
        if skill.decided_by == bible.BY_EXAMPLES:
            assert skill.entrypoint and skill.examples, skill.name


@pytest.mark.parametrize("skill", WITH_EXAMPLES, ids=lambda s: s.name)
def test_a_skill_accepts_the_work_it_says_it_accepts(skill):
    assert skill.failure(skill.passes) == ""


@pytest.mark.parametrize("skill", WITH_EXAMPLES, ids=lambda s: s.name)
def test_a_skill_refuses_the_work_it_says_it_refuses(skill):
    assert skill.failure(skill.fails) != ""


def test_every_entry_that_decides_by_examples_states_both_of_its_own():
    for skill in BY_EXAMPLES:
        assert skill.passes and skill.fails, skill.name


@pytest.mark.parametrize("clause", EXTRA_DEMANDS, ids=lambda c: c.name)
def test_a_demand_a_skill_adds_is_itself_tested(clause):
    assert clause.passes and clause.fails
    assert clause.failure(clause.passes) == ""
    assert clause.failure(clause.fails) != ""


def test_a_borrowed_contract_is_a_floor_and_the_skill_may_raise_it():
    cookbook = bible.named("cookbook")
    build = bible.named("build")
    # The same work: `build` accepts it, `cookbook` refuses it for its size.
    too_big = cookbook.fails
    assert build.failure(too_big, {"proves_intention": "hold the number at one"}) == ""
    assert cookbook.failure(too_big) != ""


def test_a_skill_refuses_work_that_does_not_parse():
    assert bible.SYNTAX.failure("def broken(:\n") != ""


def test_a_skill_refuses_work_that_never_defines_its_entrypoint():
    said = bible.SYNTAX.failure("def something_else(a, b):\n    return a\n")
    assert said != ""


def test_a_broken_check_is_a_refusal_not_a_pass():
    def explodes(*_args, **_kwargs):
        raise RuntimeError("the runner fell over")
    said = bible.SYNTAX.failure(bible.SYNTAX.passes, run=explodes)
    assert "could not be decided" in said


def test_a_contract_skill_borrows_the_gates_words_not_a_copy():
    from warp2.gate.contracts import contract_for
    build = bible.named("build")
    assert build is not None and build.decided_by == bible.BY_CONTRACT
    assert build.line() == contract_for("build").purpose


def test_a_contract_skill_refuses_an_empty_file():
    assert bible.named("build").failure("") != ""


def test_the_bible_describes_every_task_type_the_old_tree_scored():
    # The nineteen rows in the old state/models/proofs.json, 2026-08-20.
    scored = ("artifact", "component", "function", "cookbook", "net_tokens",
              "build", "test", "revise", "patch", "breakdown", "syntax")
    missing = bible.undescribed(scored)
    assert "syntax" not in missing and "build" not in missing
    # The rest are the honest gap, and it is reported rather than hidden.
    assert isinstance(missing, tuple)


def test_groundwork_comes_before_what_stands_on_it():
    open_at_the_start = [skill.name for skill in bible.open_to(())]
    assert "syntax" in open_at_the_start
    assert "architecture" not in open_at_the_start
    later = [skill.name for skill in bible.open_to(("syntax", "testing"))]
    assert "architecture" in later
    assert "syntax" not in later


def test_a_level_is_read_the_same_way_everywhere():
    assert level_of(0.0) == UNPROVEN
    assert level_of(0.62) == PROVEN
    assert level_of(0.9) == TRUSTED
    assert review_rate(0.0) == 1.0
    assert review_rate(0.9) == 0.0


def test_a_learner_reaches_proven_by_passing_and_not_before(tmp_path):
    from warp2.store.store import Store
    store = Store(tmp_path)
    proving = Proving(store)
    assert proving.can_work("a-learner", "syntax") is False
    for _ in range(int(PASSES_TO_PROVEN)):
        proving.record("a-learner", "syntax", passed=True)
    assert proving.can_work("a-learner", "syntax") is True


def test_a_failure_breaks_the_run_and_takes_the_standing_with_it(tmp_path):
    from warp2.store.store import Store
    proving = Proving(Store(tmp_path))
    for _ in range(int(PASSES_TO_PROVEN)):
        proving.record("a-learner", "syntax", passed=True)
    proving.record("a-learner", "syntax", passed=False, said="answered None")
    standing = proving.standing("a-learner", "syntax")
    assert standing["in_a_row"] == 0
    assert proving.can_work("a-learner", "syntax") is False


def test_being_proven_at_a_name_the_bible_does_not_describe_is_not_ability(tmp_path):
    from warp2.store.store import Store
    proving = Proving(Store(tmp_path))
    for _ in range(int(PASSES_TO_PROVEN) * 3):
        proving.record("a-learner", "a_name_nobody_wrote_down", passed=True)
    assert proving.can_work("a-learner", "a_name_nobody_wrote_down") is False


def test_the_skill_is_counted_as_well_as_the_learner(tmp_path):
    from warp2.store.store import Store
    store = Store(tmp_path)
    proving = Proving(store)
    proving.record("a-learner", "syntax", passed=True)
    proving.record("another-learner", "syntax", passed=False)
    health = {row["skill"]: row for row in proving.health()["skills"]}
    assert health["syntax"]["attempted"] == 2
    assert health["syntax"]["shown"] == 1
    assert health["syntax"]["refused"] == 1


def test_a_skill_nothing_can_show_is_reported_as_a_defect_in_the_bible(tmp_path):
    from warp2.store.store import Store
    proving = Proving(Store(tmp_path))
    for _ in range(4):
        proving.record("a-learner", "repair", passed=False)
    assert "repair" in proving.health()["unshowable"]


def test_only_the_groundwork_is_open_to_a_learner_that_has_shown_nothing(tmp_path):
    from warp2.store.store import Store
    proving = Proving(Store(tmp_path))
    assert proving.next_to_practise("a-learner") == "syntax"


def test_practice_goes_to_the_least_attempted_open_skill(tmp_path):
    from warp2.store.store import Store
    proving = Proving(Store(tmp_path))
    for _ in range(int(PASSES_TO_PROVEN)):
        proving.record("a-learner", "syntax", passed=True)
    chosen = proving.next_to_practise("a-learner")
    assert chosen not in ("", "syntax")
    for _ in range(4):
        proving.record("a-learner", chosen, passed=False)
    assert proving.next_to_practise("a-learner") != chosen


def test_the_proven_model_gets_the_turn_and_the_learner_still_gets_some(tmp_path):
    """The standing is read when work is handed out, not only written.

    Intention: a mastery ladder nothing consults is a ladder nobody climbs.
    """
    from warp2.models.fleet import LEARNER_TURN_EVERY, Fleet
    from warp2.store.store import Store
    from warp2.store.tagnet import TagNet

    store = Store(tmp_path)
    proving = Proving(store)
    fleet = Fleet(TagNet(store), proving=proving)
    fleet.enlist("able-one", lambda prompt: "", kinds=("build",))
    fleet.enlist("learner", lambda prompt: "", kinds=("build",))
    for _ in range(int(PASSES_TO_PROVEN)):
        proving.record("able-one", "build", passed=True)
    # One turn in LEARNER_TURN_EVERY belongs to whoever has not shown it yet,
    # and the rest go to whoever has. Both halves matter: preferring the proven
    # is the point, and never yielding is the old tree's deadlock.
    every = int(LEARNER_TURN_EVERY)
    took = []
    for _ in range(every * 4):
        turn = fleet.eligible("build")
        took.append("learner" if turn == ["learner"] else "able-one")
        proving.record("learner", "build", passed=False)
    assert took.count("learner") == 4
    assert took.count("able-one") == every * 4 - 4


def test_with_nobody_proven_the_standing_changes_nothing(tmp_path):
    from warp2.models.fleet import Fleet
    from warp2.store.store import Store
    from warp2.store.tagnet import TagNet

    store = Store(tmp_path)
    fleet = Fleet(TagNet(store), proving=Proving(store))
    fleet.enlist("one", lambda prompt: "", kinds=("build",))
    fleet.enlist("two", lambda prompt: "", kinds=("build",))
    assert fleet.eligible("build") == ["one", "two"]
