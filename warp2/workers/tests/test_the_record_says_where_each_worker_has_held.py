# WARP3/warp2/workers/tests/test_the_record_says_where_each_worker_has_held.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/workers/tests/test_the_record_says_where_each_worker_has_held.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/workers/{entries,marks,standing}.py.
#  Description:
#    Nine workers build this tree under one set of rules and none of them has
#    a part of its own, so nobody answers for any part and the same part is
#    rebuilt by three hands. These read the record and count what it says:
#    who wrote an entry (from its heading alone - a worker named in a body is
#    a relayed idea, not authorship), whether it archived and tested, whether
#    it was installed or only recorded, whether a later entry had to correct
#    it, and which parts of the tree it touched. "held" is installed work no
#    later entry came back to; an area is given out by it.
#  User intention (Andrew, 2026-12-17 21:58): "we need to have all of you work
#    on everything and see what you are all best at and segregate models to
#    continuous task."
# ============================================================================
from __future__ import annotations

from warp2.workers.entries import BuildLog, Entry
from warp2.workers.marks import Marks
from warp2.workers.standing import Standing

LOG = """# a record

### 2026-08-27  **the oldest entries carry a date and no number.**

- nothing is counted from this one but its date.

## 3001 - a part of the eye is fixed (2026-12-01, Claude session)

What: projects/behemoth_eye/eye/space.py now does the thing.
Measured: 2 of 4 right, where it was 1 of 4.
Archive: archive/2026_12_01_a_thing/ (space.py).
Tests: projects/behemoth_eye/eye/tests/test_a_thing.py (3; fail on the old code, pass on the new).
Open: the other half is not done.

## 3002 - a tag idea tried and left out (2026-12-02, Codex session)

What: warp2/tags/webs.py was tried this way and it scored worse, so it is not put in.
Measured: 0.41 against 0.52.

## 3003 - the same part again (2026-12-03, Antigravity session)

CORRECTION to BUILD_LOG 3001: the number there was a share, not a count.
What: projects/behemoth_eye/eye/space.py put right.
Archive: archive/2026_12_03_again/ (space.py).
Tests: projects/behemoth_eye/eye/tests/test_a_share.py (1; fails on the old code).

## 3004 - a note with two names in its heading (2026-12-04, Claude and Codex)

What: warp2/room/mine.py changed.
Archive: archive/x/ (mine.py).
Tests: warp2/room/tests/test_x.py (1; fails on the old code).
"""


def test_an_entry_says_who_wrote_it_only_from_its_heading():
    """Intention: a worker named in a body is a relayed idea; two names in a heading is unknown, never a guess."""
    rows = BuildLog(LOG).entries()
    assert [row.number for row in rows] == [None, 3001, 3002, 3003, 3004]
    assert [row.worker for row in rows] == ["", "Claude", "Codex", "Antigravity", ""]
    assert rows[1].date == "2026-12-01"


def test_a_body_that_only_mentions_a_worker_is_not_authorship():
    """Intention: 801 mentions of a worker that wrote 3 entries is advice, not building."""
    said = Entry("## 9 - a thing (2026-12-05, Claude session)\nMuse said the other way round.")
    assert said.worker == "Claude"


def test_the_marks_of_an_entry_are_only_what_it_says():
    """Intention: archived, tested, measured, open - each read from the entry's own words."""
    rows = {row.number: Marks(row) for row in BuildLog(LOG).entries() if row.number}
    first = rows[3001]
    assert first.says("archived") and first.says("tests_named") and first.says("fails_on_the_old")
    assert first.says("measured") and first.says("open_said") and first.installed
    assert first.areas == {"projects/behemoth_eye"}


def test_an_entry_that_says_nothing_was_installed_is_not_installed():
    """Intention: a measure tried and left out is a real piece of work, and it is not an installed change."""
    rows = {row.number: Marks(row) for row in BuildLog(LOG).entries() if row.number}
    assert rows[3002].says("recorded_only") and not rows[3002].installed


def test_work_a_later_entry_corrected_does_not_count_as_held():
    """Intention: held is installed work nobody had to come back to - the one count an area is given out by."""
    standing = Standing(BuildLog(LOG))
    by = standing.by_worker_and_area()
    eye = by["Claude"]["projects/behemoth_eye"]
    assert eye["installed"] == 1 and eye["corrected"] == 1 and eye["held"] == 0
    again = by["Antigravity"]["projects/behemoth_eye"]
    assert again["installed"] == 1 and again["held"] == 1


def test_the_best_at_a_part_is_whoever_has_held_the_most_there():
    """Intention: ranked by counts, with no cutoff - nobody is refused for being under a number."""
    best = Standing(BuildLog(LOG)).best_at("projects/behemoth_eye")
    assert [row["worker"] for row in best] == ["Antigravity", "Claude"]
    assert Standing(BuildLog(LOG)).best_at("warp2/nothing_here") == []


def test_a_total_counts_each_entry_once_however_many_parts_it_named():
    """Intention: an entry naming five parts is one entry - adding up the per-part counts would say five."""
    standing = Standing(BuildLog(LOG))
    totals = standing.totals()
    assert totals["Claude"]["entries"] == 1 and totals["Codex"]["entries"] == 1
    by_area = standing.by_worker_and_area()["Claude"]
    assert sum(counts["entries"] for counts in by_area.values()) >= totals["Claude"]["entries"]


def test_the_parts_are_the_ones_the_record_names():
    """Intention: the areas come from the record, not from a list someone wrote once."""
    areas = Standing(BuildLog(LOG)).areas()
    assert "projects/behemoth_eye" in areas and "warp2/tags" in areas
