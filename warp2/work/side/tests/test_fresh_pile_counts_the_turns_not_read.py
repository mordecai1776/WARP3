# WARP3/warp2/work/side/tests/test_fresh_pile_counts_the_turns_not_read.py
# Pathway   : warp2/work/side/tests/test_fresh_pile_counts_the_turns_not_read.py
# Used by   : pytest, CHECK_FIXES.bat.
# Uses      : warp2/work/side/fresh_pile.py.
# Description: The fresh pile's face counts the turns not read, by kind of why, and says whether read + not read +
#   broken lines close against every line in the file (Muse 3959, BUILD_LOG 3053).
# User intention: Andrew (2026-11-22) "nothing is thrown away" - a skipped turn is shown, not hidden.
"""Turns not read are counted on the fresh pile's face with their why, and the counts close against the file."""
from warp2.work.side.fresh_pile import FreshPile, NotRead


def test_not_read_turns_are_counted_by_kind_and_close(tmp_path):
    """Intention: two size-check refusals with different details are one kind; read + not read + broken closes.
    Fails on the old code, which had no not_read on the face."""
    pile = FreshPile(tmp_path)
    pile.added({"frame": "ai_001_001 frame 0001", "read": True, "signed_m": -0.1, "true_mean_m": 2.0}, 10)
    pile.added({"frame": "ai_001_002 frame 0001", "read": False, "why": "size check: 900 >= 800"}, 20)
    pile.added({"frame": "ai_001_003 frame 0001", "read": False, "why": "size check: 950 >= 800"}, 30)
    with open(pile.path, "a", encoding="utf-8") as out:
        out.write("{broken\n")
    said = pile.added({"read": False, "why": "ai_001_004: not had (OSError: gone)"}, 40)["not_read"]
    assert said["turns_seen"] == 5 and said["turns_read"] == 1 and said["turns_not_read"] == 3
    assert {k: v for k, v in said["by_why"].items() if v} == {"size check": 2, "not had": 1}
    assert said["broken_lines"] == 1 and said["closes"] is True


def test_a_real_zero_is_shown_as_zero(tmp_path):
    """Intention: with every turn read, turns_not_read is 0 and by_why empty - a shown fact, not a missing line."""
    said = FreshPile(tmp_path).added({"frame": "ai_002_001 frame 0000", "read": True, "signed_m": 0.2}, 10)["not_read"]
    assert said["turns_not_read"] == 0 and not any(said["by_why"].values()) and said["closes"] is True
    assert NotRead.kind("no validation scene past the held set") == "no validation scene past the held set"
