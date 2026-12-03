# WARP3/projects/behemoth_eye/eye/tests/test_a_labeled_pairs_subnetwork_is_held.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_labeled_pairs_subnetwork_is_held.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/eye.py (Eye.teach_rows), eye/subnetwork_hold.py,
#              eye/concept_blocks.py (fitted_block); torch.
#  Description:
#    While a labeled concept pair trains, its subnetwork (its sub-concepts by
#    name, and what it fired on top of) is frozen, and let go afterwards;
#    what was frozen before stays frozen; a block lesson for a pair with a
#    subnetwork does not move the shared scale its subnetwork reads through.
#  User intention (Andrew, muse-463, 2026-10-23): "the subnetwork of any labeled
#    concept pair should freeze when training ... to prevent internal drift."
#    BUILD_LOG 589.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye  # noqa: E402
from behemoth_eye.eye.heads import WEB  # noqa: E402
from behemoth_eye.eye.subnetwork_hold import Subnetwork  # noqa: E402


def _piece(eye, tags):
    data, meta = eye.heads.readers[WEB].read(tags)
    return eye.heads.take(WEB, data, meta)


def _eye_with_cat():
    eye = Eye(slots=2, device="cpu")
    for name in ("cat", "cat paw", "cat paw pads", "tree"):
        eye.define(name, f"the {name}", "test")
        assert eye.concepts.pairs[name].pair is not None  # awake
    return eye


def test_the_subnetwork_is_its_sub_concepts_and_what_it_fired_on():
    """Intention: named sub-concepts and dependencies; never itself, never an unrelated pair."""
    eye = _eye_with_cat()
    eye.concept_dependencies.saw("cat", {"tree": 0.5})
    found = Subnetwork.of(eye, "cat")
    assert set(found) == {"cat paw", "cat paw pads", "tree"}
    assert Subnetwork.of(eye, "tree") == []


def test_the_subnetwork_is_frozen_while_the_pair_trains_and_let_go_after():
    """Intention: during cat's lesson, cat paw cannot learn; after, it can; tree was never touched."""
    eye = _eye_with_cat()
    rows = eye.piece_rows(_piece(eye, {"fur": 1.0}))
    seen = {}
    cat = eye.concepts.pairs["cat"].pair
    real = cat.learn

    def watching(*args, **kwargs):
        seen["paw"] = eye.concepts.pairs["cat paw"].pair.frozen
        seen["pads"] = eye.concepts.pairs["cat paw pads"].pair.frozen
        seen["tree"] = eye.concepts.pairs["tree"].pair.frozen
        return real(*args, **kwargs)

    cat.learn = watching
    eye.teach_rows("cat", torch.cat([rows, rows]), [True, False])
    assert seen == {"paw": True, "pads": True, "tree": False}
    assert eye.concepts.pairs["cat paw"].pair.frozen is False
    assert eye.concepts.pairs["cat paw pads"].pair.frozen is False


def test_a_pair_frozen_before_stays_frozen():
    """Intention: the hold lets go only what it froze."""
    eye = _eye_with_cat()
    eye.concepts.pairs["cat paw"].pair.frozen = True
    rows = eye.piece_rows(_piece(eye, {"fur": 1.0}))
    eye.teach_rows("cat", torch.cat([rows, rows]), [True, False])
    assert eye.concepts.pairs["cat paw"].pair.frozen is True
