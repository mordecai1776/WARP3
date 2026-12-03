# WARP3/projects/behemoth_eye/eye/held_small/patterns/tests/test_patterns_keep_less_and_give_every_value_back.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/patterns/tests/test_patterns_keep_less_and_give_every_value_back.py
#  Used by   : pytest.
#  Uses      : eye/held_small/patterns/{table,ordered,own_width,sizes,
#              same_parts,grouped_values,lines,near_parts,found,finder}.py;
#              numpy.
#  Description:
#    Proves:
#      - whole numbers kept each at the width it needs come back exactly,
#        and `size` is the size packing takes, for every width;
#      - float values as ordered whole numbers come back bit for bit
#        (-0.0, infinities, the smallest and largest values) and keep the
#        order of the values; half precision too;
#      - each base pattern gives every value back to the bit - the same
#        part in many places, a set of grouped bases + differences (with
#        infinities, -0.0 and values far finer than their group), each part
#        from a near part;
#      - a part takes a near part as its base only when that leaves less to
#        keep, and only a part before it in the table;
#      - the finder keeps a table smaller only when that is smaller, gives
#        every value back, keeps a table with nothing to find as it is, and
#        ends of its own accord; given no time, it keeps the table as it is;
#      - a table of places is never read as values that lie together;
#      - the same-part and near-part readings count the tables the pattern
#        makes as they would be kept (BUILD_LOG 1616c, 1617c);
#      - a set of grouped bases keeps none of the tables it made on the
#        table it read (BUILD_LOG 1615c: they took a look past 6 GB);
#      - a reading by the book's present forms never counts the form the
#        book does not have yet.
#  User intention (Andrew, 2026-11-13 15:48-16:45): bases and differences,
#    at the node level and in clusters, done again until nothing gains; "the
#    method is just the base we will start with". BUILD_LOG 1611c.
# ============================================================================
"""Patterns keep less and give every value back."""
from __future__ import annotations

import numpy as np
import pytest

from projects.behemoth_eye.eye.held_small.patterns import own_width
from projects.behemoth_eye.eye.held_small.patterns.finder import PatternFinder, base_patterns
from projects.behemoth_eye.eye.held_small.patterns.grouped_values import GroupedValues
from projects.behemoth_eye.eye.held_small.patterns.near_parts import NearParts
from projects.behemoth_eye.eye.held_small.patterns.ordered import ordered, unordered
from projects.behemoth_eye.eye.held_small.patterns.same_parts import SameParts
from projects.behemoth_eye.eye.held_small.patterns.sizes import Sizes
from projects.behemoth_eye.eye.held_small.patterns.table import NUMBERS, VALUES, Table


def _same_bits(a, b) -> bool:
    """Intention: the same values bit for bit (so -0.0 is not 0.0, and an infinity is itself)."""
    a, b = np.asarray(a), np.asarray(b)
    if a.dtype == np.float32 or b.dtype == np.float32:
        return a.shape == b.shape and np.array_equal(np.asarray(a, np.float32).view(np.uint32), np.asarray(b, np.float32).view(np.uint32))
    return np.array_equal(a, b)


def _awkward(rows: int, columns: int, seed: int = 3) -> np.ndarray:
    """Intention: float values with the hard cases in them - nought both ways, infinities, huge and tiny values."""
    chance = np.random.default_rng(seed)
    values = chance.normal(size=(rows, columns)).astype(np.float32)
    values[0, :6] = [0.0, -0.0, np.inf, -np.inf, 3.4e38, 1e-45]
    values[1, :3] = [4.58e8, -1e-40, 1e-30]
    return values


def _drifting(rows: int = 600, columns: int = 64, seed: int = 2) -> np.ndarray:
    """Intention: parts that drift a little from a few shared ones - near but not equal, as the Eye's rows are."""
    chance = np.random.default_rng(seed)
    shared = chance.normal(size=(30, columns)).astype(np.float32)
    shared[chance.random((30, columns)) < 0.3] = 0.0          # the noughts belong to the shared part, as a place's tags do
    return (shared[chance.integers(0, 30, rows)] * (1 + chance.normal(size=(rows, columns)) * 1e-5)).astype(np.float32)


