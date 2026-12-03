# WARP3/projects/pop_growth_lab/tests/test_forms_arrive_and_subgroups_follow_the_data.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/tests/test_forms_arrive_and_subgroups_follow_the_data.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : pop_growth_lab/lab (subgroups, forms, carry, forms_run).
#  Description:
#    The price of a subgroup decides how many there are; description length picks the price - three clear
#    groups are found as three, and the same groups seen in only a few pieces are not split; one Eye-wide price
#    is the fewest bits over all; human use lowers the price until every named form has a subgroup of its own.
#    A form not yet met is withheld from the teaching and still measured. A pair is carried from stretch to
#    stretch. The run reads recovery and subgroups and teaches subgroups as hidden concepts.
#  User intention (Andrew, 2026-11-27 20:11): "there should be some math we can fall all of this back to";
#    20:23: "Both and split always down to at least human use."
# ============================================================================
"""Subgroups by price and description length; forms that arrive over time; recovery."""
from __future__ import annotations

import pytest

torch = pytest.importorskip("torch")

from pop_growth_lab.lab.subgroups import PRICES, at_least_human, dp_means, eye_wide, group_bits, homes, ladder, own, spread_of


def _blobs(each: int, seed: int = 1, wide: float = 0.05) -> tuple:
    draw = torch.Generator().manual_seed(seed)
    middles = torch.tensor([[0.0, 0.0, 0.0], [1.0, 0.0, 1.0], [0.0, 1.0, -1.0]], dtype=torch.double)
    points = torch.cat([middle + wide * torch.randn(each, 3, generator=draw, dtype=torch.double) for middle in middles])
    return points, torch.arange(3).repeat_interleave(each)


def test_the_price_decides_how_many_subgroups_and_description_length_picks_the_price():
    points, truth = _blobs(60)
    whole = spread_of(points)
    assert int(dp_means(points, 4 * whole).max()) + 1 == 1                     # dear: one group
    assert PRICES[0] == float("inf")                                           # the ladder starts with the concept kept whole
    assert int(dp_means(points, whole / 8).max()) + 1 == 3                     # the three
    assert int(dp_means(points, whole / 4096).max()) + 1 > 3                   # cheap: groups of noise
    rungs = ladder(points, truth)
    assert len(rungs) == len(PRICES) and rungs[0]["count"] == 1 and rungs[-1]["count"] >= 3
    assert rungs[own(rungs)]["count"] == 3 and rungs[own(rungs)]["homes"] == 3
    from pop_growth_lab.lab.subgroups import held_out_bits
    assert held_out_bits(points, whole / 8) < held_out_bits(points, float("inf"))            # the three say unseen points better than one
    assert held_out_bits(points, whole / 8) < held_out_bits(points, whole / 4096)             # and far better than groups of noise
    assert group_bits(points, truth) < group_bits(points, torch.zeros(180, dtype=torch.long))
    assert group_bits(points, truth) < group_bits(points, torch.arange(180))  # every point its own group is no bargain


def test_one_group_seen_alone_is_not_split_and_wide_overlapping_groups_stay_one():
    one = _blobs(60)[0][:60]
    assert ladder(one)[own(ladder(one))]["count"] == 1
    mixed, _truth = _blobs(60, wide=2.0)                                      # the three lie inside one another's spread
    assert ladder(mixed)[own(ladder(mixed))]["count"] == 1


