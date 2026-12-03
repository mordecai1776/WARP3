# WARP3/projects/pop_growth_lab/tests/test_every_rung_in_every_modality.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/tests/test_every_rung_in_every_modality.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : pop_growth_lab/lab (modalities, eye_path, tasks, path_run, stuck, shapes, measure, moves, paths);
#              behemoth_eye/eye/concepts.py (what the Eye's own concept pair is).
#  Description:
#    A rung is a concept; ONE network - the Eye's concept pair, made as the Eye makes it - is taught it from text,
#    pictures, sound and 3-D together, each piece brought down the Eye's own road (head, looks, adapter) into the
#    shared space. No network is made for a modality.
#  User intention (Andrew, 2026-11-27 16:45): "we need at least text images and audio and 3d"; 17:02: "The test
#    and the eye should be using the same networks. They should not be separated by modality only concept."
# ============================================================================
"""One network a concept, the Eye's own, taught from every modality at once."""
from __future__ import annotations

import time

import numpy as np
import pytest

torch = pytest.importorskip("torch")

from pop_growth_lab.lab.modalities import MODALITIES, ConceptRung, ladder_as_concepts, road
from pop_growth_lab.lab.path_run import task_named
from pop_growth_lab.lab.tasks import LADDER


def test_each_modality_shows_the_two_numbers_in_the_form_its_head_takes():
    draw = np.random.default_rng(1)
    assert set(MODALITIES) == {"text", "picture", "sound samples", "volume"}
    assert MODALITIES["text"](2.0, -2.0, draw).tobytes().decode("utf-8") == "far-high far-low"
    low, high = MODALITIES["picture"](-2.0, -2.0, draw), MODALITIES["picture"](2.0, 2.0, draw)
    assert low.shape == (3, 32, 32) and low.dtype == np.uint8 and low[0].argmax() != high[0].argmax()
    crossings = lambda wave: int(((wave[0, :-1] * wave[0, 1:]) < 0).sum())
    quiet, loud = MODALITIES["sound samples"](-2.0, -2.0, draw), MODALITIES["sound samples"](2.0, 2.0, draw)
    assert crossings(loud) > crossings(quiet) and np.abs(loud).max() > np.abs(quiet).max()
    assert MODALITIES["volume"](0.0, 0.0, draw).shape == (1, 8, 8, 8)


def test_a_piece_of_any_modality_comes_down_the_eyes_road_to_the_row_a_concept_pair_reads():
    from behemoth_eye.eye.concepts import CONCEPT_INPUT
    from behemoth_eye.eye.space import SPACE_WIDTH
    draw, rows = np.random.default_rng(2), {}
    for modality, show in MODALITIES.items():
        began = time.monotonic()
        one, other = road().place(modality, show(1.5, 1.5, draw)), road().place(modality, show(-1.5, -1.5, draw))
        print(f"{modality}: {(time.monotonic() - began) / 2:.3f} s a piece")
        assert one.shape == (CONCEPT_INPUT,) and torch.isfinite(one).all()
        assert float(one[SPACE_WIDTH:].abs().sum()) == 0.0                     # the room for tags: none on a fresh piece
        assert not torch.allclose(one, other)                                   # two different pieces land apart
        rows[modality] = one
    assert {key.split(":")[0] for key in road().adapters.pairs} >= set(MODALITIES)   # the Eye's own adapter for each side


def test_a_rung_is_a_concept_whose_batches_hold_every_modality():
    task = ConceptRung(LADDER[1], pool=16)
    assert task.name == "2_corner/concept" and task.classes == 2
    inputs, spread, names = task.pieces(1, True)
    assert inputs.shape == (16, task.width) and set(names) == set(MODALITIES)
    _numbers, plain = LADDER[1].batch(16, 2)
    assert torch.equal(spread[:, 0], (plain.argmax(1) == 1).float()) and torch.equal(spread.sum(1), torch.ones(16))
    held, _spread = task.batch(64, -1_000_004)
    assert held.shape[0] == 4 and task.batch(8, 1_000_003 + 5)[0].shape == (8, task.width)
    assert torch.equal(task.batch(8, 1_000_008)[0], task.batch(8, 1_000_008)[0])
    assert [t.name for t in ladder_as_concepts()] == [f"{rung.name}/concept" for rung in LADDER]
    assert task_named("3_band/concept").name == "3_band/concept"
    assert task_named("corner_opens/concept@0.500").name == "corner_opens/concept@0.500"


def test_the_network_is_the_eyes_concept_pair_and_the_lab_teaches_grows_and_moves_it():
    from behemoth_eye.eye.concepts import CONCEPT_INPUT, IS, IS_NOT
    from behemoth_eye.pairs.fronts import VECTOR
    from behemoth_eye.pairs.pop_pair import PopPair
    from pop_growth_lab.lab.measure import unseen
    from pop_growth_lab.lab.moves import every_move
    from pop_growth_lab.lab.paths import State, hold, step_from
    from pop_growth_lab.lab.shapes import made
    from pop_growth_lab.lab.stuck import Stuck
    task = ConceptRung(LADDER[1], pool=32)
    stuck = Stuck(task, 1, 8.0, device="cpu", one_node=True)
    net = stuck.again()
    eyes = PopPair("concept:anything", [IS, IS_NOT], VECTOR, "cpu", width=CONCEPT_INPUT).normal
    assert type(net) is type(eyes) and net.kind == eyes.kind == VECTOR and net.width == eyes.width == CONCEPT_INPUT
    assert net.classes == eyes.classes == 2 and net.nodes() == 1
    hold(net)
    seen = unseen(net, task, 1)
    assert 0.0 <= seen["right"] <= 1.0
    start = State(net, [], seen["right"], seen["loss"], stuck.batches)
    got = step_from(start, "grow:heard_where_it_pulls", every_move()["grow:heard_where_it_pulls"], task, 1, 2)
    assert got is None or got.nodes >= start.nodes
    row = made(task, 1, (2,), 0.0, device="cpu", batches=3)
    assert row["shape"] == [2] and row["task"] == "2_corner/concept"
