# WARP3/warp2/work/side/tests/test_owed_held_pairs_are_paid_in_their_own_share.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_owed_held_pairs_are_paid_in_their_own_share.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/eye/owed_held.py (OwedHeld), warp2/work/side/eye.py
#              (EyeStep._retrain_owed_held), projects/behemoth_eye/eye/used_by_master.py (UsedByMaster).
#  Description:
#    The held pairs the master used are retrained from their kept token pieces in a share of the turn of their
#    own, as many as the time holds - not one a turn from growth's leftover (BUILD_LOG 2798). Fails on the old
#    code: there was no OwedHeld and no EyeStep._retrain_owed_held.
#  User intention (Andrew, muse-468): "when the master uses the subnetwork, of any kind it should retrain that
#    network".
# ============================================================================
from __future__ import annotations

from contextlib import nullcontext
from types import SimpleNamespace

from projects.behemoth_eye.eye.used_by_master import UsedByMaster


class _Eye:
    """Intention: a stand-in Eye with held pairs owed (and one with no kept piece), training in no time."""

    def __init__(self, held: int) -> None:
        """Intention: `held` owed pairs used in falling order, plus "lost", which has no kept piece."""
        self.used_by_master = UsedByMaster()
        names = [f"w{i}" for i in range(held)] + ["lost"]
        for i, name in enumerate(names):
            for _ in range(len(names) - i):
                self.used_by_master.saw(SimpleNamespace(cycles=[{"fired": [name]}]))
        self.concepts = SimpleNamespace(pairs={n: SimpleNamespace(kind="synthetic", holds={n: 1}) for n in names})
        self.token_pieces = {n: object() for n in names if n != "lost"}
        self.paces = {}
        self.trained = []

    def _owed_held(self):
        """Intention: the owed pairs with a kept piece, most used first (as the real Eye's)."""
        used = self.used_by_master
        names = [n for n in used.owed(list(self.concepts.pairs))
                 if any(t in self.token_pieces for t in self.concepts.pairs[n].holds)]
        return sorted(names, key=lambda n: -int(used.rows[n]["used"]))

    def train_set(self, name, pieces, made=0, limit=0, seconds=0.0):
        """Intention: a training that takes no time and is written down."""
        self.trained.append(name)
        return {"right_before": 0.5, "right_after": 0.6}

    def within(self, seconds):
        """Intention: no time limit in the stand-in."""
        return nullcontext()


def test_every_owed_held_pair_is_paid_when_the_time_holds():
    """Intention: with time enough, every owed pair with a kept piece is paid; only "lost" stays owed."""
    from projects.behemoth_eye.eye.owed_held import OwedHeld
    eye = _Eye(30)
    paid = OwedHeld(eye).pay(60.0)
    assert [p["concept"] for p in paid] == [f"w{i}" for i in range(30)]
    assert eye.used_by_master.owed(list(eye.concepts.pairs)) == ["lost"]


def test_the_first_is_paid_even_with_no_time_and_no_more():
    """Intention: with no time, the first is still paid, and only it."""
    from projects.behemoth_eye.eye.owed_held import OwedHeld
    eye = _Eye(5)
    paid = OwedHeld(eye).pay(0.0)
    assert [p["concept"] for p in paid] == ["w0"]


def test_the_turn_pays_them_and_says_so(tmp_path):
    """Intention: the Eye step pays them and its line says how many."""
    from warp2.work.side.eye import EyeStep
    import time
    eye = _Eye(12)
    warp = SimpleNamespace(claims=lambda: {"a": 1, "b": 2})
    step = EyeStep(SimpleNamespace(root=tmp_path, state=tmp_path, tell=lambda *a, **k: None))
    said = {}
    step._retrain_owed_held(warp, eye, said, 400.0, time.monotonic())
    assert said["retrained_held"]["count"] == 12
    assert eye.used_by_master.owed(list(eye.concepts.pairs)) == ["lost"]
