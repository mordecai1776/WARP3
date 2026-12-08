# WARP3/projects/behemoth_eye/eye/tests/test_an_owed_retrain_follows_its_pair_when_named.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_an_owed_retrain_follows_its_pair_when_named.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/eye/used_by_master.py (UsedByMaster.rename),
#              projects/behemoth_eye/eye/eye.py (Eye._renamed).
#  Description:
#    BUILD_LOG 2806 (asked by Muse 3361: does a name in the receipt match the master's by name?): when a hidden
#    pair is named, its birth rows moved to the new name (2799) but its owed retrain stayed on the old name, which
#    no pair has any more - a debt nothing could pay. Now the use and the debt move with it. Fails on the old
#    code: UsedByMaster has no rename, and Eye._renamed does not touch used_by_master.
#  User intention (Andrew, muse-468): "when the master uses the subnetwork, of any kind it should retrain that
#    network".
# ============================================================================
from __future__ import annotations

from types import SimpleNamespace

from projects.behemoth_eye.eye.eye import Eye
from projects.behemoth_eye.eye.used_by_master import UsedByMaster


def test_the_debt_and_use_move_to_the_new_name() -> None:
    """Intention: an owed row moves to the new name, adding to a row already there; the old name is gone."""
    book = UsedByMaster({"hidden 3": {"used": 2, "owed": 1, "retrained": 1}, "cat": {"used": 1, "owed": 0, "retrained": 4}})
    book.rename("hidden 3", "cat")
    assert "hidden 3" not in book.rows
    assert book.rows["cat"] == {"used": 3, "owed": 1, "retrained": 5}
    book.rename("nothing", "dog")
    assert "dog" not in book.rows


def test_the_eye_renames_its_master_use_book_with_the_pair() -> None:
    """Intention: Eye._renamed carries the master-use row with the pair's other books."""
    calls = []
    keeper = SimpleNamespace(rename=lambda old, new: calls.append((old, new)))
    eye = SimpleNamespace(concept_relations=keeper, concept_hierarchy=keeper, concept_link=keeper,
                          hidden_birth=keeper, synthetic_birth=keeper,
                          used_by_master=UsedByMaster({"hidden 7": {"used": 1, "owed": 1, "retrained": 0}}))
    Eye._renamed(eye, "hidden 7", "fox")
    assert eye.used_by_master.owed(["fox", "hidden 7"]) == ["fox"]
    eye.used_by_master = None
    Eye._renamed(eye, "fox", "wolf")
