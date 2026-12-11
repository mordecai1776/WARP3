# WARP3/projects/behemoth_eye/eye/tests/test_subconcepts_fire_before_parents_and_carry_signal.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_subconcepts_fire_before_parents_and_carry_signal.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/eye (Eye, Metadata); numpy, torch.
#  Description:
#    When a parent concept ("cat") and its sub-concept ("cat paw") are both
#    active in the same cycle, the cascade defers the parent once so the
#    sub-concept fires first and attaches its tag onto the look. On the next
#    cycle, the parent reads the enriched look — so:
#      1. "cat paw" fires in an earlier cycle than "cat" (not the same cycle);
#      2. "cat paw" is NOT in `parent_unserved`;
#      3. "cat" appears in `carried["cat paw"]["readers"]` and still fires at
#         most once per pass.
#  User intention (Andrew, muse-464; OPEN_WORK 2833.2): make sure each
#    sub-concept connection actually carries its signal to its parent.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye, Metadata  # noqa: E402


# Intention: subconcept fires before parent and parent reads its tag.
def test_subconcept_fires_before_parent_and_parent_reads_its_tag():
    eye = Eye(slots=4, device="cpu")
    eye.define("cat", "a feline", "Andrew")
    eye.define("cat paw", "foot of a feline", "Andrew")
    # Force both "cat" and "cat paw" to activate and fire on any look.
    eye.settings["activation_point"] = -10.0
    eye.settings["fire_point"] = -10.0
    eye.settings["rerun_max"] = 1

    pic = np.full((3, 16, 16), 120, dtype=np.uint8)
    taken = eye.heads.take("picture", pic, Metadata("picture"))
    from behemoth_eye.eye.concept_cycle import sides_of
    from behemoth_eye.eye.tags import TagLayer
    sides = sides_of(taken)
    run = eye.concept_cycle.run(sides, TagLayer())

    assert "cat paw" in run.first_fired and "cat" in run.first_fired
    assert run.first_fired["cat paw"] < run.first_fired["cat"], (
        f"sub-concept must fire before parent: {run.first_fired}"
    )
    assert "cat paw" not in run.carried.parent_unserved(), (
        f"parent should have been served: {run.carried.parent_unserved()}"
    )
    summary = run.carried.summary()
    assert "cat paw" in summary and "cat" in summary["cat paw"]["readers"], (
        f"expected parent 'cat' to read 'cat paw' tag, got {summary}"
    )
    # Parent still fires at most once in pass 1.
    cat_fires = sum(1 for c in run.cycles if "cat" in c["fired"])
    assert cat_fires == 1
