# WARP3/projects/pop_growth_lab/tests/test_a_raw_concept_reads_its_modality_concepts.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/tests/test_a_raw_concept_reads_its_modality_concepts.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : lab/stacked.py (RawPair, raw_inputs, one_right, every_set, NAMES); torch.
#  Description:
#    The raw concept's pair reads only the modality concepts' answers and which modalities are there. Given one
#    modality whose answers are right and others that are noise, it learns to lean on the right one and still answers
#    from what is there when that one is missing; a modality not there reads as nought; every set of modalities is
#    each one alone up to all of them.
#  User intention (Andrew, 2026-12-07 16:14): modality concepts feeding a higher pair for the raw concept.
# ============================================================================
from __future__ import annotations

import torch

from pop_growth_lab.lab.stacked import NAMES, RawPair, every_set, one_right, raw_inputs


def _said(count: int, seed: int):
    """Intention: instances whose first modality answers right (sign of the truth) and the rest noise."""
    draw = torch.Generator().manual_seed(seed)
    is_it = torch.rand(count, generator=draw) < 0.5
    said = torch.randn(count, len(NAMES), generator=draw)
    said[:, 0] = torch.where(is_it, 1.0, -1.0) * (1 + torch.rand(count, generator=draw))
    return said, is_it


def test_every_set_is_each_alone_up_to_all():
    """Intention: 2^n - 1 sets, the smallest one modality, the largest all of them."""
    sets = every_set()
    assert len(sets) == 2 ** len(NAMES) - 1 and len(sets[0]) == 1 and len(sets[-1]) == len(NAMES)


def test_a_modality_not_there_reads_as_nought():
    """Intention: answers of modalities not there are nought; the "there" half marks the set."""
    said = torch.ones(2, len(NAMES))
    rows = raw_inputs(said, (1,))
    assert rows[:, :len(NAMES)].tolist() == [[0.0, 1.0, 0.0, 0.0]] * 2
    assert rows[:, len(NAMES):].tolist() == [[0.0, 1.0, 0.0, 0.0]] * 2


def test_the_raw_pair_leans_on_the_modality_that_is_right():
    """Intention: with the right modality there it is right nearly always - better than averaging every answer;
    with it alone it is right as well."""
    said, is_it = _said(400, 1)
    raw = RawPair()
    raw.teach(said, is_it)
    held, held_is = _said(400, 2)
    every = tuple(range(len(NAMES)))
    assert raw.right(held, held_is, every) > 0.95
    assert raw.right(held, held_is, (0,)) > 0.95
    assert raw.right(held, held_is, every) > one_right(held, held_is, every)
