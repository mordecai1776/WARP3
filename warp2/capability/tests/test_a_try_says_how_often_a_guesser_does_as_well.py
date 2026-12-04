# WARP3/warp2/capability/tests/test_a_try_says_how_often_a_guesser_does_as_well.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/capability/tests/test_a_try_says_how_often_a_guesser_does_as_well.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/capability/{by_chance,trial,notes}.py.
#  Description:
#    The chance that answering at the guessing rate gets at least a score is worked out exactly: a coin gets 2 or
#    more of 2 a quarter of the time, any score at least none always, all of many almost never; the two scores
#    read on 2026-12-03 (5 of 20 against 40%, 10 of 20 against 50%) come out as luck. A count that is not a count
#    and a rate that is not a share are refused. And a real try carries the number in its note and in its words.
#  User intention (Andrew, 2026-12-03 16:03): "anything we can do to make thing better" - (16:16) "keep going".
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from warp2.capability import by_chance  # noqa: E402
from warp2.capability.notes import TaskNotes  # noqa: E402
from warp2.capability.trial import EyeTrial  # noqa: E402


def test_the_chance_is_worked_out_exactly():
    assert by_chance.at_least_this_well(2, 2, 0.5) == pytest.approx(0.25)
    assert by_chance.at_least_this_well(1, 2, 0.5) == pytest.approx(0.75)
    assert by_chance.at_least_this_well(0, 20, 0.4) == pytest.approx(1.0)
    assert by_chance.at_least_this_well(20, 20, 0.5) == pytest.approx(0.5 ** 20)


def test_the_two_scores_read_that_day_are_what_luck_gives():
    # Intention: 25% of 20 against 40% for guessing - a guesser nearly always does this well.
    assert by_chance.at_least_this_well(5, 20, 0.4) > 0.9
    # Intention: 50% of 20 against 50% - a guesser does this well more often than not.
    assert 0.5 < by_chance.at_least_this_well(10, 20, 0.5) < 0.7
    # Intention: and a score that is not luck reads as one - 18 of 20 against 50%.
    assert by_chance.at_least_this_well(18, 20, 0.5) < 0.001
    assert by_chance.said(10, 20, 0.5) == "a guesser gets 10 or more of 20 right 59% of the time"


def test_a_count_that_is_not_a_count_and_a_rate_that_is_not_a_share_are_refused():
    with pytest.raises(ValueError):
        by_chance.at_least_this_well(21, 20, 0.5)
    with pytest.raises(ValueError):
        by_chance.at_least_this_well(-1, 20, 0.5)
    with pytest.raises(ValueError):
        by_chance.at_least_this_well(5, 20, 1.5)


class _Rows:
    """Intention: twenty short texts, two kinds."""

    def read(self, dataset, wanted, seed):
        rows = [{"sentence": f"good {i}" if i % 2 else f"bad {i}", "label": i % 2} for i in range(20)]
        return {"features": [{"name": "sentence", "type": {"_type": "Value", "dtype": "string"}},
                             {"name": "label", "type": {"_type": "ClassLabel", "names": ["bad", "good"]}}],
                "rows": rows, "split": "default/train"}


class _RightBook:
    """Intention: a book that reads every unseen example right."""

    def learn(self, part, x, y, classes, kind):
        return {}

    def read(self, part, x):
        return [{"good": 1.0, "bad": 0.0} if "good" in row[0]["says"] else {"good": 0.0, "bad": 1.0} for row in x]

    def save(self):
        pass


def test_a_try_carries_the_number_in_its_note_and_in_its_words(tmp_path):
    note = EyeTrial(tmp_path, TaskNotes(tmp_path), rows=_Rows(), book=_RightBook()).run(
        {"id": "text-classification"}, "d", 20, 1)
    assert note["right"] == 1.0 and note["unseen"] == 4
    assert note["by_chance"] == round(by_chance.at_least_this_well(4, 4, note["guessing"]), 4)
    assert "a guesser gets 4 or more of 4 right" in note["said"]
