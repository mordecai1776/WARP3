# WARP2/warp2/work/side/tests/test_the_tag_split_says_carried_moved_new.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/tests/test_the_tag_split_says_carried_moved_new.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/picture_device.py (TagCycleSplit, tag_split_of,
#              tag_kind, cascade_size); stdlib dataclasses, sys, types.
#  Description:
#    A picture child's size line splits each cycle's tags three ways:
#    carried (same concept, same place as an earlier cycle), moved (concept
#    seen before, new place), new (concept never seen before). "Is" and
#    "is not" are different concepts. Runs without torch.
#  User intention (Andrew, 2026-10-16: "get everything in working order";
#    muse-585/muse-588 asked for the three-way split). BUILD_LOG 648.
# ============================================================================
from __future__ import annotations

import sys
import types
from dataclasses import dataclass

from warp2.work.side import picture_device
from warp2.work.side.picture_device import TagCycleSplit, tag_kind, tag_split_of


@dataclass(slots=True)
class Tag:
    """Intention: a stand-in for the Eye's Tag, with the fields the split reads."""

    name: str
    side: str
    center: tuple
    span: tuple
    strength: float
    by: str
    hidden: bool
    cycle: int
    look: str = "look"
    node: bool = False


def _tag(name, center, cycle, by="pair:x", span=(1.0, 1.0)):
    """Intention: one tag on one place in one cycle."""
    return Tag(name, "data", center, span, 0.5, by, False, cycle)


def test_carried_moved_and_new_are_kept_apart():
    """Intention: same place again is carried; same concept elsewhere is moved; an unseen concept is new."""
    tags = [_tag("cat", (0.0, 0.0), 0), _tag("ear", (1.0, 1.0), 0),
            _tag("cat", (0.0, 0.0), 1), _tag("cat", (5.0, 5.0), 1), _tag("paw", (2.0, 2.0), 1),
            _tag("paw", (2.0, 2.0), 2), _tag("ear", (9.0, 9.0), 2)]
    split = TagCycleSplit().of(tags)
    assert split == {"0": {"carried": 0, "moved": 0, "new": 2},
                     "1": {"carried": 1, "moved": 1, "new": 1},
                     "2": {"carried": 1, "moved": 1, "new": 0}}


def test_is_and_is_not_are_different_concepts():
    """Intention: a pair saying "is not" on a place does not make its later "is" there a carry."""
    assert tag_kind("pair:cat") == "is" and tag_kind("not:cat") == "is not" and tag_kind("person") == "person"
    tags = [_tag("cat", (0.0, 0.0), 0, by="not:cat"), _tag("cat", (0.0, 0.0), 1, by="pair:cat")]
    assert TagCycleSplit().of(tags)["1"] == {"carried": 0, "moved": 0, "new": 1}


def test_the_split_waits_its_own_cost():
    """Intention: before its due time the split is not run; once due it is, and it sets its next time."""
    picture_device._SPLIT["next"] = 2000.0
    assert tag_split_of([_tag("cat", (0.0, 0.0), 0)], now=1500.0) == {}
    out = tag_split_of([_tag("cat", (0.0, 0.0), 0)], now=2000.0)
    assert out["cascade_tag_split"] == {"0": {"carried": 0, "moved": 0, "new": 1}}
    assert picture_device._SPLIT["next"] >= 2000.0


def test_a_size_line_inside_a_cascade_carries_the_split():
    """Intention: cascade_size, run inside a stand-in concept_cycle.run frame, puts the split on the line."""
    picture_device._SPLIT["next"] = 0.0
    tags = types.SimpleNamespace(tags=[_tag("cat", (0.0, 0.0), 0), _tag("cat", (0.0, 0.0), 1)], _seen={})
    code = compile("def run(tags):\n    looks, cycle = [], 1\n    return measure()\n", "concept_cycle.py", "exec")
    space = {"__name__": "projects.behemoth_eye.eye.concept_cycle", "measure": picture_device.cascade_size}
    exec(code, space)
    sizes = space["run"](tags)
    assert sizes["cascade_tag_split"]["1"] == {"carried": 1, "moved": 0, "new": 0}
