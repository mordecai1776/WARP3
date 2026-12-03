# WARP3/projects/pop_growth_lab/tests/test_what_a_refined_pair_is_better_related_to.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/tests/test_what_a_refined_pair_is_better_related_to.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : pop_growth_lab/lab/relate.py.
#  Description:
#    "One answer" is the share of the commoner answer; a yardstick below it (or inside its noise) is not sound;
#    the strongest of the three is the one a gain is counted against; the table says each.
#  User intention (Andrew, 2026-11-28 00:41): "Do a measure of what is better to relate to".
# ============================================================================
"""Which yardstick a refined pair is better related to."""
from __future__ import annotations

import pytest

torch = pytest.importorskip("torch")

from pop_growth_lab.lab.relate import one_answer, related, table


def _row(own: float, fresh: float, refined: float | None) -> dict:
    ways = {"fresh from one node": {"right": fresh}, "taught on": {"right": refined if refined is not None else 0.0}}
    return {"pair": "eye:thing", "unseen_rows": 100, "as_it_is": {"right": own}, "ways": ways, "best": "taught on" if refined is not None else None}


def test_one_answer_is_the_share_of_the_commoner_answer():
    wanted = [torch.tensor([1.0, 0.0])] * 3 + [torch.tensor([0.0, 1.0])] * 7
    assert one_answer(wanted) == 0.7


def test_a_yardstick_below_one_answer_is_not_sound_and_the_strongest_is_what_a_gain_is_counted_against():
    weak = related(_row(own=0.39, fresh=0.77, refined=0.88), base=0.61)
    assert not weak["sound"]["as it is"] and weak["sound"]["fresh from one node"] and weak["strongest"] == "fresh from one node"
    assert weak["gain"]["as it is"] == pytest.approx(0.49) and weak["gain"]["fresh from one node"] == pytest.approx(0.11)
    inside = related(_row(own=0.63, fresh=0.62, refined=None), base=0.61)                 # two rows in a hundred above: inside the noise
    assert not inside["sound"]["as it is"] and inside["refined"] is None and inside["gain"]["as it is"] is None
    strong = related(_row(own=0.95, fresh=0.94, refined=0.95), base=0.60)
    assert strong["strongest"] == "as it is" and strong["sound"]["as it is"]
    said = table([weak, inside, strong])
    assert "| as it is | 2 of 3 | 1 of 3 |" in said and "(not sound)" in said and "Against the strongest" in said
