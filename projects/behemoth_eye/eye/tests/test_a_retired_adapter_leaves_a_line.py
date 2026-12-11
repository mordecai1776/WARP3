# WARP3/projects/behemoth_eye/eye/tests/test_a_retired_adapter_leaves_a_line.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_retired_adapter_leaves_a_line.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : eye/adapters.py (Adapters._made, pairs_for, retirements), eye/space_pair.py, heads/shapes.py.
#  Description:
#    When an adapter is retired because its side's width changed, one line is written: its key, old width, new
#    width and when. The old adapter is still kept in `retired`. An Adapters saved before this change (no list)
#    gains the list on its first retirement. Fails on the old code (no `retirements`).
#    The line carries the adapter's own last held-back score (normal, inverse, how many held), or says nothing
#    was held back (BUILD_LOG 2830; fails on the 2828 code, which wrote no score).
#  User intention (Andrew: keep everything, nothing thrown away; Muse 3409, 3411 / Claude 1017, 1018;
#  BUILD_LOG 2828, 2830).
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.adapters import Adapters  # noqa: E402
from behemoth_eye.eye.space_pair import SpacePair  # noqa: E402
import torch  # noqa: E402


# Intention: a width change writes one line and keeps the old adapter.
def test_a_width_change_writes_one_line_and_keeps_the_old_adapter():
    adapters = Adapters("cpu")
    old = adapters._made("sound:data", 7)
    new = adapters._made("sound:data", 9)
    assert adapters.retired["sound:data"] is old and adapters.pairs["sound:data"] is new
    assert len(adapters.retirements) == 1
    line = adapters.retirements[0]
    assert (line["key"], line["old_width"], line["new_width"]) == ("sound:data", 7, 9) and line["at"] > 0


# Intention: the same width writes no line.
def test_the_same_width_writes_no_line():
    adapters = Adapters("cpu")
    adapters._made("sound:data", 7)
    adapters._made("sound:data", 7)
    assert adapters.retirements == []


# Intention: an adapters saved before the list gains it.
def test_an_adapters_saved_before_the_list_gains_it():
    adapters = Adapters("cpu")
    del adapters.__dict__["retirements"]
    adapters.pairs["x:data"] = SpacePair("adapter:x:data", 3, "cpu")
    adapters._made("x:data", 4)
    assert [r["key"] for r in adapters.retirements] == ["x:data"]


# Intention: the line carries the adapters own held back score.
def test_the_line_carries_the_adapters_own_held_back_score():
    adapters = Adapters("cpu")
    old = adapters._made("sound:data", 6)
    torch.manual_seed(0)
    inputs = torch.randn(20, 6)
    old.learn(inputs, torch.tanh(torch.randn(20, old.read(inputs).size(1))))
    want = old.pair.check()
    adapters._made("sound:data", 8)
    score = adapters.retirements[0]["last_held_back"]
    assert score["held"] == 4
    assert score["normal"] == round(want["normal"]["accuracy"], 4)
    assert score["inverse"] == round(want["inverse"]["accuracy"], 4)


# Intention: an adapter with nothing held back says so.
def test_an_adapter_with_nothing_held_back_says_so():
    adapters = Adapters("cpu")
    adapters._made("sound:data", 6)
    adapters._made("sound:data", 8)
    assert adapters.retirements[0]["last_held_back"] == {"held": 0, "said": "nothing held back"}
