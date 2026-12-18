# WARP3/projects/behemoth_eye/eye/tests/test_actions_are_counted_by_kind.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_actions_are_counted_by_kind.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/eye/warp_eye.py (WarpEye.answer_with_actions),
#              projects/behemoth_eye/eye/actions_by_kind.py (ActionsByKind), projects/behemoth_eye/eye/eye.py (Seen),
#              projects/behemoth_eye/eye/activation.py (REST).
#  Description:
#    The Eye's action answers are counted by the kind of piece as well as whole: on pieces the WARP did not do an
#    action on, how many there were of each kind and on how many the Eye still picked the action; answers.json's own
#    counts stay exactly as they were. Fails on the old code (no answers_by_kind, no Seen.kind).
#  User intention (Andrew, 2026-11-30 16:25, BUILD_LOG 2464): the two sides are counted apart. Muse 3938: "Rate per
#    kind, both numbers on the face."
# ============================================================================
from __future__ import annotations

import dataclasses
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.activation import REST  # noqa: E402
from behemoth_eye.eye.actions_by_kind import ActionsByKind  # noqa: E402
from behemoth_eye.eye.eye import Seen  # noqa: E402
from behemoth_eye.eye.warp_eye import WarpEye  # noqa: E402


class _StandInEye:
    """Intention: just enough of an Eye - two actions, and a record of what each was taught."""

    # Intention: two actions (draw, depth) with one choice each, and an empty list of what was taught.
    def __init__(self):
        self.actions = SimpleNamespace(pairs={"draw": SimpleNamespace(choices=["pixels"]),
                                              "depth": SimpleNamespace(choices=["depth map"])})
        self.taught = []

    def teach_action(self, name, seen, wanted, again=0):
        """Intention: remember what was taught."""
        self.taught.append((name, wanted))


def _warp() -> WarpEye:
    """Intention: a WarpEye around the stand-in, with the by-kind book as the real opening makes it."""
    warp = object.__new__(WarpEye)
    warp.eye = _StandInEye()
    warp.answers = {}
    warp.answers_by_kind = ActionsByKind({})
    return warp


def _seen(kind: str, depth: str):
    """Intention: a look of one kind where the Eye chose `depth` for its depth action and rest for draw."""
    return SimpleNamespace(kind=kind, actions=[{"action": "draw", "choice": REST, "strength": 0.5},
                                               {"action": "depth", "choice": depth, "strength": 0.5}])


# Intention: checks that: rest picks are counted beside rest pieces per kind.
def test_rest_picks_are_counted_beside_rest_pieces_per_kind():
    warp = _warp()
    warp.answer_with_actions(_seen("picture", "depth map"), "")
    warp.answer_with_actions(_seen("picture", REST), "")
    warp.answer_with_actions(_seen("text", "depth map"), "")
    warp.answer_with_actions(_seen("picture", "depth map"), "depth")
    depth = warp.answers_by_kind.rows["depth"]
    assert depth["picture"] == {"rest_pieces": 2, "rest_picks": 1, "did": 1, "did_same": 1}
    assert depth["text"] == {"rest_pieces": 1, "rest_picks": 1}
    assert warp.answers_by_kind.rows["draw"]["picture"] == {"rest_pieces": 3, "rest_picks": 0}
    # answers.json's whole counts are unchanged in shape: rest picks = (times - did) - rest_same = 2.
    whole = warp.answers["depth"]
    assert (whole["times"] - whole["did"]) - whole["rest_same"] == 2
    assert "picture" not in whole
    assert "depth - picture: 1 picks of 2 rest pieces, did 1 (right 1); text: 1 picks of 1 rest pieces" \
        == warp.answers_by_kind.line("depth")


# Intention: checks that: a look carries the kind of piece it was.
def test_a_look_carries_the_kind_of_piece_it_was():
    names = {f.name for f in dataclasses.fields(Seen)}
    assert "kind" in names
    assert next(f for f in dataclasses.fields(Seen) if f.name == "kind").default == ""


# Intention: checks that: a look with no kind is counted as unknown.
def test_a_look_with_no_kind_is_counted_as_unknown():
    warp = _warp()
    warp.answer_with_actions(SimpleNamespace(actions=[]), "")
    assert warp.answers_by_kind.rows["depth"] == {"unknown": {"rest_pieces": 1, "rest_picks": 0}}
