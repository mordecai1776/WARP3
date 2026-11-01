# WARP2/projects/behemoth_eye/eye/tests/test_old_examples_are_replayed.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/tests/test_old_examples_are_replayed.py
#  Used by   : pytest.
#  Uses      : projects/behemoth_eye/eye/replay.py (Replay),
#              eye/warp_eye.py (WarpEye.keep, train_pending, save).
#  Description:
#    An example that leaves a part's kept set — let go, or pushed out by
#    newer ones — is kept in the part's replay store, and each training turn
#    teaches some of those old examples beside the new ones, so new learning
#    does not wipe out old. The store is as big as the most the part has held
#    at once, and it survives a restart.
#  User intention (Andrew): never throw concepts away; keep learning without
#    losing what was learned. 2026-10-09, "ok lets get it done" — fix 4.7 of
#    claude/warp2_fix_plan_2026_10_09.md. Method: experience replay for
#    continual learning, Rolnick et al. 2019 (arXiv 1811.11682).
# ============================================================================
from __future__ import annotations

import random
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.replay import Replay  # noqa: E402
from behemoth_eye.eye.warp_eye import WarpEye  # noqa: E402


def _item(i):
    """Intention: one kept example, as WarpEye keeps them."""
    return (np.full((2, 2), i % 256, np.uint8), "picture", f"label {i}", 1.0, None)


def test_the_store_samples_every_example_evenly_and_keeps_its_room():
    """Intention: reservoir sampling — every example that left has an equal chance to be in the store."""
    store, rng = Replay(), random.Random(0)
    for i in range(1000):
        store.let_go("pictures", _item(i), room=50, rng=rng)
    kept = [int(item[2].split()[1]) for item in store.items("pictures")]
    assert len(kept) == 50 and min(kept) < 250 and max(kept) > 750


def test_examples_pushed_out_of_the_kept_set_go_to_replay(tmp_path):
    """Intention: the kept set's oldest were deleted outright when it grew past its size."""
    warp = WarpEye(tmp_path / "eye")
    for i in range(520):
        warp.keep("pictures", np.full((2, 2), i % 256, np.uint8), "picture", f"label {i}", 1.0)
    assert len(warp.pending["pictures"]) == 500 and len(warp.replay.items("pictures")) == 20
    warp.save()
    assert len(WarpEye(tmp_path / "eye").replay.items("pictures")) == 20


def test_replayed_examples_are_taught_beside_the_new(tmp_path):
    """Intention: what a training turn hands the Eye includes old examples from the store."""
    warp = WarpEye(tmp_path / "eye")
    warp.part("shapes", ["a", "b"]).ensure()
    for i in range(4):
        warp.replay.let_go("shapes", (np.full((3, 8, 8), 200 + i, np.uint8), "picture", "a", 1.0, None), room=10)
    for i in range(4):
        warp.keep("shapes", np.full((3, 8, 8), i * 20, np.uint8), "picture", "ab"[i % 2], 1.0)
    seen = []

    def told(concept, pieces, **k):
        """Intention: what the Eye is handed, recorded; no real training (it took over ten minutes on CPU)."""
        seen.append(len(pieces))
        return {"examples": len(pieces), "watched": 0, "chosen": 0, "goal_before": 0.0, "goal_after": 0.0,
                "right_before": 0.0, "right_after": 0.0, "map": {"together_differs": 0.0},
                "keep": [True] * len(pieces), "pieces": [{"loss": 0.0}] * len(pieces)}
    warp.eye.train_set = told
    warp.eye.grow = lambda **k: None
    warp.train_pending(skip=["everything: picture"])
    assert seen and max(seen) > 4


def test_the_same_tag_example_is_kept_once(tmp_path):
    """Intention: check C8 — tag/web examples were kept again every time they were given, pushing out unique ones."""
    from behemoth_eye.eye.heads.web import WEB
    warp = WarpEye(tmp_path / "eye")
    for _ in range(3):
        warp.keep("tags", {"cat": 1.0, "fur": 0.5}, WEB, "cat", 1.0)
    warp.keep("tags", {"dog": 1.0}, WEB, "dog", 1.0)
    assert len(warp.pending["tags"]) == 2
