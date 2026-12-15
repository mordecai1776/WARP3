# WARP3/projects/behemoth_eye/eye/tests/test_a_pass_is_measured_from_the_end_of_the_pass_before.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_pass_is_measured_from_the_end_of_the_pass_before.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/eye/eye.py (Eye, Metadata), projects/behemoth_eye/eye/concept_cycle.py (the
#              cascade's passes), projects/behemoth_eye/eye/loops.py (Rerun.again, FADING),
#              projects/behemoth_eye/eye/tree_wake.py (comes_raw), projects/behemoth_eye/eye/warp_eye.py (WEB);
#              numpy, torch.
#  Description:
#    BUILD_LOG 2956: a look goes round again while the pass changed what the cascade reads. The concept cascade
#    measured each pass from its own first cycle to its own last - two readings of different looks, which differ
#    by the same share every pass - so every pass counted as a big change and a quiet look went round 34 times
#    saying the same thing, until the cooling cut climbed past it. On a piece that comes with tokens a pass is
#    now measured from where the pass before it ended, as the action loop does. On a raw piece (no tokens) the
#    activation node still decides and its answers lean on the repeat passes, so there it is measured as before.
#    Fails on the old code: the second pass is measured from a reading of its own, and the last pass of a look
#    "changed" as much as the first.
#  User intention (Andrew, 2026-10-28 18:27): "We also need to make sure that they're running in the proper order
#    to gain the maximum efficiency, or rerunning if needed, because there will be times where you want to do an
#    initial check, then run a different one, then run it again".
# ============================================================================
from __future__ import annotations

import numpy as np
import pytest
import torch

from behemoth_eye.eye import Eye, Metadata
from behemoth_eye.eye.loops import FADING, Rerun
from behemoth_eye.eye.tree_wake import comes_raw
from behemoth_eye.eye.warp_eye import WEB


def _web_piece(eye):
    """Intention: a piece that comes with tokens - a small web of three."""
    data, meta = eye.heads.readers[WEB].read({"ear": 1.0, "tail": 1.0, "whisker": 1.0})
    return eye.heads.take(WEB, data, meta)


def _raw_eye_and_piece():
    """Intention: a raw piece (one small picture, no tokens) and an Eye with one concept that fires at the same
    strength on every look, picked whenever it has not fired yet in the pass."""
    eye = Eye(slots=4, device="cpu")
    eye.define("always", "fires everywhere", "Andrew")
    eye.concepts.pairs["always"].strength = lambda inputs, aside=True: torch.full((int(inputs.shape[0]),), 1.0)
    eye.concept_activation.pick = lambda given, fired, point=1.0: [n for n in ["always"] if n not in fired]
    return eye, eye.heads.take("picture", np.full((1, 1, 1), 220, dtype=np.uint8), Metadata("picture"))


def _look(eye, piece):
    """Intention: one quiet look; the cascade's run is handed back."""
    runs = []
    real = eye.concept_cycle.run
    eye.concept_cycle.run = lambda sides, tags: runs.append(real(sides, tags)) or runs[-1]
    try:
        eye.see(piece, quiet=True)
    finally:
        eye.concept_cycle.run = real
    return runs[0]


@pytest.fixture()
def measures(monkeypatch):
    """Intention: every measure of a pass, as (what it was measured from, what it was measured to)."""
    calls = []
    real = Rerun.again

    def spied(self, before, after):
        """Intention: keep what each measure was between, then measure as always."""
        calls.append((before, after))
        return real(self, before, after)

    monkeypatch.setattr(Rerun, "again", spied)
    return calls


def test_what_comes_raw_is_a_piece_with_no_tokens():
    """Intention: nothing given, or only labels given, is raw; a token given makes it a piece with tokens."""
    eye = Eye(slots=2, device="cpu")
    eye.see(_web_piece(eye))
    label = eye.named("animal: cat")
    eye.define(label, "a small animal that purrs", "lesson")
    assert comes_raw(eye.concepts.pairs, set())
    assert comes_raw(eye.concepts.pairs, {label})
    assert not comes_raw(eye.concepts.pairs, {"ear"})
    assert not comes_raw(eye.concepts.pairs, {label, "a name with no pair yet"})


def test_on_a_piece_with_tokens_the_second_pass_is_measured_from_where_the_first_ended(measures):
    """Intention: what the second measure starts from IS what the first ended at - the same state, not a new
    reading taken at the second pass's first cycle - and the look's last pass changed far less than its first."""
    eye = Eye(slots=2, device="cpu")
    piece = _web_piece(eye)
    eye.see(piece)
    del measures[:]
    run = _look(eye, piece)
    assert len(measures) >= 2, "the tokens' pairs fired, so the look went round again and was measured twice"
    assert measures[1][0] is measures[0][1]
    changes = run.passes["changes"]
    assert changes[-1] < FADING * changes[0]


def test_on_a_raw_piece_a_pass_is_measured_as_before(measures):
    """Intention: with no tokens the node still decides and a pass is measured from its own first cycle - a
    reading of its own, not the end of the pass before."""
    eye, piece = _raw_eye_and_piece()
    _look(eye, piece)
    assert len(measures) >= 2
    assert measures[1][0] is not measures[0][1]
