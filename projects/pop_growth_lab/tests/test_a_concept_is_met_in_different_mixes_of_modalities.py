# WARP3/projects/pop_growth_lab/tests/test_a_concept_is_met_in_different_mixes_of_modalities.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/tests/test_a_concept_is_met_in_different_mixes_of_modalities.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : pop_growth_lab/lab (modalities, concept_world, mix_run).
#  Description:
#    A concept's taught pieces follow the mix of modalities asked for - smoothly, not in blocks, a modality at
#    nought never taught - while the pieces never shown are spread over every modality, so the concept is read
#    in each one apart, also in one it never met. The run covers even, each alone, each two, and each mostly.
#  User intention (Andrew, 2026-11-27 20:27): "we need to account for concepts being in different amounts and
#    combinations of modalities."
# ============================================================================
"""Mixes of modalities: followed smoothly when teaching, read apart when measuring."""
from __future__ import annotations

import pytest

torch = pytest.importorskip("torch")

from pop_growth_lab.lab.concept_world import concept
from pop_growth_lab.lab.modalities import MODALITIES, in_turn, right_by_modality


def test_pieces_follow_the_shares_smoothly():
    got = in_turn(40, {"text": 4.0, "picture": 1.0, "sound samples": 1.0, "volume": 1.0, "left out": 0.0})
    assert got.count("text") == 23 and got.count("picture") in (5, 6) and "left out" not in got
    for start in range(0, 40, 8):                                   # any stretch holds the mix - no block of one modality
        assert 3 <= got[start:start + 8].count("text") <= 6
    assert set(in_turn(9, {"text": 1.0})) == {"text"} and len(in_turn(0, {"text": 1.0})) == 0


def test_a_mix_is_in_the_name_the_taught_pieces_follow_it_and_the_unseen_cover_every_modality():
    plain = concept("corner", pool=16)
    one = concept("corner", pool=16, mix={"text": 1.0})
    two = concept("corner", pool=16, mix={"picture": 1.0, "volume": 3.0})
    assert plain.name == "corner/concept" and one.name == "corner/concept[text:1]" and two.name == "corner/concept[picture:1,volume:3]"
    assert set(plain.pieces(1, True)[2]) == set(MODALITIES)
    assert set(one.pieces(1, True)[2]) == {"text"}
    by = two.pieces(1, True)[2]
    assert set(by) == {"picture", "volume"} and by.count("volume") == 12
    for task in (plain, one, two):                                 # what is never shown is always every modality, evenly
        held = task.pieces(1, False)[2]
        assert set(held) == set(MODALITIES) and all(held.count(m) == 1 for m in MODALITIES)
    assert torch.equal(one.pieces(1, True)[1], plain.pieces(1, True)[1])          # the same answers whatever the mix
    with pytest.raises(ValueError):
        concept("corner", pool=16, mix={"text": 0.0})


def test_the_run_reads_each_modality_apart_and_marks_the_ones_never_taught():
    from pop_growth_lab.lab import mix_run
    assert len(mix_run.mixes()) == 1 + 4 + 6 + 4
    said = []
    rows = mix_run.main(24.0, 1, concepts=("corner",), say=said.append, pool=16, only=("even", "only text", "mostly picture"))
    assert [row["mix"] for row in rows] == ["even", "only text", "mostly picture"]
    assert all(set(row["by_modality"]) == set(MODALITIES) and row["weights"] > 0 for row in rows)
    text = "\n".join(str(line) for line in said)
    line = next(l for l in text.splitlines() if l.startswith("| corner | only text |"))
    assert line.count("*") == 3 and "never taught" in text                       # three modalities it never met, each marked
