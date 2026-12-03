# WARP3/projects/behemoth_eye/eye/tests/test_the_master_retrains_what_it_used.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_the_master_retrains_what_it_used.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/used_by_master.py, eye/warp_eye.py (source read only).
#  Description:
#    Every pair that fired in a cascade the master was taught on is owed a
#    retrain; the debt is paid by a retrain and comes back with the next use;
#    the record survives a save; and the warp's training turn trains a part
#    that holds an owed network even when its pace says it is not due.
#  User intention (Andrew, muse-468, 2026-10-23): "when the master uses the
#    subnetwork, of any kind it should retrain that network". BUILD_LOG 590.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.used_by_master import UsedByMaster  # noqa: E402


def _seen(*cycles):
    return SimpleNamespace(cycles=[{"cycle": i, "fired": list(names)} for i, names in enumerate(cycles)])


def test_what_fired_is_owed_a_retrain_until_paid():
    """Intention: used once -> owed; paid -> not owed; used again -> owed again."""
    used = UsedByMaster()
    assert used.saw(_seen(["cat", "cat paw"], ["cat whiskers"])) == ["cat", "cat paw", "cat whiskers"]
    assert used.owed(["cat", "tree", "cat paw"]) == ["cat", "cat paw"]
    used.paid("cat")
    assert used.owed(["cat"]) == []
    used.saw(_seen(["cat"]))
    assert used.owed(["cat"]) == ["cat"]
    assert used.rows["cat"] == {"used": 2, "owed": 1, "retrained": 1}


def test_the_record_comes_back_as_saved():
    """Intention: kept() and back give the same record."""
    used = UsedByMaster()
    used.saw(_seen(["cat"]))
    assert UsedByMaster(used.kept()).owed(["cat"]) == ["cat"]


def test_the_training_turn_trains_an_owed_part_even_when_not_due():
    """Intention: the pace wait is skipped when the part holds a network the master used, and the debt is paid."""
    source = Path(__file__).resolve().parents[1].joinpath("warp_eye.py").read_text(encoding="utf-8")
    turn = source[source.index("    def train_pending("):source.index("    def _in_order(")]
    assert "self.used_by_master.saw(seen)" in turn
    assert "if not owed and not pace.due():" in turn
    assert "self.used_by_master.paid(concept)" in turn
    assert '"retrained_after_master_use": retrained' in turn


def test_a_held_pair_the_master_used_is_retrained_from_its_token_and_paid():
    """Intention (Andrew, muse-468: "of any kind"; 2026-11-22): a token's synthetic pair the master used is retrained
    by train_held from its own kept piece, first and whether or not its pace says so, and its debt is paid."""
    from behemoth_eye.eye import Eye
    eye = Eye(slots=2, device="cpu")
    reader = eye.heads.readers["web"]
    data, meta = reader.read({"fur": 1.0})
    eye.see(eye.heads.take("web", data, meta))
    name = next(n for n, p in eye.concepts.pairs.items() if p.kind == "synthetic" and "fur" in p.holds)
    eye.untrained.clear()
    used = UsedByMaster()
    used.saw(_seen([name]))
    eye.used_by_master = used
    assert eye._owed_held() == [name]
    done = eye.train_held(made=1, limit=1, seconds=3.0)
    assert [d["synthetic"] for d in done] == [name]
    assert used.owed([name]) == [] and used.rows[name]["retrained"] == 1


def test_a_raw_concept_owed_is_neither_a_part_nor_held():
    """Intention (2026-11-22): owed_raw names only what a part's training and train_held cannot retrain."""
    from behemoth_eye.eye.warp_eye import WarpEye
    warp = object.__new__(WarpEye)
    warp.parts = {"pictures": {"classes": ["dog"]}, "blocks: math": {"classes": ["right"]}}
    warp.eye = SimpleNamespace(concepts=SimpleNamespace(pairs={
        "dog": SimpleNamespace(holds={}), "blocks: math: right": SimpleNamespace(holds={}),
        "t:15": SimpleNamespace(holds={"t:15": 1}), "sphere front meridian": SimpleNamespace(holds={})}),
        token_pieces={"t:15": object()})
    warp.used_by_master = UsedByMaster()
    warp.used_by_master.saw(_seen(["dog", "blocks: math: right", "t:15", "sphere front meridian"]))
    assert warp.owed_raw() == ["sphere front meridian"]
