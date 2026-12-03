# WARP3/projects/pop_growth_lab/tests/test_a_hidden_concept_is_divided_out_and_tried_elsewhere.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/tests/test_a_hidden_concept_is_divided_out_and_tried_elsewhere.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : pop_growth_lab/lab (description, divide, divide_run, concept_world, eye_path).
#  Description:
#    Description length counts a shared part once; the node that took up the load is found from the readings;
#    what a node says becomes a concept of its own on the same pieces, taught to an Eye hidden concept pair that
#    reads the piece alone; it is matched against the known concepts; and the run divides a part out, plugs it
#    back and offers it to another concept.
#  User intention (Andrew, 2026-11-27 20:23): "It becomes something that can be tried everywhere, and is treated
#    like the ones in the eye."
# ============================================================================
"""A part divided out of a concept is an Eye hidden pair, checked against the truth and offered round."""
from __future__ import annotations

import pytest

torch = pytest.importorskip("torch")

from pop_growth_lab.lab.description import data_bits, description_bits, model_bits, whole_bits


def test_description_length_counts_a_shared_part_once_and_more_pieces_make_a_weight_cheaper_against_what_it_saves():
    assert model_bits(10, 1024) == 10 * 0.5 * 10 and data_bits(0.5, 1024) == 512 and description_bits(0.5, 10, 1024) == 562
    alone = whole_bits([(0.5, 100, "corner"), (0.5, 100, "crossed")], 1024)
    shared = whole_bits([(0.5, 40, "corner"), (0.5, 40, "crossed"), (None, 50, "part"), (None, 50, "part")], 1024)
    assert shared < alone and whole_bits([(None, 50, "part"), (None, 50, "part")], 1024) == model_bits(50, 1024)
    saved_few = description_bits(0.6, 10, 64) - description_bits(0.3, 40, 64)            # few pieces: the extra weights do not pay
    saved_many = description_bits(0.6, 10, 65536) - description_bits(0.3, 40, 65536)      # many pieces: they do
    assert saved_few < 0 < saved_many


def _reading(batches, bits, shares):
    return {"batches": batches, "bits": bits, "node_share": shares, "weights": 10}


def test_the_node_that_took_up_the_load_at_the_biggest_step_is_found():
    from pop_growth_lab.lab.divide import taker
    from pop_growth_lab.lab.path_run import task_named
    from pop_growth_lab.lab.shapes import build
    net, _number = build(task_named("2_corner"), 1, (3,), device="cpu")
    from behemoth_eye.pairs.node_reading import active
    a, b, c = active(net.model, 0)
    name = lambda i: f"L0_N{i}"
    readings = [_reading(0, 0.9, {name(a): 0.8, name(b): 0.1, name(c): 0.1}),
                _reading(10, 0.88, {name(a): 0.8, name(b): 0.1, name(c): 0.1}),
                _reading(20, 0.40, {name(a): 0.4, name(b): 0.5, name(c): 0.1}),        # the big step: b took up the load
                _reading(30, 0.39, {name(a): 0.5, name(b): 0.4, name(c): 0.1})]
    assert taker(readings, net) == (0, b)
    gone = [dict(r, node_share={"L0_N999": 1.0} if at == 2 else r["node_share"]) for at, r in enumerate(readings)]
    assert taker(gone, net) == (0, a)                                                  # that node is gone: the one carrying most at the end


def test_a_node_that_is_a_part_scores_and_a_node_that_is_the_whole_answer_scores_nothing():
    from pop_growth_lab.lab.divide import part_score
    draw = torch.Generator().manual_seed(3)
    x = torch.randn(2000, 2, generator=draw)
    a_high, b_high = x[:, 0] > 0, x[:, 1] > 0
    corner, either = a_high & b_high, a_high | b_high
    assert part_score(a_high, corner) > 0.8 and part_score(~a_high, corner) > 0.8      # a part of "and", said either way round
    assert part_score(a_high, either) > 0.8                                             # a part of "or"
    assert part_score(corner, corner) == 0.0 and part_score(~corner, corner) == 0.0     # the whole answer is no part
    assert part_score(torch.ones(2000, dtype=torch.bool), corner) == 0.0                # says the same of every piece
    assert part_score(torch.rand(2000, generator=draw) > 0.5, corner) < 0.2             # tells nothing


def test_what_a_node_says_is_a_hidden_concept_on_the_same_pieces():
    from behemoth_eye.eye.space import SPACE_WIDTH
    from pop_growth_lab.lab.concept_world import concept
    from pop_growth_lab.lab.divide import NodeSays, taker, taught_watched, which_of
    from pop_growth_lab.lab.eye_path import concept_network
    task = concept("corner", pool=16)
    net, got, readings = taught_watched(task, 1, 8.0)
    assert len(readings) == 33 and got["weights"] > 0 and got["spent"] > 0 and "bits" in got
    level, index = taker(readings, net)
    part = NodeSays(task, net, level, index, "part of corner")
    rows, spread, came_by = part.pieces(1, True)
    parent_rows, _spread, parent_came_by = task.pieces(1, True)
    assert came_by == parent_came_by and torch.equal(rows[:, :-SPACE_WIDTH], parent_rows[:, :-SPACE_WIDTH])
    assert float(rows[:, -SPACE_WIDTH:].abs().sum()) == 0.0 and torch.equal(spread.sum(1), torch.ones(16))
    assert part.batch(8, 1_000_003 + 1)[0].shape == (8, task.width) and isinstance(part.splits(1), bool)
    hidden = part.network("t", "cpu")
    eyes = concept_network("t", "cpu", kind="hidden")
    assert hidden.name == eyes.name and hidden.name.startswith("hidden:") and hidden.width == task.width
    name, share, opposite = which_of(part, 1)
    assert name in {"a_high", "b_high", "a_mid", "corner", "crossed", "band_and_b", "corner_or_band"} and 0.5 <= share <= 1.0
    assert which_of(task, 1) == ("corner", 1.0, False)                                  # a concept matches itself wholly


def test_the_run_divides_a_part_out_plugs_it_back_and_offers_it():
    from pop_growth_lab.lab import divide_run
    said = []
    rows = divide_run.main(80.0, 1, say=said.append, pool=16, parents=("corner",), offer_to=("a_high", "crossed"))
    kinds = [row["kind"] for row in rows]
    assert kinds.count("alone") == 7
    if "divided" in kinds:
        cut = next(row for row in rows if row["kind"] == "divided")
        assert cut["parent"] == "corner" and cut["true_parts"] == ["a_high", "b_high"] and isinstance(cut["kept"], bool)
        assert cut["with_part_bits"] > 0 and cut["alone_bits"] > 0
        assert [row["concept"] for row in rows if row["kind"] == "offered"] == ["a_high", "crossed"]
    else:
        assert "not divided" in kinds
    text = "\n".join(str(line) for line in said)
    assert "divided out of" in text and "description length" in text
