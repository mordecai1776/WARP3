# Pathway: projects/behemoth_eye/eye/tests/test_relations_are_kept_beside_hierarchy.py
# Used by: pytest, CHECK_FIXES.bat.
# Uses: eye/hierarchy/relations_file.py, eye/hierarchy/summary.py, eye/warp_eye.py (source),
#   warp2/app/parts/eye_digest.py; json, numpy, torch.
# Description: BUILD_LOG 2862 - each side's relations are kept beside hierarchy.json as names and four number arrays,
#   every relation, in the same order; hierarchy.json holds only where they are; the window's digest reads them back
#   to the same table the rows gave; the arrays are not written again when nothing moved.
# User intention: Andrew, 2026-09-25: "The shown data needs to be pruned out to what is needed to understand with
#   more of a visuals centered concept". Keep everything: no relation is dropped.
"""Intention: the same relations, kept as numbers beside a small hierarchy.json."""
import importlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
import torch

rf = importlib.import_module("projects.behemoth_eye.eye.hierarchy.relations_file")
summary_mod = importlib.import_module("projects.behemoth_eye.eye.hierarchy.summary")


class Book:
    """Intention: a relation book with only what each_standing and the key read."""

    # Intention: keeps what this made-up stand-in is given, for the test to read back.
    def __init__(self, n: int = 7, seed: int = 0) -> None:
        g = torch.Generator().manual_seed(seed)
        value = torch.rand((n, n), generator=g) * 2 - 1
        value = (value + value.T) / 2
        self.t = {"stands": (value.abs() > 0.3), "value": value, "shared": torch.rand((n, n), generator=g) * 9}
        self.train = SimpleNamespace(names=[f"<wt:{i:02d}>" if i % 2 else f"n{i}" for i in range(n)])

    # Intention: the made-up stand-in's table, giving the code under test only what this test needs.
    def table(self):
        return self.t


# Intention: every relation is kept as arrays in the same order.
def test_every_relation_is_kept_as_arrays_in_the_same_order(tmp_path):
    book = Book()
    kept = rf.RelationsFile(tmp_path)
    said = kept.of("concepts", book)
    assert said["kept_in"] == "hierarchy_relations/concepts" and said["count"] == len(summary_mod.standing(book))
    back = rf.rows_of(rf.read_side(tmp_path / said["kept_in"]))
    want = summary_mod.standing(book)
    assert [r[:2] for r in back] == [r[:2] for r in want]
    for (_a, _b, v, s), (_c, _d, w, t) in zip(back, want):
        assert v == pytest.approx(w, abs=1e-4) and s == pytest.approx(t, abs=1e-4)
    assert kept.how == {"concepts": "made"}


# Intention: nothing is written again when nothing moved and a move makes them again.
def test_nothing_is_written_again_when_nothing_moved_and_a_move_makes_them_again(tmp_path):
    book = Book()
    first = rf.RelationsFile(tmp_path)
    first.of("concepts", book)
    first.settle()
    stamp = (tmp_path / "hierarchy_relations" / "concepts" / "value.npy").stat().st_mtime_ns
    again = rf.RelationsFile(tmp_path)
    assert again.of("concepts", book)["count"] == len(summary_mod.standing(book))
    assert again.how == {"concepts": "kept"}
    assert (tmp_path / "hierarchy_relations" / "concepts" / "value.npy").stat().st_mtime_ns == stamp
    book.t["value"][0, 1] = book.t["value"][1, 0] = 0.95
    book.t["stands"][0, 1] = True
    moved = rf.RelationsFile(tmp_path)
    moved.of("concepts", book)
    assert moved.how == {"concepts": "made"}
    assert rf.rows_of(rf.read_side(tmp_path / "hierarchy_relations" / "concepts"))[0][2] == pytest.approx(0.95)


# Intention: an empty side is kept as none.
def test_an_empty_side_is_kept_as_none(tmp_path):
    book = Book()
    book.train.names = []
    said = rf.RelationsFile(tmp_path).of("actions", book)
    assert said["count"] == 0 and rf.rows_of(rf.read_side(tmp_path / said["kept_in"])) == []


# Intention: the side in hierarchy json holds only where they are.
def test_the_side_in_hierarchy_json_holds_only_where_they_are(tmp_path):
    book = Book()
    hierarchy = SimpleNamespace(tree=None, rebuild=SimpleNamespace(builds=0, moved=0))
    book.sets, book.gaps = 4, {"mean": 0.0}
    side = summary_mod.side(book, hierarchy, None, streamed=True, work=False, kept=rf.RelationsFile(tmp_path),
                            name="concepts")
    assert set(side["relations"]) == {"kept_in", "count", "key"}
    assert len(json.dumps(side["relations"])) < 200


# Intention: the window digest reads the arrays to the same table the rows gave.
def test_the_window_digest_reads_the_arrays_to_the_same_table_the_rows_gave(tmp_path):
    from warp2.app.parts.eye_digest import Relations, make_digest
    book = Book()
    home = tmp_path / "models" / "eye"
    home.mkdir(parents=True)
    said = rf.RelationsFile(home).of("concepts", book)
    (home / "hierarchy.json").write_text(json.dumps({"concepts": {"relations": said, "tree": None},
                                                     "actions": {}, "tasks": {}}), encoding="utf-8")
    out = tmp_path / "digest"
    assert make_digest(home / "hierarchy.json", out)["relations"]["concepts"] == len(summary_mod.standing(book))
    import numpy as np
    with np.load(out / "concepts.npz", allow_pickle=False) as got:
        rows = Relations.from_rows(summary_mod.standing(book))
        assert [str(n) for n in got["names"]] == rows.names
        assert np.allclose(got["table"], rows.table, equal_nan=True, atol=1e-4)


# Intention: the save keeps the relations beside the file.
def test_the_save_keeps_the_relations_beside_the_file():
    source = (Path(__file__).resolve().parents[1] / "warp_eye.py").read_text(encoding="utf-8")
    assert "kept_relations = RelationsFile(self.home)" in source
