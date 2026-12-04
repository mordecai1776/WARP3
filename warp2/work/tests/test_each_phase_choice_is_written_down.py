# WARP3/warp2/work/tests/test_each_phase_choice_is_written_down.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/tests/test_each_phase_choice_is_written_down.py
#  Used by   : CHECK_FIXES.bat, pytest.
#  Uses      : warp2/work/phases.py (Phases, ChoiceRecord).
#  Description:
#    Each pass's phase choice is written down: the phases looked at, their
#    chance of being passed over, the draw, and which ran (BUILD_LOG 2176).
#  User intention: Andrew's standing grant (2026-10-16) to fix what is found;
#    the question is Grok-705 via Muse-2158 (a contact's suggestion, judged on
#    its merits): tell a training pause apart from a silent skip.
# ============================================================================
from __future__ import annotations

import json

from warp2.work.phases import ORDER, TRAINING, WORK, Phases


def test_every_choice_is_one_line_with_what_was_passed_over(tmp_path):
    """Intention: a pass writes one line; every phase passed over says its chance and draw; the last one ran."""
    phases = Phases(tmp_path)
    chosen = [phases.next(training_share=0.0) for _ in range(len(ORDER) * 2)]
    rows = [json.loads(line) for line in (tmp_path / "work" / "phase_choices.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(rows) == len(chosen)
    for row, phase in zip(rows, chosen):
        assert row["chosen"] == phase and row["training_share"] == 0.0
        assert row["looked"][-1]["phase"] == phase and not row["looked"][-1]["passed_over"]
        assert all(step["passed_over"] for step in row["looked"][:-1])
    # Intention (BUILD_LOG 2596; Andrew 2026-12-03 20:39: the Eye's training "should take priority"): training is
    # NEVER passed over, whatever its share, and the line says so; and it has every other turn.
    training = [s for r in rows for s in r["looked"] if s["phase"] == TRAINING]
    assert training and all(not s["passed_over"] and s["chance_passed_over"] == 0.0 for s in training)
    assert WORK in chosen and chosen[0] == TRAINING
    assert chosen.count(TRAINING) * 2 >= len(chosen), chosen


def test_a_record_that_cannot_be_written_never_stops_the_choice(tmp_path):
    """Intention: the record failing is said as False; the phase is still chosen."""
    from warp2.work.phases import ChoiceRecord
    blocker = tmp_path / "file"
    blocker.write_text("x", encoding="utf-8")
    assert ChoiceRecord(blocker).add(WORK, 0.5, []) is False
