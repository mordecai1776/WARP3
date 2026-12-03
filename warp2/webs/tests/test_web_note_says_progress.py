# WARP3/warp2/webs/tests/test_web_note_says_progress.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/webs/tests/test_web_note_says_progress.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/webs/web_tags.py (note), warp2/work/side/assemble_webs.py
#              (progress_line), the stand-ins of test_web_note_in_turns.py.
#  Description:
#    Muse-628 (2026-10-26): each 300-second turn of the web-tag note should
#    say how far it got — webs done, webs left, members written, members
#    still waiting — so a reader mid-run can tell a slow note from a stuck
#    one. Before this, a turn said only what it wrote.
#  User intention (Andrew): "temperatures not bars" — a measured reading of
#    how far the work is, not a pass/fail at the end.
# ============================================================================
from __future__ import annotations

from warp2.webs import web_tags
from warp2.webs.tests.test_web_note_in_turns import Clock, Store, _webs
from warp2.work.side.assemble_webs import progress_line


# Intention: a cut turn says what is left, and the counts add up to the whole.
def test_each_turn_says_how_far_it_got(tmp_path):
    _webs(tmp_path, {"meaning:a": [f"a{i}" for i in range(12)], "meaning:b": [f"b{i}" for i in range(12)]})
    store = Store()
    first = web_tags.note(tmp_path, store, seconds=10, clock=Clock())
    assert first["more_to_do"] and first["webs"] == 2
    assert first["webs_done"] + first["webs_left"] == 2
    assert first["joined"] + first["waiting"] == 24 and first["waiting"] > 0
    line = progress_line(first)
    assert "still waiting" in line and "more next turn" in line
    last = first
    for _ in range(10):
        last = web_tags.note(tmp_path, store, seconds=10, clock=Clock())
        if not last["more_to_do"]:
            break
    assert last["waiting"] == 0 and last["webs_left"] == 0 and "all written" in progress_line(last)


# Intention: a builder turn that did not note says nothing about web tags.
def test_no_note_no_line():
    assert progress_line(None) == "" and progress_line({"joined": 1}) == ""
