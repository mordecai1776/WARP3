# WARP3/projects/behemoth_eye/eye/tests/test_refeed_fires_are_counted.py
# Pathway   : WARP3 / Eye / the re-feed's worth, observed (BUILD_LOG 613).
# Used by   : pytest; CHECK_FIXES.bat.
# Uses      : eye/eye.py (Eye, Metadata), eye/concept_cycle.py; numpy, torch.
# Description: a cascade counts how many times a pair fired on a re-fed look
#   (ConceptRun.refeed_fires) and only those: a fire on a first look or a
#   smaller part is not counted. Observation only; what fires is unchanged.
# User intention: judge the re-feed by what it finds, in place, as a
#   temperature not a bar (direction packet; muse-558/560, 2026-10-25).
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye, Metadata  # noqa: E402


def _always(value: float):
    """Intention: a pair that says the same strength on every look, so the test decides where it fires."""
    return lambda inputs: torch.full((int(inputs.shape[0]),), float(value))


def test_a_fire_on_a_re_fed_look_is_counted_and_others_are_not():
    eye = Eye(slots=4, device="cpu")
    eye.define("first_tag", "fires on raw data", "Andrew")
    eye.define("second_tag", "fires only on the re-fed look", "Andrew")
    eye.concepts.pairs["first_tag"].strength = _always(1.0)
    eye.concepts.pairs["second_tag"].strength = _always(1.0)
    order = iter([["first_tag"], ["second_tag"]])

    def scripted(given, fired, point=1.0):
        """Intention: first_tag in the first cycle, second_tag in the next, then nothing."""
        return [n for n in next(order, []) if n not in fired]

    eye.concept_activation.pick = scripted
    # Intention (BUILD_LOG 2950): the tree is the activation now. Once second_tag has fired on top of first_tag it
    # has a tree, and in a later pass of the look that tree wakes it again - no script decides that. This test is
    # about ONE pass (first cycle, second cycle, then nothing), so the look is kept to one pass: a change over a
    # pass never counts enough to go round again.
    eye.settings["rerun_cut"] = float("inf")
    runs = []
    real = eye.concept_cycle.run
    eye.concept_cycle.run = lambda sides, tags: runs.append(real(sides, tags)) or runs[-1]
    eye.see(eye.heads.take("picture", np.full((1, 1, 1), 220, dtype=np.uint8), Metadata("picture")), quiet=True)
    run = runs[0]
    assert run.refeeds >= 1, "first_tag fired and second_tag had not, so the look is re-fed"
    refed_now = [k for (c, k) in run.fired_on.get("second_tag", set()) if c == 1]
    assert refed_now, "second_tag fires in the second cycle"
    assert run.refeed_fires >= 1, "a fire on the re-fed look is counted"
    first_cycle_fires = len([1 for (c, _) in run.fired_on.get("first_tag", set()) if c == 0])
    assert first_cycle_fires >= 1
    assert run.refeed_fires <= len(refed_now), "only fires in a cycle that holds re-fed looks are counted"