def test_the_eye_wide_price_is_one_for_all_and_human_use_is_never_coarser_than_the_named_forms():
    tight, truth = _blobs(60)
    loose, _same = _blobs(60, seed=2, wide=0.3)
    a, b = ladder(tight, truth), ladder(loose, truth)
    wide = eye_wide([a, b])
    assert 0 <= wide < len(PRICES) and sum(r[wide]["bits"] for r in (a, b)) == min(sum(r[at]["bits"] for r in (a, b)) for at in range(len(PRICES)))
    assert a[0]["count"] == 1 and a[0]["homes"] == 1                           # at the dearest price one subgroup holds all three forms
    at = at_least_human(a, 0, 3)
    assert a[at]["homes"] >= 3 and all(r["homes"] < 3 for r in a[:at])         # lowered only as far as it takes
    assert at_least_human(a, own(a), 3) == own(a)                              # already fine enough: left alone
    assert at_least_human(a, 0, 99) == 0 and at_least_human(a, own(a), 99) == own(a)   # cannot be met at any price: the chosen place stands
    assert homes(torch.tensor([0, 0, 1, 1]), torch.tensor([0, 0, 1, 1])) == 2 and homes(torch.tensor([0, 0, 0, 0]), torch.tensor([0, 0, 1, 1])) == 1


def test_a_form_not_yet_met_is_withheld_from_the_teaching_and_still_measured():
    from pop_growth_lab.lab.carry import Carried
    from pop_growth_lab.lab.forms import Forms, right_by_form
    task = Forms(pool=48)
    whole_rows, whole_spread, _by = task.whole(1, True)
    form = task.form_of(1, True)
    assert torch.equal(form >= 0, whole_spread[:, 0] > 0.5) and task.pieces(1, True)[0].shape[0] == 48
    task.meet(("corner",))
    rows, spread, came_by = task.pieces(1, True)
    kept = task.met_rows(1)
    assert rows.shape[0] == int(((form < 0) | (form == 0)).sum()) == len(came_by) < 48 and torch.equal(rows, whole_rows[kept])
    assert int((spread[:, 0] > 0.5).sum()) == int((form == 0).sum())           # the only "is" taught is the form met
    assert task.pieces(1, False)[0].shape[0] == task.whole(1, False)[0].shape[0]   # the measure always holds every form
    assert task.batch(8, 1_000_003 + 5)[0].shape == (8, task.width)
    carried = Carried(task, 1)
    assert carried.teach(3.0) in (True, False)                                 # whether it came to rest; the time is the cap
    first = carried.number
    carried.new_stretch()
    task.meet(("corner", "low_band"))
    carried.teach(3.0)
    got = carried.got()
    assert carried.number > first > 1 and got["batches"] == carried.number and got["spent"] > 0 and got["weights"] > 0
    by_form = right_by_form(carried.net, task, 1)
    assert set(by_form) <= {"corner", "low_band", "far_corner", "is not"} and all(0.0 <= share <= 1.0 for share in by_form.values())


def test_the_run_reads_recovery_and_subgroups_and_teaches_subgroups_as_hidden_concepts():
    from pop_growth_lab.lab import forms_run
    said = []
    rows = forms_run.main(60.0, 1, say=said.append, pool=48, orders=("one then the rest",), reads_each=2)
    kinds = [row["kind"] for row in rows]
    assert 2 <= kinds.count("fresh") <= 2 + 6 and 3 <= kinds.count("reading") <= 6 and kinds.count("subgroups") == 3 and kinds.count("eye_wide") == 1
    assert [row["last_of_stretch"] for row in rows if row["kind"] == "reading"].count(True) == 3      # each stretch ends once: at rest, or at its cap
    groups = [row for row in rows if row["kind"] == "subgroups"]
    assert [row["met"] for row in groups] == [["corner"], ["corner", "low_band"], ["corner", "low_band", "far_corner"]]
    assert all(row["count_human"] >= 1 and row["count_own"] >= 1 and "count_eye_wide" in row for row in groups)
    assert groups[0]["pieces"] <= groups[1]["pieces"] <= groups[2]["pieces"]
    for row in rows:
        if row["kind"] == "hidden":
            assert row["form"] in ("corner", "low_band", "far_corner") and 0.0 < row["form_share"] <= 1.0
    text = "\n".join(str(line) for line in said)
    assert "## Recovery" in text and "## Subgroups as the forms come in" in text and "Eye-wide price" in text
