# WARP2/projects/behemoth_eye/eye/tests/test_training_is_spent_where_it_is_fastest.py
#
# Intention (Andrew, 2026-11-08 09:55, "look for possible improvements"; BUILD_LOG
# 1377): the Eye's small concept pairs live on whichever device this machine
# measures faster for them (on this PC the processor, 3-4x the card), and the
# tensegrity round's planning gives exactly the same answers faster. Fails on
# the old code (no small_device; no kept kinds or kept responses).

from __future__ import annotations

import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.concepts import ConceptBook  # noqa: E402
from behemoth_eye.eye.small_device import small_device  # noqa: E402
from behemoth_eye.eye.tensegrity import field_map, objective  # noqa: E402


def test_the_small_pairs_go_where_they_are_measured_faster():
    assert small_device("cpu") == "cpu"
    card_slow = lambda d: 0.022 if str(d).startswith("cuda") else 0.006  # noqa: E731 - the measured step times
    card_fast = lambda d: 0.002 if str(d).startswith("cuda") else 0.006  # noqa: E731
    assert small_device("cuda", timer=card_slow) == "cpu"
    assert small_device("cuda", timer=card_fast) == "cuda"
    assert ConceptBook(device="cpu").device == "cpu"


def test_a_plan_as_weights_keeps_the_later_unit_when_units_share_an_example():
    assert field_map.expanded([[0, 2], [1]], [2.0, 5.0], 4).tolist() == [2.0, 5.0, 2.0, 0.0]
    assert field_map.expanded([[0, 1], [1, 3]], [2.0, 5.0], 4).tolist() == [2.0, 5.0, 0.0, 5.0]


def test_the_kinds_are_found_once_and_score_the_same():
    kinds = torch.tensor([0, 1, 1, 0, 2])
    values = torch.tensor([0.5, 1.0, 3.0, 1.5, 4.0])
    expected = float(torch.stack([values[kinds == k].mean() for k in torch.unique(kinds)]).mean())
    assert objective._by_kind(values, kinds) == expected
    assert objective._masks(kinds) is objective._masks(kinds)
    other = torch.tensor([1, 1, 0, 0, 0])
    assert objective._by_kind(values, other) == float(torch.stack([values[other == k].mean() for k in (0, 1)]).mean())


def test_a_units_response_is_kept_until_it_is_measured_again():
    start = torch.zeros(3)
    m = field_map.InfluenceMap(start, torch.zeros(1), torch.tensor([0, 1, 1]), torch.tensor([0]), 0.7)
    m.record_unit([0], 1, torch.tensor([1.0, 0.0, 0.0]), torch.zeros(1))
    first = m.additive([[0]], [1.0])
    assert m._response([0], 1.0) is m._response([0], 1.0)
    m.record_unit([0], 1, torch.tensor([2.0, 0.0, 0.0]), torch.zeros(1))
    assert m.additive([[0]], [1.0]).tolist() == [2.0, 0.0, 0.0] and first.tolist() == [1.0, 0.0, 0.0]


def test_the_real_measuring_runs():
    # Intention (BUILD_LOG 1431, fixed the same day): the measuring itself must run - it imported VECTOR from the
    # wrong place, and the test above only used a stand-in timer, so the fault was not seen until the card was used.
    from behemoth_eye.eye.small_device import _seconds_a_step
    assert _seconds_a_step("cpu", 2) > 0.0
