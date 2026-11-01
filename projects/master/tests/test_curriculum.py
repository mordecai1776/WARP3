from __future__ import annotations

import pytest
from projects.master.curriculum import (
    STAGES,
    Stage,
    Standing,
    stage_at,
    permits,
    is_passed,
    EXACT,
    EXECUTABLE,
    UNTRUSTED,
    UNTIL_RIGHT,
    ONCE,
    THRESHOLD,
    WEIGHT_CEILING,
)


def test_stage_at_returns_correct_stage():
    """Assert that stage_at returns the expected Stage object for known indices."""
    # Test the first stage: the machine
    machine = stage_at(0)
    assert machine.number == 0
    assert machine.name == "the machine"
    assert machine.checked == EXACT

    # Test the middle stage: the gate
    gate = stage_at(3)
    assert gate.number == 3
    assert gate.name == "the gate"
    assert gate.checked == EXECUTABLE

    # Test the last stage: the outside
    outside = stage_at(6)
    assert outside.number == 6
    assert outside.name == "the outside"
    assert outside.checked == UNTRUSTED


def test_stage_at_raises_on_unknown_number():
    """Assert that stage_at raises a KeyError for an index outside the STAGES tuple."""
    with pytest.raises(KeyError, match="there is no stage 10"):
        stage_at(10)

    with pytest.raises(KeyError, match="there is no stage -1"):
        stage_at(-1)


def test_permits_returns_correct_tuple():
    """Assert that permits returns the mode and weight ceiling for a given stage."""
    exact_stage = stage_at(0)
    mode, weight = permits(exact_stage)
    assert mode == UNTIL_RIGHT
    assert weight == WEIGHT_CEILING[EXACT]

    untrusted_stage = stage_at(6)
    mode, weight = permits(untrusted_stage)
    assert mode == ONCE
    assert weight == WEIGHT_CEILING[UNTRUSTED]


def test_is_passed_for_exact_stage():
    """Assert that is_passed works correctly for an EXACT checked stage."""
    exact_stage = stage_at(0)
    # Should pass at 0.98
    assert is_passed(exact_stage, 0.98) is True
    # Should fail at 0.97
    assert is_passed(exact_stage, 0.97) is False
    # Should fail at 0.0 (below threshold)
    assert is_passed(exact_stage, 0.0) is False


def test_is_passed_for_untrusted_stage():
    """Assert that is_passed returns False for an UNTRUSTED stage regardless of score."""
    untrusted_stage = stage_at(6)
    # Even with a perfect score, it should return False because UNTRUSTED threshold is 0.0
    # But wait, the logic says: if UNTRUSTED return False. Let's verify that behavior.
    assert is_passed(untrusted_stage, 1.0) is False
    assert is_passed(untrusted_stage, 0.0) is False


def test_is_passed_for_executable_stage():
    """Assert that is_passed works correctly for an EXECUTABLE checked stage."""
    executable_stage = stage_at(3)
    # Threshold is 0.75
    assert is_passed(executable_stage, 0.75) is True
    assert is_passed(executable_stage, 0.74) is False


def test_stages_tuple_contains_expected_count():
    """Assert that the STAGES tuple has exactly 7 elements as defined in the artifact."""
    assert len(STAGES) == 7
    assert all(isinstance(s, Stage) for s in STAGES)


def test_stage_attributes_are_strings():
    """Assert that the core string attributes of a Stage are correctly typed."""
    stage = stage_at(1)  # The tree
    assert isinstance(stage.name, str)
    assert isinstance(stage.learns, str)
    assert isinstance(stage.reads, str)
    assert isinstance(stage.passed_when, str)
    assert isinstance(stage.checked, str)


def test_stage_number_is_int():
    """Assert that the number attribute is an integer."""
    stage = stage_at(2)
    assert isinstance(stage.number, int)
    assert stage.number == 2
