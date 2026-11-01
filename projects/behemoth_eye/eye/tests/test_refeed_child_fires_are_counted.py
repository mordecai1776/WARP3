# WARP2/projects/behemoth_eye/eye/tests/test_refeed_child_fires_are_counted.py
# Pathway   : WARP2 / Eye / the re-feed's worth, observed from both sides (BUILD_LOG 616).
# Used by   : pytest; CHECK_FIXES.bat.
# Uses      : eye/eye.py (Eye, Metadata), eye/concept_cycle.py; numpy, torch.
# Description: a cascade counts the fires on the smaller parts of a look that
#   was re-fed in the same cycle (ConceptRun.refeed_child_fires), beside the
#   fires on the re-fed look itself (refeed_fires). Observation only; what
#   fires is unchanged.
# User intention: judge the re-feed by what it finds, in place, as a
#   temperature not a bar (direction packet; muse-562, 2026-10-25).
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


def _cascade(second_fires: bool):
    """Intention: first_tag fires in cycle 0; in cycle 1 second_tag fires everywhere, or nowhere."""
    eye = Eye(slots=4, device="cpu")
    eye.define("first_tag", "fires on raw data", "Andrew")
    eye.define("second_tag", "fires on what comes next", "Andrew")
    eye.concepts.pairs["first_tag"].strength = _always(1.0)
    eye.concepts.pairs["second_tag"].strength = _always(1.0 if second_fires else -1.0)
    order = iter([["first_tag"], ["second_tag"]])

    def scripted(given, fired, point=1.0):
        """Intention: first_tag in the first cycle, second_tag in the next, then nothing."""
        return [n for n in next(order, []) if n not in fired]

    eye.concept_activation.pick = scripted
    runs = []
    real = eye.concept_cycle.run
    eye.concept_cycle.run = lambda sides, tags: runs.append(real(sides, tags)) or runs[-1]
    eye.see(eye.heads.take("picture", np.full((3, 8, 8), 220, dtype=np.uint8), Metadata("picture")), quiet=True)
    return runs[0]


def test_fires_on_the_parts_of_a_re_fed_look_are_counted():
    run = _cascade(second_fires=True)
    assert run.refeeds >= 1, "first_tag fired and second_tag had not, so the look is re-fed"
    second = run.fired_on.get("second_tag", set())
    assert len(second) > run.refeed_fires, "second_tag fired on smaller parts too, not only on re-fed looks"
    assert run.refeed_child_fires >= 1, "a fire on a part of a re-fed look is counted"
    assert run.refeed_fires + run.refeed_child_fires <= len(second)


def test_no_fire_on_the_parts_counts_nothing():
    run = _cascade(second_fires=False)
    assert run.refeeds >= 1
    assert run.refeed_child_fires == 0 and run.refeed_fires == 0
