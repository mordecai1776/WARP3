# WARP3/projects/master/tests/test_nest.py
#
# ============================================================================
#  Pathway   : WARP3/projects/master/tests/test_nest.py
#  Used by   : pytest; the gate's proof runner.
#  Uses      : projects/master/nest.py. Stdlib otherwise.
#  Description:
#    The nest held to the two claims the whole design rests on: every size
#    together costs what the largest costs alone, and moving between sizes
#    costs nothing — which is what makes "grow only when proven necessary" a
#    proof burden anybody can actually meet.
#  User intention (Andrew, 2026-08-31):
#    As small as possible, given room only when it has been proven it cannot
#    manage with what it has.
# ============================================================================
from __future__ import annotations

import pytest

import nest


def test_every_size_together_costs_what_the_largest_costs_alone():
    """THE FIRST CLAIM, AND IT IS A NUMBER RATHER THAN AN ADJECTIVE.

    Intention: this is the property the shape was chosen for, so it is asserted
    rather than described. Levels that were merely ordered by size would cost
    the SUM of their sizes, and the difference does not surface until a machine
    runs out of memory.
    """
    built = nest.build(64, levels=4)
    assert nest.footprint(built) == built.largest.parameters
    assert nest.footprint(built) < nest.footprint_if_separate(built)
    reading = nest.describe(built)
    assert reading["saved"] > 0
    assert reading["footprint"] == nest.footprint(built)


def test_moving_between_sizes_costs_nothing_which_is_the_whole_argument():
    """THE SECOND CLAIM, AND THE REASON FOR THE SHAPE.

    Intention: nobody can cheaply prove a negative about capacity. Under
    irreversible growth, being wrong about "it cannot manage at this size" is
    permanent, which makes the proof burden unmeetable in practice. A larger
    slice is a wider read of weights already resident, so the decision can be
    taken back on the next observation.
    """
    built = nest.build(64, levels=4)
    for lower in range(4):
        for upper in range(4):
            assert nest.cost_to_change(built, lower, upper) == 0
    with pytest.raises(nest.NotNested):
        nest.cost_to_change(built, 0, 99)


def test_each_level_actually_contains_the_one_below_it():
    """Intention: the memory claim depends on the levels being prefixes of one
    another, so it is checked rather than assumed. An assumption cannot be
    tested and this one carries the whole design."""
    built = nest.build(32, levels=5)
    for lower in range(5):
        for upper in range(lower, 5):
            assert nest.contains(built, lower, upper) is True
        for upper in range(lower):
            assert nest.contains(built, lower, upper) is False


def test_levels_that_are_merely_ordered_are_refused():
    """Intention: two models that happen to differ in size are not a nest, and
    the difference is exactly the memory claim. Refused at construction, where
    it can still be fixed."""
    with pytest.raises(nest.NotNested):
        nest.validate(nest.Nest(levels=(nest.Level(0, 64), nest.Level(1, 64))))
    with pytest.raises(nest.NotNested):
        nest.validate(nest.Nest(levels=(nest.Level(0, 128), nest.Level(1, 64))))
    with pytest.raises(nest.NotNested):
        nest.validate(nest.Nest(levels=(nest.Level(0, 32), nest.Level(2, 64))))
    with pytest.raises(nest.NotNested):
        nest.validate(nest.Nest(levels=()))
    with pytest.raises(nest.NotNested):
        nest.validate(nest.Nest(levels=(nest.Level(1, 32),)))


def test_the_smallest_slice_is_the_model_and_not_a_fraction_of_one():
    """Intention: everything above the smallest is nesting OUTWARD. That is
    what makes the smallest honest — it runs on its own, without the rest being
    present, which is what "as low a form as possible" has to mean."""
    built = nest.build(48, levels=3)
    assert built.smallest.index == nest.SMALLEST
    assert built.smallest.width == 48
    alone = nest.build(48, levels=1)
    assert nest.footprint(alone) == nest.footprint_if_separate(alone)
    assert nest.describe(alone)["saved"] == 0, "one level saves nothing, and says so"


def test_asking_for_more_than_there_is_gets_the_most_there_is():
    """Intention: the selector's job is to say "more" and the nest's job is to
    say how much more there is. Clamping rather than raising keeps that
    division of labour, and the selector already reports when it has run out."""
    built = nest.build(64, levels=3)
    assert nest.level_at(built, 99).index == 2
    assert nest.level_at(built, -5).index == 0
    assert nest.level_at(built, 1).width == 128


def test_a_nest_cannot_be_built_out_of_nothing():
    """Intention: zero levels and a zero-width base are both somebody's
    arithmetic having gone wrong upstream, and they should find out here rather
    than from a model that trains and learns nothing."""
    with pytest.raises(nest.NotNested):
        nest.build(64, levels=0)
    with pytest.raises(nest.NotNested):
        nest.build(0, levels=3)
    # A widening below two would make neighbouring levels the same size.
    assert nest.build(64, levels=3, widening=1).levels[1].width > 64
