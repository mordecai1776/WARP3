# WARP2/projects/behemoth_eye/eye/tests/test_each_look_counts_parent_unserved.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/tests/test_each_look_counts_parent_unserved.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/carried_tally.py (count, CarriedTally), eye/eye.py
#              (Eye.see and its "look" moment); torch.
#  Description:
#    The muse-617 live count: every look's moment now names the
#    sub-concepts no parent could read (parent_unserved), and each look
#    with a fired sub-concept adds one line of counts beside the Eye, so
#    the share of parent-unserved sub-concepts can be read from real looks.
#  User intention (Andrew, muse-464, 2026-10-23): "We also need to make sure
#    that the subconcept network systems connects in a way that works."
# ============================================================================
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye  # noqa: E402
from behemoth_eye.eye.carried_tally import CarriedTally, count  # noqa: E402
from behemoth_eye.eye.heads import WEB  # noqa: E402


def _now():
    return {"kind": "look", "at": 1.0, "piece": "piece 1", "quiet": True,
            "carried": {"cat paw": {"fired": True, "carries": True, "parents_fired_first": ["cat"]},
                        "cat ear": {"fired": True, "carries": False, "parents_fired_first": []},
                        "dog tail": {"fired": False, "carries": False, "parents_fired_first": []}},
            "parent_unserved": ["cat paw"]}


def test_a_look_is_counted_with_the_names_behind_the_counts():
    """Intention: fired, parent-first, parent-unserved and silent are counted, and the names kept."""
    got = count(_now())
    assert (got["fired"], got["parent_first"], got["parent_unserved"], got["silent"]) == (2, 1, 1, 1)
    assert got["early"] == {"cat paw": ["cat"]} and got["unserved"] == ["cat paw"]
    assert got["silent_names"] == ["cat ear"]


def test_the_tally_keeps_one_line_per_look_and_reads_the_share(tmp_path):
    """Intention: a look with fired sub-concepts adds a line; other moments add none; the share is over all lines."""
    tally = CarriedTally(tmp_path)
    tally.add(_now())
    tally.add({"kind": "paint", "carried": _now()["carried"]})
    tally.add({"kind": "look", "carried": {}})
    lines = (tmp_path / "carried_tally.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1 and json.loads(lines[0])["parent_unserved"] == 1
    assert tally.share() == {"looks": 1, "fired": 2, "parent_first": 1, "parent_unserved": 1,
                             "share_unserved": 0.5}
    assert CarriedTally(None).share()["looks"] == 0


def test_every_look_moment_names_its_parent_unserved_sub_concepts():
    """Intention: the Eye's "look" moment carries the parent_unserved list (a list, even when empty)."""
    eye = Eye(slots=2, device="cpu")
    for name in ("cat", "cat paw"):
        eye.define(name, f"the {name}", "test")
    told = []
    eye.watch = told.append
    data, meta = eye.heads.readers[WEB].read({"fur": 1.0, "paw": 1.0})
    eye.see(eye.heads.take(WEB, data, meta), quiet=True)
    looks = [m for m in told if m.get("kind") == "look"]
    assert looks and all(isinstance(m["parent_unserved"], list) for m in looks)
