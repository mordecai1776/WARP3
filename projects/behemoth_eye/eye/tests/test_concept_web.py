# WARP3/projects/behemoth_eye/eye/tests/test_concept_web.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_concept_web.py
#  Used by   : pytest
#  Uses      : eye/eye.py, eye/warp_eye.py, eye/book.py.
#  Description:
#    Tests for the Eye's concept web: nodes, edges, hierarchy groups,
#    tasks, standing relations, load order, and export to concept_web.json.
# ============================================================================
from __future__ import annotations

import json
from pathlib import Path

import torch

from projects.behemoth_eye.eye.eye import Eye
from projects.behemoth_eye.eye.warp_eye import EyeBook, WarpEye
from projects.behemoth_eye.pairs.fronts import VECTOR


def test_concept_web_structure_and_nodes():
    """Intention: the concept web exposes nodes for defined concepts, synthetic holders, and tasks."""
    eye = Eye(slots=2, device="cpu")
    eye.define("bear", "a large mammal", "Andrew")
    eye.define("wolf", "a canine predator", "Andrew")
    eye.concepts.add_holder(["fur", "claws"], "data")

    web = eye.concept_web(side="concepts")
    assert "nodes" in web and "edges" in web and "groups" in web and "stats" in web
    assert web["stats"]["nodes"] >= 3

    node_by_id = {n["id"]: n for n in web["nodes"]}
    assert "bear" in node_by_id
    assert node_by_id["bear"]["kind"] == "concept"
    assert node_by_id["bear"]["definition"] == "a large mammal"
    assert node_by_id["bear"]["defined_by"] == "Andrew"

    assert "wolf" in node_by_id
    assert node_by_id["wolf"]["kind"] == "concept"

    holder_nodes = [n for n in web["nodes"] if n["kind"] == "synthetic"]
    assert len(holder_nodes) >= 1
    assert "fur" in holder_nodes[0]["holds"]


def test_concept_web_relations_and_reaffirm():
    """Intention: reaffirm writes relations and updates hierarchy, creating edges in the web."""
    eye = Eye(slots=2, device="cpu")
    eye.define("day", "daytime with sun", "Andrew")
    eye.define("night", "nighttime with moon", "Andrew")

    # Reaffirm with dummy rows matching CONCEPT_INPUT (512)
    g = torch.Generator().manual_seed(42)
    rows = torch.randn(10, 512, generator=g)
    gap = eye.reaffirm(["day", "night"], rows, weight=1.0)
    assert isinstance(gap, float)

    web = eye.concept_web(side="concepts", min_weight=0.0)
    assert web["stats"]["concepts_sets"] == 1
    # Check that edges connect day and night
    edge = [e for e in web["edges"] if (e["source"] == "day" and e["target"] == "night")
            or (e["source"] == "night" and e["target"] == "day")]
    assert len(edge) == 1
    assert "value" in edge[0]
    assert "synonym" in edge[0]
    assert "opposite" in edge[0]
    assert "broader" in edge[0]
    assert "shared" in edge[0]


def test_warp_eye_concept_web_and_save(tmp_path: Path):
    """Intention: WarpEye exposes concept_web and saves concept_web.json alongside hierarchy.json."""
    state = tmp_path / "state"
    book = EyeBook(state)
    g = torch.Generator().manual_seed(0)
    rows = torch.randn(10, 256, generator=g)
    labels = ["positive", "negative"] * 5
    book.learn("decide: test", rows, labels, ["positive", "negative"], VECTOR)

    warp = book.warp
    web = warp.concept_web()
    assert isinstance(web, dict)
    assert "nodes" in web and "edges" in web and "stats" in web

    # Test saving writes concept_web.json
    warp.save()
    concept_web_file = state / "models" / "eye" / "concept_web.json"
    assert concept_web_file.exists()

    saved_web = json.loads(concept_web_file.read_text(encoding="utf-8"))
    assert "nodes" in saved_web
    assert "edges" in saved_web
    assert "stats" in saved_web
    WarpEye.forget(state)


def test_hidden_and_synthetic_pairs_have_lines_and_help_master():
    """Intention: hidden and synthetic network pairs can have their line like concept models
    added to them to where anything can help with anything that helps it in the master.
    """
    eye = Eye(slots=2, device="cpu")
    # Add concept model, hidden pair, and synthetic pair
    c_pair = eye.define("hot", "high temperature", "Andrew")
    h_pair = eye.concepts.add_hidden(["data_example_1"])
    s_pair = eye.concepts.add_synthetic("blaze", "raw observation")

    # Verify line attributes and methods on ConceptPair
    assert hasattr(c_pair, "line") and hasattr(c_pair, "lines")
    assert hasattr(h_pair, "line") and hasattr(h_pair, "lines")
    assert hasattr(s_pair, "line") and hasattr(s_pair, "lines")

    # Add lines to hidden and synthetic pairs
    h_pair.add_line("hidden 1", (0.5, 0.5), (1.0, 1.0), 0.9)
    s_pair.add_line("blaze", (0.2, 0.8), (0.5, 0.5), 0.85)

    assert len(h_pair.line) == 1
    assert len(s_pair.line) == 1

    # Take a web piece and verify tags contain their lines
    from projects.behemoth_eye.eye.heads import WEB
    data, meta = eye.heads.readers[WEB].read({"sun": 1.0, "flame": 1.0})
    taken = eye.heads.take(WEB, data, meta)

    tags, tokens = eye.token_layer(taken)
    tag_names = {t.name for t in tags.tags}
    tag_looks = {t.look for t in tags.tags}

    assert "hidden 1" in tag_names
    assert "blaze" in tag_names
    assert "hidden line" in tag_looks
    assert "synthetic line" in tag_looks

    # In see(), pooled tags feed directly into master_in
    seen = eye.see(taken)
    assert seen.master is not None
    assert seen.master_input is not None