@pytest.mark.parametrize("numbers", [
    np.zeros(0, dtype=np.int64), np.zeros(9, dtype=np.int64), np.arange(-5, 300),
    np.array([-2**62, 2**62, 0, 1, 255, 256, 65535, 65536, 2**24]),
    (np.random.default_rng(0).integers(0, 2**40, 777) * (np.random.default_rng(1).random(777) < 0.1)),
])
def test_whole_numbers_at_their_own_width_come_back_and_their_size_is_known(numbers):
    """Intention: packed and back exactly; the size said before is the size made."""
    packed = own_width.pack(numbers)
    assert len(packed) == own_width.size(numbers)
    assert np.array_equal(own_width.unpack(packed), np.asarray(numbers, dtype=np.int64).ravel())


def test_float_values_as_ordered_numbers_come_back_bit_for_bit_and_keep_their_order():
    """Intention: one for one both ways, and a larger value is a larger number."""
    values = np.array([0.0, -0.0, 1.0, -1.0, np.inf, -np.inf, 1e-45, -1e-45, 3.4e38, 4.58e8], dtype=np.float32)
    numbers = ordered(values)
    assert _same_bits(unordered(numbers), values)
    assert (np.diff(values[np.argsort(numbers)].astype(np.float64)) >= 0).all()
    assert numbers[1] == -1 and numbers[0] == 0
    halves = np.random.default_rng(4).normal(size=300).astype(np.float16)
    assert np.array_equal(unordered(ordered(halves), 2).view(np.uint16), halves.view(np.uint16))


def test_the_same_part_in_many_places_gives_every_value_back():
    """Intention: rows made of a few parts, kept as the parts once each and their places - and back."""
    chance = np.random.default_rng(5)
    pieces = chance.normal(size=(12, 8)).astype(np.float32)
    rows = np.concatenate([pieces[chance.integers(0, 12, 400)] for _ in range(4)], axis=1)
    table, pattern = Table(VALUES, rows, "rows"), SameParts()
    made = pattern.make(table, 8)
    assert made[0].rows.shape == (12, 8) and made[1].places
    assert _same_bits(pattern.back([m.rows for m in made], table, 8), rows)
    assert min(pattern.readings(table, Sizes())) < (Sizes().as_it_is(table), 0)


@pytest.mark.parametrize("kind", [VALUES, NUMBERS])
def test_a_set_of_grouped_bases_gives_every_value_back_at_every_step(kind):
    """Intention: every point of resolution read gives back every value - the hard values too."""
    rows = _awkward(50, 16) if kind == VALUES else np.random.default_rng(6).integers(-50_000, 50_000, (50, 16))
    table, pattern = Table(kind, rows, "values"), GroupedValues()
    steps = pattern.steps(table)
    assert steps
    for step in steps + [steps[0] + 9, steps[-1] - 9]:
        made = pattern.make(table, step)
        assert made[1].rows.shape[1] == 1 and made[0].rows.shape == rows.shape
        assert _same_bits(pattern.back([m.rows for m in made], table, step), table.rows)


def test_a_set_of_grouped_bases_keeps_none_of_the_tables_it_made():
    """Intention (BUILD_LOG 1615c): every step read and made leaves the table it read holding only its readings -
    holding three tables the size of the table for every step took a look at the Eye's tags rows past 6 GB."""
    table, pattern = Table(VALUES, _awkward(50, 16), "values"), GroupedValues()
    for _size, step in pattern.readings(table, Sizes()):
        pattern.make(table, step)
    held = [value for value in table.read.values() if isinstance(value, list) and value and isinstance(value[0], Table)]
    assert held == []


def test_the_same_part_reading_counts_the_tables_it_makes_as_they_would_be_kept():
    """Intention (BUILD_LOG 1616c): the reading is the parts made, as they are, and their places at the least one more
    step takes - so a path whose places shrink again is read at what it comes to, not twice that."""
    chance = np.random.default_rng(16)
    pieces = chance.normal(size=(12, 4)).astype(np.float32)
    rows = np.concatenate([pieces[chance.integers(0, 12, 400)] for _ in range(8)], axis=1)
    rows = np.concatenate([rows, rows, rows], axis=0)              # the places repeat too
    table, pattern, sizes = Table(VALUES, rows, "rows"), SameParts(), Sizes()
    for size, width in pattern.readings(table, sizes):
        parts, places = pattern.make(table, width)
        assert size == sizes.as_it_is(parts) + sizes.in_one_step(places)
    assert min(pattern.readings(table, sizes))[0] < min(sizes.as_parts(table, w) for w in table.cuts())


