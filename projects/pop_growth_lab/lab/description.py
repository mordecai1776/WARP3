# WARP3/projects/pop_growth_lab/lab/description.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/description.py
#  Used by   : lab/divide.py, lab/divide_run.py, tests.
#  Uses      : stdlib math.
#  Description:
#    THE ONE MEASURE EVERYTHING FALLS BACK TO: DESCRIPTION LENGTH. The bits it takes to say what was learned:
#      the data given the model - the bits each answer still costs (the loss, in bits) times the pieces taught;
#      the model               - each weight in use costs half the bits it takes to count the pieces
#                                ((1/2) log2 of how many), the usual two-part form.
#    A change (a part divided out, two parts merged, a subgroup split) is kept when the total falls. A part that
#    several concepts use is counted ONCE - which is how a shared lower concept pays for itself. With few pieces
#    a weight is dear against what it saves, so little is divided; as pieces come in more pays - the settling
#    Andrew described, with no number set. (Research: project doc claude/concepts_use_concepts_plan_2026_11_27.md.
#    Its caution is kept: this form can favour too few parts on few pieces, so every result is also given as
#    how right on pieces never shown, weights and work.)
#  User intention (Andrew, 2026-11-27 20:11): "there should be some math we can fall all of this back to and get
#    a defined way to do all of this best."
# ============================================================================
"""Bits to say the model plus bits to say the data given it."""
from __future__ import annotations

import math


def model_bits(weights: float, pieces: int) -> float:
    """Intention: what the weights in use cost to say - half the bits it takes to count the pieces, for each."""
    return float(weights) * 0.5 * math.log2(max(int(pieces), 2))


def data_bits(bits_each: float, pieces: int) -> float:
    """Intention: what the answers still cost to say given the model."""
    return float(bits_each) * int(pieces)


def description_bits(bits_each: float, weights: float, pieces: int) -> float:
    """Intention: the whole - the model and the data given it."""
    return model_bits(weights, pieces) + data_bits(bits_each, pieces)


def whole_bits(parts: list, pieces: int) -> float:
    """Intention: several concepts together, each (the bits an answer costs, its weights, its name) - every
    concept's answers are paid for, but a concept's weights are counted once however many times it is named
    (a lower concept used in many places)."""
    seen, total = set(), 0.0
    for bits_each, weights, name in parts:
        if name not in seen:
            seen.add(name)
            total += model_bits(weights, pieces)
    return total + sum(data_bits(bits_each, pieces) for bits_each, _weights, _name in parts if bits_each is not None)
