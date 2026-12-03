# WARP3/projects/pop_growth_lab/tests/test_the_eyes_kept_pairs_are_counted_and_the_merge_is_dry_run.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/tests/test_the_eyes_kept_pairs_are_counted_and_the_merge_is_dry_run.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : pop_growth_lab/lab/eye_census.py.
#  Description:
#    A pair's kind is read from its name; two real pairs are weighed with each one's own count of rows (same
#    answers merge, different answers do not, an opposite merges turned over); an Eye with nothing kept gives an
#    empty count and writes nothing into the Eye.
#  User intention (Andrew, 2026-11-27 21:38): "get the eye ready".
# ============================================================================
"""The census of the Eye's kept pairs is read only, and its weighing follows the merge rule."""
from __future__ import annotations

import pytest

torch = pytest.importorskip("torch")

from pop_growth_lab.lab import eye_census
from pop_growth_lab.lab.eye_census import kind_of, weigh


def test_a_pairs_kind_is_what_its_name_starts_with():
    assert kind_of("concept:task: image-classification: dog") == "concept" and kind_of("synthetic:51096e") == "synthetic"
    assert kind_of("action:say") == "action" and kind_of("") == "?"


def test_two_pairs_are_weighed_with_each_ones_own_rows():
    a, b = {"name": "a", "weights": 60, "rows": 100, "bits": 0.1}, {"name": "b", "weights": 90, "rows": 400, "bits": 0.1}
    same = weigh(a, b, {("a", False): 0.1, ("a", True): 4.0, ("b", False): 0.1, ("b", True): 4.0})
    assert same["merge"] and same["carrier"] == "a" and same["weights_saved"] == 90 and not same["opposite"]
    turned = weigh(a, b, {("a", False): 4.0, ("a", True): 0.1, ("b", False): 4.0, ("b", True): 0.1})
    assert turned["merge"] and turned["opposite"]
    other = weigh(a, b, {("a", False): 2.0, ("a", True): 2.0, ("b", False): 2.0, ("b", True): 2.0})
    assert not other["merge"] and other["saving"] < 0


def test_every_two_weighed_at_once_gives_the_same_as_two_at_a_time_and_no_carrier_is_carried():
    from pop_growth_lab.lab.eye_census import taken, weigh_all
    weights, rows = torch.tensor([60.0, 90.0, 30.0]), torch.tensor([100.0, 400.0, 8.0])
    straight = torch.tensor([[0.1, 0.1, 2.0], [0.12, 0.1, 2.0], [2.0, 2.0, 0.3]])
    turned = torch.tensor([[4.0, 4.0, 0.2], [4.0, 4.0, 2.0], [0.25, 2.0, 4.0]])
    got = weigh_all(weights, rows, straight, turned)
    for i in range(3):
        for j in range(i + 1, 3):
            a, b = ({"name": str(k), "weights": float(weights[k]), "rows": float(rows[k]), "bits": float(straight[k, k])} for k in (i, j))
            one = weigh(a, b, {(str(i), False): float(straight[i, j]), (str(i), True): float(turned[i, j]),
                               (str(j), False): float(straight[j, i]), (str(j), True): float(turned[j, i])})
            assert float(got["saving"][i, j]) == pytest.approx(one["saving"], rel=1e-4, abs=1e-2)
            assert bool(got["carrier_first"][i, j]) == (one["carrier"] == str(i)) and bool(got["opposite"][i, j]) == one["opposite"]
    assert taken([("z", "y", False), ("y", "x", False), ("w", "x", True)]) == {"z": ("y", False), "w": ("x", True)}


def test_an_eye_with_nothing_kept_gives_an_empty_count_and_nothing_is_written_into_it(tmp_path, monkeypatch):
    monkeypatch.setattr(eye_census, "RESULTS", tmp_path / "results" / "eye_census.jsonl")
    (tmp_path / "state" / "models" / "eye" / "pair_sizes").mkdir(parents=True)
    (tmp_path / "state" / "models" / "eye" / "pair_sizes" / "abc.json").write_text("{}", encoding="utf-8")
    said = []
    got = eye_census.main(tmp_path / "state", say=said.append)
    assert got == {"pairs": 0, "not_read": 1, "weighed": 0, "merges": 0}
    assert sorted(p.name for p in (tmp_path / "state" / "models" / "eye").rglob("*") if p.is_file()) == ["abc.json"]
    assert (tmp_path / "results" / "EYE_CENSUS.md").exists() and "By bits alone 0 twos would merge" in "\n".join(map(str, said))
