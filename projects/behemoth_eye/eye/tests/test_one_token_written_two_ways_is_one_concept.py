# WARP2/projects/behemoth_eye/eye/tests/test_one_token_written_two_ways_is_one_concept.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/tests/test_one_token_written_two_ways_is_one_concept.py
#  Used by   : pytest.
#  Uses      : eye/token_fold.py, eye/eye.py (Eye.named), eye/growth/gaps.py
#              (fold_gaps), eye/keeping.py (put_away).
#  Description:
#    "Data" and "data" are two tokens for one concept: the fold key is the
#    same, a token with no pair of its own leads to the pair it folds to, two
#    pairs made before folding are a fold gap (the one that goes merges into
#    the one kept), a person's concept never goes, punctuation stays its own
#    token, and a retired pair's file is put away, not deleted.
#  User intention (Andrew, 2026-11-01): "there should be a system to fold
#    capital letter duplicates and things like that as 2 different tokens
#    for the same concept." "It is probably meant to happen through concept
#    pair merging."
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.token_fold import FoldIndex, fold, groups  # noqa: E402


def _pair(kind, born=0):
    return SimpleNamespace(kind=kind, born=born)


def test_spellings_of_one_token_share_a_key_and_punctuation_stays_itself():
    assert fold("Data") == fold("data") == fold(" DATA ")
    assert fold("cat_paw") == fold("Cat-Paw") == fold("cat  paw")
    assert fold("cubes") != fold("cube")
    assert fold("-") == "-" and fold(".") == "." and fold("-") != fold("_")
    assert groups(["We", "we", "if", "-", "."]) == {"we": ["We", "we"]}


def test_the_index_leads_to_a_pair_only_while_it_is_there():
    pairs = {"data": 1, "synthetic 3": 2}
    index = FoldIndex()
    assert index.find(pairs, "Data") == "data"
    assert index.find(pairs, "dat") is None
    del pairs["data"]
    pairs["other"] = 3
    assert index.find(pairs, "Data") is None


def test_a_token_written_another_way_is_named_as_the_pair_it_folds_to():
    from behemoth_eye.eye.eye import Eye
    eye = SimpleNamespace(aliases={"kitty": "cat"},
                          concepts=SimpleNamespace(pairs={"data": _pair("synthetic"), "Plan": _pair("synthetic"),
                                                          "plan": _pair("synthetic"), "cat": _pair("concept")}))
    assert Eye.named(eye, "Data") == "data"
    assert Eye.named(eye, "Plan") == "Plan"   # a name with its own pair is never moved
    assert Eye.named(eye, "PLAN") == "plan"   # the spelling equal to the key leads
    assert Eye.named(eye, "Kitty") == "cat" and Eye.named(eye, "kitty") == "cat"
    assert Eye.named(eye, "new word") == "new word"


def test_two_pairs_written_alike_are_one_fold_and_a_persons_concept_never_goes():
    from behemoth_eye.eye.growth.gaps import fold_gaps
    pairs = {"Data": _pair("synthetic"), "data": _pair("synthetic"),
             "We": _pair("synthetic"), "we": _pair("synthetic"),
             "Bear": _pair("concept"), "bear": _pair("synthetic"),
             "Cat": _pair("concept"), "cat": _pair("concept"),
             "synthetic 1": _pair("synthetic"), "-": _pair("synthetic"), "_": _pair("synthetic")}
    stats = {"We": {"fired": 7}, "we": {"fired": 3}}
    eye = SimpleNamespace(concepts=SimpleNamespace(pairs=pairs), stats=stats)
    found = {tuple(g["names"]) for g in fold_gaps(eye)}
    assert found == {("Data", "data"), ("we", "We"), ("bear", "Bear")}
    assert all(g["kind"] == "fold" for g in fold_gaps(eye))
    assert fold_gaps(eye, {"Data"}) and ("Data", "data") not in {tuple(g["names"]) for g in fold_gaps(eye, {"Data"})}


def test_a_pair_file_no_pair_names_is_put_away_not_deleted(tmp_path):
    from behemoth_eye.eye.keeping import put_away
    leftover = tmp_path / "pairs" / "abc.pt"
    leftover.parent.mkdir()
    leftover.write_bytes(b"kept")
    put_away(leftover, tmp_path / "pairs_retired")
    assert not leftover.exists()
    moved = list((tmp_path / "pairs_retired").glob("abc.*.pt"))
    assert len(moved) == 1 and moved[0].read_bytes() == b"kept"