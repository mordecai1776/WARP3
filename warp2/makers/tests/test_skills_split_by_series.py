# WARP3/warp2/makers/tests/test_skills_split_by_series.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/makers/tests/test_skills_split_by_series.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/makers/skills.py, warp2/make/eye_lessons.py (its source).
#  Description:
#    A skill whose ruler changed (the judge's guesses: asides on before 2491,
#    measure-only since) stands on its newest series alone; the older rows
#    stay in the table unchanged. A skill with no series stands as before.
#  User intention (Andrew, standing): "temperatures, not solid bars"; keep
#    everything. Muse 2860 (her view): split the skills table by series.
#    BUILD_LOG 2494.
# ============================================================================
from __future__ import annotations

from pathlib import Path

from warp2.makers.skills import SkillBook, note_skill, ranked


def test_a_new_series_is_not_mixed_with_the_old(tmp_path):
    """Intention: old asides-on scores of 1.0 do not lift the measure-only level, nor read as progress."""
    book = SkillBook(tmp_path)
    for at in range(4):
        book.add("judge: task", "judge", 1.0, at=float(at))
    note_skill(tmp_path, "judge: task", "judge", 0.25, "new ruler", series="measure_only_since_2491")
    row = {r["skill"]: r for r in ranked(tmp_path)}["judge: task"]
    assert row["level"] == 0.25 and row["progress"] is None
    assert row["series"] == "measure_only_since_2491" and row["earlier_series_tries"] == 4
    assert len(book.rows()) == 5 and "series" not in book.rows()[0]


def test_a_skill_with_no_series_stands_as_before(tmp_path):
    """Intention: nothing changes for skills that never changed their ruler."""
    book = SkillBook(tmp_path)
    for at, score in enumerate((0.2, 0.2, 0.6, 0.6)):
        book.add("code: a", "code", score, at=float(at))
    row = ranked(tmp_path, now=4.0)[0]
    assert row["level"] == 0.6 and row["tries"] == 4 and row["earlier_series_tries"] == 0 and row["series"] == ""


def test_the_judge_writes_its_series_into_the_table():
    """Intention: eye_lessons hands its series to note_skill."""
    src = (Path(__file__).resolve().parents[2] / "make" / "eye_lessons.py").read_text(encoding="utf-8")
    assert 'new stages right", series=GUESS_SERIES)' in src
