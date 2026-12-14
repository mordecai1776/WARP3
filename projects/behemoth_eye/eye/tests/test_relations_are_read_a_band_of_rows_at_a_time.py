# WARP3/projects/behemoth_eye/eye/tests/test_relations_are_read_a_band_of_rows_at_a_time.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_relations_are_read_a_band_of_rows_at_a_time.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/relations/four_way.py (readings), eye/relations/gram.py,
#              archive/2026-12-14_four_way_in_bands/four_way.py (the old
#              whole-table reading, for the same numbers); torch.
#  Description:
#    BUILD_LOG 2930. The relations are read a band of rows at a time: no
#    pairwise sum is ever built as a full table, and every number is the
#    same as the old whole-table reading, for one band and for many.
#  User intention (Andrew, 2026-12-13 11:21): "It should have millions of
#    concepts in the end and only a few should be tought or fire at any
#    given time".
# ============================================================================
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.relations import four_way  # noqa: E402
from behemoth_eye.eye.relations.gram import Gram  # noqa: E402
from behemoth_eye.eye.relations.sparse_sums import SparseSums  # noqa: E402

OLD = Path(__file__).resolve().parents[4] / "archive" / "2026-12-14_four_way_in_bands" / "four_way.py"


def _old_readings():
    """Intention: the old whole-table reading, loaded from its archived copy."""
    spec = importlib.util.spec_from_file_location("four_way_old", OLD)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.readings


def _gram(names: int = 23, seed: int = 3) -> Gram:
    """Intention: a gram fed overlapping sets of names, so some pairs have sums and some never met."""
    torch.manual_seed(seed)
    gram = Gram()
    all_names = [f"n{i}" for i in range(names)]
    for k in range(40):
        pick = torch.randperm(names)[: 2 + k % 6].tolist()
        gram.add([all_names[i] for i in pick], torch.randn(len(pick), 5), weight=1.0 + (k % 3) / 2.0)
    gram.add(["alone"], torch.randn(1, 4))
    return gram


def _same(new: dict, old: dict) -> None:
    """Intention: every reading identical, number for number."""
    assert set(new) == set(old)
    for k in old:
        assert new[k].shape == old[k].shape, k
        assert new[k].dtype == old[k].dtype, k
        assert torch.equal(new[k], old[k]), k


def test_no_sum_is_built_as_a_full_table(monkeypatch):
    """Intention: the old reading asked every sum as a full table (the 14.5 GB crash); the banded one never does."""
    gram = _gram()

    def refuse(self, key, at=None):
        """Intention: a pairwise sum is never given as a full table (note added with BUILD_LOG 2931)."""
        raise AssertionError("a pairwise sum was built as a full table")

    monkeypatch.setattr(SparseSums, "dense", refuse)
    out = four_way.readings(gram)
    assert out["value"].shape == (len(gram.names), len(gram.names))


def test_the_numbers_are_the_same_in_one_band_and_in_many(monkeypatch):
    """Intention: one band, bands of three rows and bands of one row all give the old reading exactly."""
    gram = _gram()
    old = _old_readings()(gram)
    for points in (10 ** 9, 3 * len(gram.names), 1):
        monkeypatch.setattr(four_way, "BAND_POINTS", points)
        _same(four_way.readings(gram), old)


def test_full_tables_and_an_empty_gram_still_read():
    """Intention: a gram whose sums are plain full tables reads the same; a gram with no names gives empty tables."""
    gram = _gram(9, seed=5)
    plain = Gram()
    plain.names, plain.index, plain.single = gram.names, gram.index, gram.single
    plain.pairwise = {k: gram.pairwise.dense(k) for k in gram.pairwise.keys}
    _same(four_way.readings(plain), _old_readings()(gram))
    empty = four_way.readings(Gram())
    assert empty["value"].shape == (0, 0) and empty["stands"].dtype == torch.bool
