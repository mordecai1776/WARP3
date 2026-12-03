# WARP3/projects/pop_growth_lab/tests/test_a_change_of_structure_is_kept_when_as_right_for_fewer_weights.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/tests/test_a_change_of_structure_is_kept_when_as_right_for_fewer_weights.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : pop_growth_lab/lab/judge.py.
#  Description:
#    As right means not below by more than the reading's own noise - wider on fewer rows; a change pays only
#    when it is as right AND uses fewer weights; fewer weights never make up for answers that are not as right.
#  User intention (Andrew, 2026-11-27 17:31): "a continuing better and more accurate score with less resources".
# ============================================================================
"""The fair measure for changes of structure."""
from __future__ import annotations

import pytest

pytest.importorskip("torch")

from pop_growth_lab.lab.judge import as_right, pays


def test_as_right_is_by_the_readings_own_noise_which_is_wider_on_fewer_rows():
    assert as_right(0.90, 0.90, 256) and as_right(0.95, 0.90, 256) and as_right(0.89, 0.90, 256)
    assert not as_right(0.75, 0.90, 256)                      # far below
    assert as_right(0.85, 0.90, 16) and not as_right(0.85, 0.90, 10000)   # the same gap: inside the noise of 16 rows, far outside 10,000


def test_a_change_pays_only_when_as_right_and_fewer_weights_and_weights_never_buy_wrong_answers():
    assert pays(0.90, 0.90, 256, 900, 1000)
    assert not pays(0.90, 0.90, 256, 1000, 1000) and not pays(0.90, 0.90, 256, 1100, 1000)
    assert not pays(0.54, 0.90, 256, 10, 100000)              # two different concepts are not merged for any saving
