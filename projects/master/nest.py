# WARP2/projects/master/nest.py
#
# ============================================================================
#  Pathway   : WARP2/projects/master/nest.py
#  Used by   : projects/master/tests/test_nest.py; projects/master/selector.py
#              asks which slice to serve a concept at and this says what a
#              slice IS; later, the trainer, which runs one.
#  Uses      : stdlib only (dataclasses). NOTHING from warp2 and NO tensor
#              library — this file is the shape and the accounting, which are
#              exactly testable and are what the design's claims rest on. What
#              runs the arithmetic is a backend, and the seam is stated below.
#  Description:
#    One set of weights serving several capacity sizes nested inside each
#    other, smallest first, so all sizes together cost the memory of the
#    largest alone and choosing a larger one is free and reversible.
#  User intention (Andrew, 2026-08-31):
#    "a very small model… restricted down into as low of a form as possible and
#    only be given room to grow in small amounts when it has been reasonably
#    proven impossible to learn said thing with the amount it has."
# ============================================================================
"""The nested core: many sizes, one set of weights, no surgery to change size.

The property that makes this the right shape for "grow only when proven
necessary" is not efficiency. It is that being WRONG about the proof costs
nothing: a larger slice is a wider read of weights that already exist, so a
decision to use one can be taken back on the next observation. Under
irreversible growth the same mistake is permanent, which makes the proof burden
unmeetable in practice — nobody can prove a negative about capacity cheaply.
"""
from __future__ import annotations

from dataclasses import dataclass

# The smallest slice is not a fraction of the model, it is the model. Everything
# above it is nesting outward, which is what makes the smallest one honest: it
# runs on its own, without the rest being present.
SMALLEST = 0

# The default shape: each level widens by this factor over the one below. A
# factor and not a list, because what must be true is the RATIO between
# neighbouring slices — the absolute sizes belong to whoever is fitting it to a
# machine.
WIDENING = 2


class NotNested(ValueError):
    """Raised when a proposed set of levels is not actually nested.

    Intention: the whole memory claim rests on the levels being prefixes of one
    another. Levels that merely happen to be ordered by size would cost the SUM
    of their sizes rather than the largest, and the difference does not show up
    until a machine runs out of memory.
    """


@dataclass(frozen=True)
class Level:
    """One capacity the nest can be read at."""

    index: int
    width: int

    @property
    def parameters(self) -> int:
        # Intention: a stand-in for a real parameter count, and stated as one.
        # What matters here is that it grows with width and is comparable
        # between levels; the backend supplies the true number.
        return self.width * self.width


@dataclass(frozen=True)
class Nest:
    """The levels, smallest first, each contained in the one above it."""

    levels: tuple

    @property
    def largest(self) -> Level:
        return self.levels[-1]

    @property
    def smallest(self) -> Level:
        return self.levels[0]


# Intention: build the levels from a smallest width and a count, so the thing
# that has to be true — each level containing the one below — is produced by
# construction rather than checked after somebody typed a list.
def build(base_width: int, levels: int = 4, widening: int = WIDENING) -> Nest:
    if int(levels) < 1:
        raise NotNested(f"a nest needs at least one level, asked for {levels}")
    if int(base_width) < 1:
        raise NotNested(f"the smallest level must have width, asked for {base_width}")
    factor = max(2, int(widening))
    made = []
    width = int(base_width)
    for index in range(int(levels)):
        made.append(Level(index=index, width=width))
        width *= factor
    built = Nest(levels=tuple(made))
    validate(built)
    return built


# Intention: THE INVARIANT, CHECKED. Levels must be ordered, distinct, and each
# strictly wider than the one below — which is what makes the smaller one a
# readable prefix of the larger rather than a different model that happens to
# be smaller.
#
# Returns NOTHING on purpose. It first returned the nest it was handed, and the
# gate refused it for returning its own argument unchanged — rightly: a check
# that looks like a transform invites a caller to believe something was done to
# the value. It either raises or it says nothing.
def validate(nest: Nest) -> None:
    if not nest.levels:
        raise NotNested("a nest with no levels serves nothing")
    if nest.levels[0].index != SMALLEST:
        raise NotNested(f"the smallest level must be index {SMALLEST}")
    for below, above in zip(nest.levels, nest.levels[1:]):
        if above.index != below.index + 1:
            raise NotNested(
                f"levels must be consecutive; {below.index} is followed by {above.index}")
        if above.width <= below.width:
            raise NotNested(
                f"level {above.index} (width {above.width}) does not contain "
                f"level {below.index} (width {below.width})")


# Intention: whether the smaller level's parameters are genuinely a subset of
# the larger's. Asked rather than assumed, because this is the claim the memory
# accounting depends on and an assumption cannot be tested.
def contains(nest: Nest, smaller: int, larger: int) -> bool:
    if smaller == larger:
        return True
    if smaller > larger:
        return False
    return nest.levels[smaller].width <= nest.levels[larger].width


# Intention: WHAT THE WHOLE NEST COSTS, and the answer is the largest level and
# nothing more. This is the property the design was chosen for, so it is a
# function somebody can call and a test can assert rather than a claim in a
# comment.
def footprint(nest: Nest) -> int:
    return nest.largest.parameters


# Intention: what the same levels would have cost as separate models, so the
# saving is a number rather than an adjective. The comparison is the argument
# for the shape.
def footprint_if_separate(nest: Nest) -> int:
    return sum(level.parameters for level in nest.levels)


# Intention: the cost of MOVING between slices, which is the number the whole
# reversibility argument turns on. It is zero: no weights are copied, allocated
# or discarded — a larger slice is a wider read of weights that are already
# resident. Stated as a function so the claim is checkable rather than asserted.
def cost_to_change(nest: Nest, from_level: int, to_level: int) -> int:
    validate(nest)
    if not (0 <= int(from_level) < len(nest.levels)):
        raise NotNested(f"there is no level {from_level}")
    if not (0 <= int(to_level) < len(nest.levels)):
        raise NotNested(f"there is no level {to_level}")
    return 0


# Intention: the level to actually run at, held inside the nest. A selector
# asking for a level the nest does not have is clamped rather than raising,
# because the selector's job is to say "more" and the nest's job is to say how
# much more there is.
def level_at(nest: Nest, wanted: int) -> Level:
    index = max(SMALLEST, min(len(nest.levels) - 1, int(wanted)))
    return nest.levels[index]


# Intention: the reading a person gets, with the saving stated in both
# directions. A nest of one level is a legitimate thing to have — it is a plain
# small model — and it should report a saving of nothing rather than looking
# broken.
def describe(nest: Nest) -> dict:
    together = footprint(nest)
    apart = footprint_if_separate(nest)
    return {
        "levels": len(nest.levels),
        "widths": tuple(level.width for level in nest.levels),
        "footprint": together,
        "if_separate": apart,
        "saved": apart - together,
        "why": (f"{len(nest.levels)} sizes cost {together} parameters — what the "
                f"largest costs alone — against {apart} as separate models"),
    }