def test_the_near_part_reading_counts_the_tables_it_makes_as_they_would_be_kept():
    """Intention (BUILD_LOG 1617c): the reading is the three tables the pattern makes, each at the least one more step
    takes it - one measure for every path the finder weighs."""
    table, pattern, sizes = Table(VALUES, _drifting(), "drifting"), NearParts(), Sizes()
    (size, how), = pattern.readings(table, sizes)
    assert size == sum(sizes.in_one_step(made) for made in pattern.make(table, how))
    assert size < sizes.as_it_is(table)


def test_a_part_leans_on_a_near_part_only_when_that_gains_and_only_on_one_before_it():
    """Intention: near parts take bases and come back exactly; parts that are near nothing take none."""
    drift = _drifting()
    table, pattern = Table(VALUES, drift, "drifting"), NearParts()
    readings = pattern.readings(table, Sizes())
    assert readings and readings[0][0] < Sizes().as_it_is(table)
    base, _ = table.read["near"]
    leaning = np.flatnonzero(base >= 0)
    assert leaning.size > drift.shape[0] // 2 and (base[leaning] < leaning).all()
    made = pattern.make(table)
    assert _same_bits(pattern.back([m.rows for m in made], table), drift)
    noise = Table(VALUES, np.random.default_rng(7).normal(size=(300, 64)).astype(np.float32), "noise")
    assert pattern.readings(noise, Sizes()) == []


def test_the_finder_keeps_less_only_when_it_is_less_gives_every_value_back_and_ends():
    """Intention: on drifting parts it finds a smaller way and every value comes back; on noise it keeps the table as
    it is; given no time it keeps the table as it is."""
    drift = _drifting()
    found = PatternFinder().find(Table(VALUES, drift, "drifting"))
    assert found.size < found.as_it_is and found.pattern is not None and found.steps() >= 1
    assert _same_bits(found.back(), drift)
    assert all(line.strip() for line in found.said())
    noise = np.random.default_rng(8).normal(size=(200, 32)).astype(np.float32)
    plain = PatternFinder().find(Table(VALUES, noise, "noise"))
    assert plain.pattern is None and plain.size == plain.as_it_is and _same_bits(plain.back(), noise)
    rushed = PatternFinder(seconds=0.0).find(Table(VALUES, drift, "drifting"))
    assert rushed.pattern is None and _same_bits(rushed.back(), drift)


def test_the_finder_works_on_whole_numbers_and_on_the_hard_values():
    """Intention: a table of whole numbers with repeats, and float values with infinities and nought both ways."""
    chance = np.random.default_rng(9)
    numbers = chance.integers(0, 40, (400, 32)) * 1000 + chance.integers(0, 3, (400, 32))
    found = PatternFinder().find(Table(NUMBERS, numbers, "numbers"))
    assert found.size < found.as_it_is and np.array_equal(found.back(), numbers)
    awkward = np.concatenate([_awkward(40, 16), _awkward(40, 16)])
    found = PatternFinder().find(Table(VALUES, awkward, "awkward"))
    assert _same_bits(found.back(), awkward)


def test_places_are_never_read_as_values_that_lie_together():
    """Intention: which part stands where is a name, not a size - no grouped bases, no near parts for it."""
    places = Table(NUMBERS, np.random.default_rng(10).integers(0, 50, (300, 8)), "places", places=True)
    assert GroupedValues().readings(places, Sizes()) == [] and NearParts().readings(places, Sizes()) == []


def test_a_reading_by_the_books_present_forms_never_counts_the_new_form():
    """Intention: with own_width off, differences - mostly nought, some small, a few large - are measured only as the
    book would keep them; the new form, counted only when asked for, takes less (as measured on the Eye's rows)."""
    chance = np.random.default_rng(11)
    mixed = np.zeros((500, 16), dtype=np.int64)
    luck = chance.random((500, 16))
    mixed[luck < 0.15] = chance.integers(1, 200, int((luck < 0.15).sum()))
    mixed[luck < 0.05] = chance.integers(1 << 16, 1 << 20, int((luck < 0.05).sum()))
    with_new = Sizes(own_width=True).as_it_is(Table(NUMBERS, mixed, "mixed"))
    without = Sizes(own_width=False).as_it_is(Table(NUMBERS, mixed, "mixed"))
    assert with_new < without and with_new == 16 + own_width.size(mixed)
    assert len(base_patterns()) == 3
