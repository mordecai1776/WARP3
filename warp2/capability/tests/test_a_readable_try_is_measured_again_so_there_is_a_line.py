# WARP3/warp2/capability/tests/
#   test_a_readable_try_is_measured_again_so_there_is_a_line.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/capability/tests/
#              test_a_readable_try_is_measured_again_so_there_is_a_line.py
#  Used by   : pytest (and CHECK_FIXES.bat).
#  Uses      : warp2/capability/standing.py; warp2/capability/notes.py
#              (TaskNotes - the tries on file).
#  Description:
#    THE STANDING MEASURE. A try that gave a readable score becomes a pair -
#    task, dataset, examples - and is measured again at the same size, so the
#    Eye's own curve can be read. The turns alternate, so new things are still
#    tried. The pair taken is the one whose last measure is oldest. A try with
#    nothing to compare (no score, no dataset) is not a pair at all.
#  User intention (Andrew, 2026-11-30 16:25): "get it all done" - a standing
#    measure first, because without a line nothing else can be judged.
#    BUILD_LOG 2461.
# ============================================================================
"""A readable try is measured again at the same size, and its line is kept."""
from warp2.capability import standing
from warp2.capability.notes import TaskNotes


def _note(notes, task, dataset, wanted, right, guessing, when, standing_mark=False, behind=None):
    """Intention: one try on file, as the trial writes it - written straight to the file so the test says when it
    happened (`TaskNotes.add` stamps the time of the call, which is right for a real try and no use for a line)."""
    import json
    row = {"task": task, "dataset": dataset, "wanted": wanted, "right": right, "guessing": guessing,
           "when": when, "classes": 3, "examples": wanted}
    if behind is not None:
        row["rate"] = {"behind_best": behind}
    if standing_mark:
        row[standing.MARK] = True
    notes.path.parent.mkdir(parents=True, exist_ok=True)
    with notes.path.open("a", encoding="utf-8") as out:
        out.write(json.dumps(row) + "\n")
    return row


def test_only_a_try_with_numbers_to_compare_becomes_a_pair(tmp_path):
    notes = TaskNotes(tmp_path)
    notes.add({"task": "image-classification", "dataset": "", "said": "no data"})          # nothing to compare
    notes.add({"task": "", "dataset": "a/set", "wanted": 100, "right": 0.5, "guessing": 0.5})
    assert standing.pairs(notes) == {}
    _note(notes, "image-classification", "a/set", 100, 0.15, 0.2, "2026-11-30T14:00:00")
    assert list(standing.pairs(notes)) == [("image-classification", "a/set", 100)]


def test_the_line_is_kept_at_the_same_size_and_says_how_far_it_moved(tmp_path):
    notes = TaskNotes(tmp_path)
    _note(notes, "t", "a/set", 100, 0.05, 0.2, "2026-11-07T01:00:00", behind=0.3)
    _note(notes, "t", "a/set", 100, 0.15, 0.2, "2026-11-30T14:00:00", behind=0.2)
    _note(notes, "t", "a/set", 200, 0.40, 0.2, "2026-11-30T15:00:00")    # a different size is its own line
    line = standing.curve(notes, "t", "a/set", 100)
    assert [row["right"] for row in line] == [0.05, 0.15] and [row["behind_best"] for row in line] == [0.3, 0.2]
    assert standing.rose(notes, "t", "a/set", 100) == 0.1
    assert standing.rose(notes, "t", "a/set", 200) is None               # one point is not a line
    assert "moved +0.100 since 2026-11-07" in standing.said(notes, "t", "a/set", 100)
    assert standing.said(notes, "t", "no/set", 100).endswith("has no readable measure yet")


def test_the_turns_alternate_and_the_oldest_line_is_filled_first(tmp_path):
    notes = TaskNotes(tmp_path)
    _note(notes, "old", "a/set", 100, 0.1, 0.2, "2026-11-20T01:00:00")
    _note(notes, "new", "b/set", 100, 0.3, 0.2, "2026-11-29T01:00:00")
    due = standing.due(notes)
    assert (due["task"], due["dataset"], due["wanted"]) == ("old", "a/set", 100)     # the oldest measure first
    assert due["measures"] == 1 and due["last_right"] == 0.1 and due["rose"] is None
    # a re-measure was just taken, so the next turn tries something new instead
    _note(notes, "old", "a/set", 100, 0.2, 0.2, "2026-11-30T01:00:00", standing_mark=True)
    assert standing.due(notes) is None
    # and after a new try, the next re-measure goes to the line that is now oldest
    _note(notes, "new", "b/set", 100, 0.3, 0.2, "2026-11-30T02:00:00")
    due = standing.due(notes)
    assert (due["task"], due["dataset"]) == ("old", "a/set") and due["rose"] == 0.1


def test_nothing_readable_on_file_means_nothing_is_due(tmp_path):
    notes = TaskNotes(tmp_path)
    assert standing.due(notes) is None
    notes.add({"task": "t", "dataset": "", "said": "the hub could not be read"})
    assert standing.due(notes) is None
