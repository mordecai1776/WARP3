# WARP3/warp2/builders/tests/test_open_work_lists_every_not_done.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/builders/tests/test_open_work_lists_every_not_done.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : warp2/builders/open_work.py (BuildLog, OpenWork, write).
#  Description:
#    Every not-done passage of the build log reaches docs/OPEN_WORK.md under its entry, newest first; the numbered
#    items of a STILL OPEN entry each stand alone; and a later entry's "Closes" line - and only that - takes one off.
#  User intention (Andrew, 2026-12-09 14:57): "make sure all of them are in there so other models can work on it as
#    well".
# ============================================================================
from __future__ import annotations

from warp2.builders.open_work import BuildLog, OpenWork, write

LOG = """# Build log

## 10. First thing
Done a.
Not yet: the left half.
  still the left half.

Other words.

**Open item** (hourly prompt): the watcher.

## 11. STILL OPEN, IN ONE PLACE
1. Item one.
   more of one.
2. Item two.

## 12. Second thing
NOT FIXED: the right half.
Next: the middle.
"""


def test_every_not_done_passage_is_listed_newest_first():
    """Intention: each passage, with the lines that carry it on, under its entry; the newest entry first."""
    page = OpenWork(BuildLog(LOG)).page()
    assert page.index("## 12.") < page.index("## 11.") < page.index("## 10.")
    for words in ("Not yet: the left half.", "still the left half.", "NOT FIXED: the right half.",
                  "Next: the middle.", "**Open item** (hourly prompt): the watcher.", "1. Item one.", "more of one.", "2. Item two."):
        assert words in page
    assert "Done a." not in page and "Other words." not in page


def test_only_a_closes_line_takes_an_item_off():
    """Intention: "Closes 11.2" takes item two off, "Closes 10" the first entry's passage; nothing else goes."""
    page = OpenWork(BuildLog(LOG + "\n## 13. Fixed\nCloses 11.2 and Closes 10.\n")).page()
    assert "2. Item two." not in page and "the left half" not in page and "the watcher" not in page
    assert "1. Item one." in page and "the right half" in page


def test_the_page_is_written_beside_the_log(tmp_path):
    """Intention: docs/OPEN_WORK.md is written from docs/BUILD_LOG.md."""
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "BUILD_LOG.md").write_text(LOG, encoding="utf-8")
    out = write(tmp_path)
    assert out.name == "OPEN_WORK.md" and "the right half" in out.read_text(encoding="utf-8")


def test_a_numbered_item_of_a_not_done_passage_is_closed_by_itself():
    """Intention (BUILD_LOG 2926): "Closes 20.2" takes item two (and the line carrying it on) out of entry 20's
    not-done passage and leaves the rest; with every item closed the passage is gone."""
    log = "## 20. A thing\nNOT done (open):\n1. One.\n2. Two.\n   more of two.\n3. Three.\n"
    page = OpenWork(BuildLog(log + "\n## 21. Later\nCloses 20.2\n")).page()
    assert "1. One." in page and "3. Three." in page and "2. Two." not in page and "more of two." not in page
    gone = OpenWork(BuildLog(log + "\n## 21. Later\nCloses 20.1 Closes 20.2 Closes 20.3\n")).page()
    assert "## 20." not in gone
