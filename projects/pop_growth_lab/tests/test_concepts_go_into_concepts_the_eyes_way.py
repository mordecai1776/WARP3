# WARP3/projects/pop_growth_lab/tests/test_concepts_go_into_concepts_the_eyes_way.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/tests/test_concepts_go_into_concepts_the_eyes_way.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : pop_growth_lab/lab (concept_world, plug_run, shapes); behemoth_eye/eye (space, node_tags).
#  Description:
#    The world's concepts say truly what they are made of and can be taught bottom up; a taught lower concept
#    goes into a higher one as the Eye's tags do - its name at its strength and its loud nodes, only where it
#    fires, in the tag half, with nothing's width changed; and the run sets alone beside plugged.
#  User intention (Andrew, 2026-11-27 20:23): "They should go in the same way the eye puts in the networks into
#    each other."
# ============================================================================
"""A lower concept is put into a higher one as a tag and node tags, the Eye's own way."""
from __future__ import annotations

import pytest

torch = pytest.importorskip("torch")

from pop_growth_lab.lab.concept_world import WORLD, Learned, concept, levels, plugged


def test_the_world_is_layered_and_each_concept_is_truly_made_of_its_parts():
    order = levels()
    assert set(order) == set(WORLD) and all(order.index(part) < order.index(name) for name in WORLD for part in WORLD[name][1])
    x = torch.randn(4000, 8, generator=torch.Generator().manual_seed(1))
    is_ = {name: WORLD[name][0](x).bool() for name in WORLD}
    assert torch.equal(is_["corner"], is_["a_high"] & is_["b_high"])
    assert torch.equal(is_["crossed"], is_["a_high"] == is_["b_high"])
    assert torch.equal(is_["band_and_b"], is_["a_mid"] & is_["b_high"])
    assert torch.equal(is_["corner_or_band"], is_["corner"] | is_["band_and_b"])


def test_a_taught_lower_concept_goes_in_as_the_eyes_tags_do():
    from behemoth_eye.eye.node_tags import loud_rows
    from behemoth_eye.eye.space import SPACE_WIDTH, names_vector
    from behemoth_eye.pairs.node_reading import node_outputs
    from pop_growth_lab.lab.plug_run import taught
    low_task = concept("a_high", pool=16)
    net, got = taught(low_task, 1, 6.0)
    lower = Learned("a_high", low_task, net)
    rows, _spread, _names = low_task.pieces(1, True)
    tags = lower.tags_for(rows)
    assert tags.shape == (16, SPACE_WIDTH)
    net.model.train(False)
    with torch.no_grad():
        _f, outputs, logits = node_outputs(net.model, rows.float().to(net.device))
        chance = torch.softmax(logits.float(), dim=1)
        strength = (chance[:, 0] - chance[:, 1]).cpu()
        nodes = loud_rows(outputs, net.model)
    for row in range(16):
        if float(strength[row]) > 0:                    # it fires: its name and its loud nodes, by the Eye's own vector of names
            said = {"a_high": float(strength[row]), **{f"a_high#L{l}N{i}": v for l, i, v in nodes[row]}}
            assert torch.allclose(tags[row], names_vector(said), atol=1e-6)
        else:                                           # it does not fire: nothing is put on the place
            assert float(tags[row].abs().sum()) == 0.0
    upper = plugged("corner", [lower], pool=16)
    assert upper.name == "corner/concept+a_high" and upper.width == low_task.width          # nothing's width changes
    plain, _s, _n = concept("corner", pool=16).pieces(1, True)
    with_tags, spread, _n2 = upper.pieces(1, True)
    assert torch.equal(with_tags[:, :-SPACE_WIDTH], plain[:, :-SPACE_WIDTH])                 # the same pieces down the same road
    assert torch.allclose(with_tags[:, -SPACE_WIDTH:], tags) and float(plain[:, -SPACE_WIDTH:].abs().sum()) == 0.0
    assert upper.batch(8, 1_000_003 + 2)[0].shape == (8, upper.width)


def test_the_run_teaches_the_world_bottom_up_and_sets_alone_beside_plugged():
    from pop_growth_lab.lab import plug_run
    said = []
    rows = plug_run.main(60.0, 1, say=said.append, pool=16)
    ways = {(row["concept"], row["way"]) for row in rows}
    assert {(name, "alone") for name in WORLD} <= ways
    assert {(name, "plugged") for name in WORLD if WORLD[name][1]} <= ways
    assert all(row["weights"] > 0 and row["spent"] > 0 and 0.0 <= row["right"] <= 1.0 for row in rows)
    upper = next(row for row in rows if row["concept"] == "corner_or_band" and row["way"] == "plugged")
    assert upper["task"] == "corner_or_band/concept+corner+band_and_b"
    text = "\n".join(str(line) for line in said)
    assert "| corner | a_high + b_high |" in text and "the whole world's weights" in text
