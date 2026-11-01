# WARP2/warp2/ui/tests/test_kg_tab.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/ui/tests/test_kg_tab.py
#  Used by   : pytest
#  Uses      : warp2.ui.observer, warp2.ui.snapshot, warp2.ui.theme
#  Description:
#    Verification suite for the Knowledge Graph Cockpit Tab, visual palette,
#    snapshot KG extraction, and interactive canvas layout.
#  User intention (Andrew):
#    The cockpit is how he watches the machine without stopping it. WARP's
#    cockpit froze because it gathered on the UI thread; these tests hold the
#    palette, the headless gather and the canvas layout to what they claim, so
#    a tab that looks right cannot be one that reads wrong.
# ============================================================================
from __future__ import annotations

import ast
from pathlib import Path
import tkinter as tk
import pytest

from warp2.ui.theme import (
    EDGE_ALTERNATIVE,
    EDGE_CONTAINS,
    EDGE_DEFINES,
    EDGE_DEPENDS,
    EDGE_DERIVES,
    EDGE_SUPPORTS,
    NODE_ALTERNATIVE,
    NODE_AREA,
    NODE_COMPONENT,
    NODE_CONCEPT,
    NODE_FINDING,
    NODE_POINT,
    NODE_RECIPE,
    NODE_SELECTED,
    RELATION_DESCRIPTIONS,
    relation_description,
)
from warp2.ui.snapshot import ObserverSnapshot


def test_kg_theme_definitions():
    """Verify KG colors and closed relation descriptions."""
    for color in (
        NODE_CONCEPT,
        NODE_ALTERNATIVE,
        NODE_AREA,
        NODE_COMPONENT,
        NODE_FINDING,
        NODE_RECIPE,
        NODE_POINT,
        NODE_SELECTED,
    ):
        assert color.startswith("#") and len(color) == 7

    for color in (
        EDGE_SUPPORTS,
        EDGE_ALTERNATIVE,
        EDGE_DERIVES,
        EDGE_DEPENDS,
        EDGE_DEFINES,
        EDGE_CONTAINS,
    ):
        assert color.startswith("#") and len(color) == 7

    assert relation_description("derives") == "Reasoning derivation or lineage fact"
    assert relation_description("alternative_to") == "Substituted or competing approach"
    assert relation_description("defines") == "Concept / schema / entity definition"
    assert relation_description("contains") == "Containment or membership"
    assert relation_description("unknown_rel") == "Knowledge graph relation"
    assert "derives" in RELATION_DESCRIPTIONS
    assert "supports" in RELATION_DESCRIPTIONS
    assert "defines" in RELATION_DESCRIPTIONS


def test_kg_snapshot_read_empty(tmp_path: Path):
    """Verify _read_kg gracefully returns empty structures when store is empty or absent."""
    root = tmp_path / "root"
    state = tmp_path / "state"
    root.mkdir(parents=True)
    state.mkdir(parents=True)

    gatherer = ObserverSnapshot(root, state)
    kg = gatherer._read_kg()

    assert kg["total_facts"] == 0
    assert kg["total_historical"] == 0
    assert isinstance(kg["relations"], dict)
    assert isinstance(kg["concepts"], list)
    assert isinstance(kg["alternatives"], list)
    assert isinstance(kg["areas"], list)
    assert isinstance(kg["findings"], list)
    assert isinstance(kg["recipes"], list)
    assert isinstance(kg["points"], list)
    assert isinstance(kg["nodes"], list)
    assert isinstance(kg["edges"], list)


def test_kg_snapshot_get_entity_subgraph_empty(tmp_path: Path):
    """Verify get_entity_subgraph returns structured fallback when store is empty."""
    root = tmp_path / "root"
    state = tmp_path / "state"
    root.mkdir(parents=True)
    state.mkdir(parents=True)

    gatherer = ObserverSnapshot(root, state)
    sub = gatherer.get_entity_subgraph("concept:test_entity", depth=1)

    assert sub["subject"] == "concept:test_entity"
    assert sub["inbound"] == []
    assert sub["outbound"] == []
    assert sub["history"] == []
    assert sub["sub_nodes"] == ["concept:test_entity"]
    assert sub["sub_edges"] == []


def test_observer_window_ast_structure():
    """Verify ObserverWindow includes all KG builder, canvas, and event handler methods."""
    where = Path(__file__).resolve().parents[1] / "observer.py"
    tree = ast.parse(where.read_text(encoding="utf-8"))
    window = next(
        node for node in ast.walk(tree)
        if isinstance(node, ast.ClassDef) and node.name == "ObserverWindow"
    )
    methods = {node.name for node in window.body if isinstance(node, ast.FunctionDef)}

    required_methods = {
        "_build_kg_tab",
        "_on_kg_domain_changed",
        "_on_kg_search_changed",
        "_on_kg_back",
        "_on_kg_forward",
        "_on_kg_full_domain",
        "_reset_kg_layout",
        "_toggle_temporal_history",
        "_focus_subgraph",
        "_redraw_kg_canvas",
        "_find_node_at",
        "_on_canvas_click",
        "_on_canvas_double_click",
        "_on_canvas_drag",
        "_on_canvas_release",
        "_inspect_node",
        "_on_tree_select",
        "_on_connections_select",
        "_refresh_kg",
    }
    missing = required_methods - methods
    assert not missing, f"Missing required KG methods on ObserverWindow: {missing}"

    # Verify _refresh calls _refresh_kg
    refresh_fn = next(node for node in window.body if isinstance(node, ast.FunctionDef) and node.name == "_refresh")
    refresh_calls = [ast.dump(n) for n in ast.walk(refresh_fn) if isinstance(n, ast.Call)]
    assert any("_refresh_kg" in c for c in refresh_calls), "_refresh must call _refresh_kg"


def test_kg_tab_ui_components(tmp_path: Path, monkeypatch):
    """Test instantiating ObserverWindow and verifying KG tab widgets and refresh behavior."""
    monkeypatch.setenv("WARP2_RUNTIME_DIR", str(tmp_path / "runtime"))
    root = tmp_path / "root"
    state = tmp_path / "state"
    root.mkdir(parents=True)
    state.mkdir(parents=True)

    from warp2.ui.observer import ObserverWindow

    try:
        app = ObserverWindow(root, state)
    except tk.TclError:
        pytest.skip("Tkinter display not available in current environment")
        return

    try:
        app.tk_root.withdraw()  # keep hidden during test

        # Tab check: Notebook should have Knowledge Graph and Problem Web tabs
        tab_names = [app.notebook.tab(i, "text") for i in range(app.notebook.index("end"))]
        assert "Knowledge Graph" in tab_names
        assert "Problem Web" in tab_names
        assert len(tab_names) >= 6

        # Check widget attributes exist
        assert hasattr(app, "kg_canvas")
        assert hasattr(app, "cmb_kg_domain")
        assert hasattr(app, "ent_kg_search")
        assert hasattr(app, "btn_kg_back")
        assert hasattr(app, "btn_kg_forward")
        assert hasattr(app, "btn_kg_full_domain")
        assert hasattr(app, "btn_kg_reset")
        assert hasattr(app, "lbl_kg_total_facts")
        assert hasattr(app, "lbl_kg_concept_count")
        assert hasattr(app, "lbl_kg_canvas_status")
        assert hasattr(app, "kg_inspect_title")
        assert hasattr(app, "kg_inspect_kind")
        assert hasattr(app, "kg_inspect_id")
        assert hasattr(app, "kg_inspect_conf_bar")
        assert hasattr(app, "kg_inspect_conf_lbl")
        assert hasattr(app, "kg_inspect_def")
        assert hasattr(app, "tree_kg_inspect_connections")
        assert hasattr(app, "tree_kg_inspect_history")
        assert hasattr(app, "btn_kg_focus_subgraph")
        assert hasattr(app, "btn_kg_toggle_history")

        # 6 sub-notebook tables
        assert hasattr(app, "tree_kg_concepts")
        assert hasattr(app, "tree_kg_architecture")
        assert hasattr(app, "tree_kg_findings")
        assert hasattr(app, "tree_kg_recipes")
        assert hasattr(app, "tree_kg_points")
        assert hasattr(app, "tree_kg_relations")

        # Mock KG data feed
        sample_kg = {
            "total_facts": 1250,
            "total_historical": 1400,
            "relations": {"derives": 800, "supports": 250, "alternative_to": 200},
            "concepts": [
                {
                    "id": "concept:neural_dispatch",
                    "name": "Neural Dispatch",
                    "definition": "Direct dynamic dispatch mechanism",
                    "alternative_to": "",
                    "confidence": 950,
                    "source_url": "doc://dispatch",
                },
                {
                    "id": "concept:rule_dispatch",
                    "name": "Rule Dispatch",
                    "definition": "Deterministic lookup fallback",
                    "alternative_to": "concept:neural_dispatch",
                    "confidence": 800,
                    "source_url": "",
                },
            ],
            "alternatives": [{"target": "concept:neural_dispatch", "paths": "concept:rule_dispatch"}],
            "areas": [
                {
                    "id": "area:dispatch",
                    "name": "dispatch",
                    "project": "warp2",
                    "dependencies": ["area:store"],
                    "supports": ["area:planner"],
                },
            ],
            "findings": [
                {
                    "id": "finding:best_dispatch",
                    "question": "what is the best known practice for dynamic dispatch",
                    "finding": "Use token-based routing with rule-based fallback",
                    "confidence": 900,
                    "source_url": "https://example.com/findings",
                    "found_at": "2026-09-09",
                },
            ],
            "recipes": [
                {
                    "id": "recipe:fast_hash",
                    "name": "fast_hash.py",
                    "from_file": "warp2/store/hash.py",
                    "proved_by": "test_hash.py",
                    "bytes": "420",
                    "used": "5",
                    "served": "12",
                    "offered": "15",
                    "promoted_at": "2026-09-08",
                },
            ],
            "points": [
                {
                    "id": "point:dispatch",
                    "name": "dispatch",
                    "occurrences": 42,
                    "kind": "point",
                },
            ],
            "nodes": [
                {
                    "id": "concept:neural_dispatch",
                    "label": "Neural Dispatch",
                    "domain": "concept",
                    "kind": "concept",
                    "definition": "Direct dynamic dispatch mechanism",
                    "details": {"confidence": 950},
                },
                {
                    "id": "concept:rule_dispatch",
                    "label": "Rule Dispatch",
                    "domain": "concept",
                    "kind": "alternative",
                    "definition": "Deterministic lookup fallback",
                    "details": {"alternative_to": "concept:neural_dispatch", "confidence": 800},
                },
                {
                    "id": "area:dispatch",
                    "label": "dispatch",
                    "domain": "architecture",
                    "kind": "area",
                    "definition": "Project Area: dispatch",
                    "details": {"project": "warp2"},
                },
                {
                    "id": "finding:best_dispatch",
                    "label": "best dispatch",
                    "domain": "research",
                    "kind": "finding",
                    "definition": "what is the best known practice for dynamic dispatch",
                    "details": {"confidence": 900},
                },
                {
                    "id": "recipe:fast_hash",
                    "label": "Recipe: fast_hash.py",
                    "domain": "cookbook",
                    "kind": "recipe",
                    "definition": "Proven code recipe",
                    "details": {},
                },
                {
                    "id": "point:dispatch",
                    "label": "dispatch",
                    "domain": "overgraph",
                    "kind": "point",
                    "definition": "Overgraph point",
                    "details": {"occurrences": 42},
                },
            ],
            "edges": [
                {"from": "concept:neural_dispatch", "to": "area:dispatch", "relation": "supports"},
                {"from": "concept:rule_dispatch", "to": "concept:neural_dispatch", "relation": "alternative_to"},
                {"from": "recipe:fast_hash", "to": "area:dispatch", "relation": "defines"},
            ],
        }

        mock_snap = {
            "halted": False,
            "worker_running": True,
            "ledger": {"done": 10, "open": 5, "sunk": 1, "total": 16, "share_done": 0.625},
            "models": [],
            "open_items": [],
            "projects": [],
            "recent": [],
            "gate": {"status": "CHECKED"},
            "kg": sample_kg,
        }

        # Invoke refresh
        app._refresh_kg(mock_snap)

        assert "1,250" in app.lbl_kg_total_facts.cget("text")
        assert "Concepts: 2" in app.lbl_kg_concept_count.cget("text")

        # Check sub-notebook tables populated
        assert len(app.tree_kg_concepts.get_children()) == 2
        assert len(app.tree_kg_architecture.get_children()) == 1
        assert len(app.tree_kg_findings.get_children()) == 1
        assert len(app.tree_kg_recipes.get_children()) == 1
        assert len(app.tree_kg_points.get_children()) == 1
        assert len(app.tree_kg_relations.get_children()) == 3

        # Test node inspection
        app._inspect_node("concept:rule_dispatch")
        assert app.kg_inspect_title.cget("text") == "Rule Dispatch"
        assert "[ALTERNATIVE]" in app.kg_inspect_kind.cget("text")
        assert "concept:rule_dispatch" in app.kg_inspect_id.cget("text")
        assert "Deterministic lookup fallback" in app.kg_inspect_def.cget("text")

        # Test domain switching
        app.cmb_kg_domain.set("💡 Concepts, Alternatives & Definitions")
        app._on_kg_domain_changed()
        assert "Concepts" in app._kg_domain

        # Test focus subgraph drill-down
        app._focus_subgraph("concept:neural_dispatch")
        assert app._kg_focused_node == "concept:neural_dispatch"
        assert "Focused Subgraph" in app._kg_domain

        # Test navigation breadcrumbs
        assert len(app._kg_history_stack) >= 1
        app._on_kg_back()
        app._on_kg_forward()
        app._on_kg_full_domain()
        assert "All Domains & Unified Topology" in app._kg_domain

        # Test temporal history toggle
        initial_visible = app._kg_show_temporal_history
        app._toggle_temporal_history()
        assert app._kg_show_temporal_history != initial_visible
        app._toggle_temporal_history()

        # Test hit testing
        app._kg_positions["concept:neural_dispatch"] = (100.0, 100.0)
        hit = app._find_node_at(105.0, 102.0)
        assert hit == "concept:neural_dispatch"
        no_hit = app._find_node_at(400.0, 400.0)
        assert no_hit is None

    finally:
        app._closing = True
        try:
            app.tk_root.destroy()
        except Exception:
            pass


def test_kg_snapshot_with_real_store(tmp_path: Path):
    """Verify _read_kg and get_entity_subgraph with a populated real Store."""
    from warp2.store.store import Store

    state_dir = tmp_path / "state"
    root_dir = tmp_path / "root"
    state_dir.mkdir(parents=True)
    root_dir.mkdir(parents=True)

    store = Store(state_dir / "store", run="test_r1", stamp={"code": "abc", "clauses": "gate-v1"})

    # Assert concepts
    store.assert_fact("concept:vector_index", "has", attr="name", value="Vector Index")
    store.assert_fact(
        "concept:vector_index",
        "has",
        attr="definition",
        value="Hierarchical Navigable Small World vector search graph",
    )
    store.assert_fact("concept:hnsw", "has", attr="name", value="HNSW")
    store.assert_fact(
        "concept:hnsw",
        "has",
        attr="definition",
        value="Approximate nearest neighbor graph search algorithm",
    )
    store.assert_fact(
        "concept:hnsw",
        "has",
        attr="alternative_to",
        value="concept:vector_index",
    )

    # Assert architecture
    store.assert_fact("area:warp2/retrieval", "depends_on", "area:warp2/store", confidence=900)
    store.assert_fact("concept:vector_index", "supports", "area:warp2/retrieval", confidence=850)

    # Assert finding
    store.assert_fact(
        "finding:vec_bench",
        "has",
        attr="question",
        value="what is the best known practice for vector indexing",
    )
    store.assert_fact(
        "finding:vec_bench",
        "has",
        attr="summary",
        value="Use cosine distance with 64 M-neighbors in memory",
    )
    store.assert_fact("finding:vec_bench", "supports", "area:warp2/retrieval", confidence=800)

    # Assert recipe
    store.assert_fact("recipe:fast_hash", "has", attr="from", value="warp2/store/hash.py")
    store.assert_fact("recipe:fast_hash", "has", attr="proved_by", value="test_hash.py")
    store.assert_fact("recipe:fast_hash", "has", attr="served", value="15")

    # Assert overgraph point
    store.assert_fact("point:vector_search", "has", attr="weight", value="10")

    gatherer = ObserverSnapshot(root_dir, state_dir)
    kg = gatherer._read_kg()

    assert kg["total_facts"] >= 10
    assert len(kg["concepts"]) >= 2
    assert len(kg["alternatives"]) >= 1
    assert any(a["target"] == "concept:vector_index" for a in kg["alternatives"])
    assert len(kg["areas"]) >= 1
    assert len(kg["findings"]) >= 1
    assert len(kg["recipes"]) >= 1
    assert len(kg["points"]) >= 1
    assert len(kg["nodes"]) >= 5
    assert len(kg["edges"]) >= 2

    # Verify bidirectional subgraph queries
    sub = gatherer.get_entity_subgraph("concept:vector_index", depth=1)
    assert sub["subject"] == "concept:vector_index"
    assert len(sub["outbound"]) >= 1
    assert any(o["target"] == "area:warp2/retrieval" for o in sub["outbound"])
    assert len(sub["history"]) >= 2
    assert "concept:vector_index" in sub["sub_nodes"]
    assert "area:warp2/retrieval" in sub["sub_nodes"]


def test_kg_composite_nodes_and_edges(tmp_path: Path):
    """Verify that composite recipes and skills are extracted as composite nodes with composition edges."""
    from warp2.store.store import Store

    root_dir = tmp_path / "root"
    state_dir = tmp_path / "state"
    root_dir.mkdir(parents=True)
    state_dir.mkdir(parents=True)

    store = Store(state_dir / "store", run="test_r1", stamp={"code": "abc", "clauses": "gate-v1"})

    # Base recipe and composite recipe
    store.assert_fact("recipe:base_parser", "has", attr="kind", value="recipe")
    store.assert_fact("recipe:base_parser", "has", attr="from", value="pkg/parse.py")
    store.assert_fact("recipe:base_parser", "has", attr="proved_by", value="test_parse.py")

    store.assert_fact("recipe:comp_pipeline", "has", attr="kind", value="recipe")
    store.assert_fact("recipe:comp_pipeline", "has", attr="composite", value="true")
    store.assert_fact("recipe:comp_pipeline", "has", attr="composes", value="recipe:base_parser,recipe:base_filter")
    store.assert_fact("recipe:comp_pipeline", "has", attr="from", value="composite/parse+filter")
    store.assert_fact("recipe:comp_pipeline", "derives", "recipe:base_parser")
    store.assert_fact("recipe:comp_pipeline", "depends_on", "recipe:base_parser")

    # Base skill and composite skill
    store.assert_fact("skill:unit_a", "has", attr="kind", value="skill")
    store.assert_fact("skill:unit_a", "has", attr="intention", value="Unit A capability")

    store.assert_fact("skill:comp_ab", "has", attr="kind", value="skill")
    store.assert_fact("skill:comp_ab", "has", attr="composite", value="true")
    store.assert_fact("skill:comp_ab", "has", attr="composed_of", value="unit_a,unit_b")
    store.assert_fact("skill:comp_ab", "has", attr="intention", value="Composite AB orchestration")
    store.assert_fact("skill:comp_ab", "derives", "skill:unit_a")
    store.assert_fact("skill:comp_ab", "depends_on", "skill:unit_a")

    gatherer = ObserverSnapshot(root_dir, state_dir)
    kg = gatherer._read_kg()

    nodes_by_id = {n["id"]: n for n in kg["nodes"]}

    # Verify composite recipe node
    assert "recipe:comp_pipeline" in nodes_by_id
    comp_r_node = nodes_by_id["recipe:comp_pipeline"]
    assert comp_r_node["kind"] == "composite_recipe"
    assert "⚙️ Comp:" in comp_r_node["label"]

    # Verify composite skill node
    assert "skill:comp_ab" in nodes_by_id
    comp_s_node = nodes_by_id["skill:comp_ab"]
    assert comp_s_node["kind"] == "composite_skill"
    assert "🧩 Comp:" in comp_s_node["label"]

    # Verify edge relations include derives and depends_on between skills and recipes
    edge_pairs = {(e["from"], e["to"], e["relation"]) for e in kg["edges"]}
    assert ("recipe:comp_pipeline", "recipe:base_parser", "derives") in edge_pairs
    assert ("recipe:comp_pipeline", "recipe:base_parser", "depends_on") in edge_pairs
    assert ("skill:comp_ab", "skill:unit_a", "derives") in edge_pairs
    assert ("skill:comp_ab", "skill:unit_a", "depends_on") in edge_pairs


def test_kg_zoom_and_pan_controls(tmp_path: Path, monkeypatch):
    """Verify Zoom, Pan, Fit View, and Hover spotlight state management."""
    monkeypatch.setenv("WARP2_RUNTIME_DIR", str(tmp_path / "runtime"))
    root = tmp_path / "root"
    state = tmp_path / "state"
    root.mkdir(parents=True)
    state.mkdir(parents=True)

    from warp2.ui.observer import ObserverWindow

    try:
        app = ObserverWindow(root, state)
    except tk.TclError:
        pytest.skip("Tkinter display not available")
        return

    try:
        app.tk_root.withdraw()

        # Check new toolbar buttons exist
        assert hasattr(app, "btn_kg_zoom_in")
        assert hasattr(app, "btn_kg_zoom_out")
        assert hasattr(app, "btn_kg_fit")
        assert hasattr(app, "btn_kg_relax")
        assert hasattr(app, "tree_kg_problems")

        # Test initial zoom
        assert app._kg_zoom == 1.0
        assert app._kg_pan_x == 0.0
        assert app._kg_pan_y == 0.0

        # Zoom in and zoom out
        app._on_kg_zoom_in()
        assert app._kg_zoom > 1.0
        zoomed = app._kg_zoom
        app._on_kg_zoom_out()
        assert app._kg_zoom < zoomed

        # Fit view with placed nodes
        app._kg_positions["node_1"] = (100.0, 100.0)
        app._kg_positions["node_2"] = (500.0, 400.0)
        app._fit_kg_view()
        assert app._kg_zoom > 0.0

        # Screen position hit testing
        w = max(app.kg_canvas.winfo_width(), 540)
        h = max(app.kg_canvas.winfo_height(), 460)
        cx, cy = w / 2.0, h / 2.0
        wx, wy = app._kg_positions["node_1"]
        sx = cx + (wx - cx) * app._kg_zoom + app._kg_pan_x
        sy = cy + (wy - cy) * app._kg_zoom + app._kg_pan_y
        hit = app._find_node_at(sx, sy)
        assert hit == "node_1"

        class MockEvent:
            def __init__(self, x, y):
                self.x = x
                self.y = y

        app._on_canvas_motion(MockEvent(sx, sy))
        assert app._kg_hovered_node == "node_1"
        app._on_canvas_leave(MockEvent(0, 0))
        assert app._kg_hovered_node is None

    finally:
        app._closing = True
        try:
            app.tk_root.destroy()
        except Exception:
            pass


def test_kg_force_directed_relaxation(tmp_path: Path, monkeypatch):
    """Verify force-directed physics layout engine spaces overlapping nodes."""
    monkeypatch.setenv("WARP2_RUNTIME_DIR", str(tmp_path / "runtime"))
    root = tmp_path / "root"
    state = tmp_path / "state"
    root.mkdir(parents=True)
    state.mkdir(parents=True)

    from warp2.ui.observer import ObserverWindow

    try:
        app = ObserverWindow(root, state)
    except tk.TclError:
        pytest.skip("Tkinter display not available")
        return

    try:
        app.tk_root.withdraw()

        # Place two identical overlapping nodes
        app._kg_positions = {
            "node_a": (250.0, 250.0),
            "node_b": (250.1, 250.1),
        }
        app._kg_data = {
            "nodes": [{"id": "node_a"}, {"id": "node_b"}],
            "edges": [{"from": "node_a", "to": "node_b", "relation": "supports"}],
        }

        # Run force relaxation
        app._relax_kg_layout(iterations=30)

        # Nodes should have pushed apart
        ax, ay = app._kg_positions["node_a"]
        bx, by = app._kg_positions["node_b"]
        dist = ((ax - bx) ** 2 + (ay - by) ** 2) ** 0.5
        assert dist > 1.0, f"Nodes did not repel apart: dist={dist}"

    finally:
        app._closing = True
        try:
            app.tk_root.destroy()
        except Exception:
            pass


def test_kg_problem_taxonomy_integration(tmp_path: Path):
    """Verify Problem taxonomy nodes and relations populate into KG snapshot and observer."""
    root = tmp_path / "root"
    state = tmp_path / "state"
    root.mkdir(parents=True)
    state.mkdir(parents=True)

    # Initialize a real store
    from warp2.store.store import Store
    Store(state / "store", run="test_r1", stamp={"code": "abc", "clauses": "gate-v1"})

    gatherer = ObserverSnapshot(root, state)
    kg = gatherer._read_kg()

    assert "problems" in kg
    assert len(kg["problems"]) > 0

    prob_ids = {p["id"] for p in kg["problems"]}
    assert "problem:general" in prob_ids
    assert "problem:logic" in prob_ids or any("logic" in pid for pid in prob_ids)

    # Intention (2026-10-02, Andrew: "make sure the gui dose not show things it
    # does not do"): the categories stay in the list, but a fresh store has no
    # problem that happened, so none is drawn as a node with edges.
    node_ids = {n["id"] for n in kg["nodes"]}
    assert not any(nid.startswith("problem:") for nid in node_ids)
    edges = {(e["from"], e["to"], e["relation"]) for e in kg["edges"]}
    assert not any(e[2] == "contains" and e[0].startswith("problem:") for e in edges)


def test_kg_problem_drawn_once_it_happened(tmp_path: Path):
    """Intention (2026-10-02): a kind of problem that happened is drawn, with the kind above it and the contains edge."""
    import json
    root, state = tmp_path / "root", tmp_path / "state"
    root.mkdir(parents=True)
    (state / "knowledge").mkdir(parents=True)
    (state / "knowledge" / "problem_web.json").write_text(
        json.dumps({"counts": {"problem:general:unclassified": 3}}), encoding="utf-8")
    from warp2.store.store import Store
    Store(state / "store", run="test_r1", stamp={"code": "abc", "clauses": "gate-v1"})
    gatherer = ObserverSnapshot(root, state)
    kg = gatherer._read_kg()
    node_ids = {n["id"] for n in kg["nodes"]}
    assert {"problem:general", "problem:general:unclassified"} <= node_ids
    edges = {(e["from"], e["to"], e["relation"]) for e in kg["edges"]}
    assert ("problem:general", "problem:general:unclassified", "contains") in edges
    sub = gatherer.get_entity_subgraph("problem:general", depth=1)
    assert len(sub["outbound"]) > 0


def test_kg_visual_elements_games_logic_webs_evals(tmp_path: Path, monkeypatch):
    """Verify visual elements for Games, Logic Web, Web Formers, and Model Evaluations."""
    from warp2.ui.theme import (
        NODE_GAME,
        NODE_LOGIC,
        NODE_WEB,
        NODE_EVAL,
        EDGE_VERIFIES,
        EDGE_REQUIRES,
        EDGE_EQUIVALENT,
        EDGE_DISAGREES,
        EDGE_INVERTS,
        EDGE_GOVERNS,
    )

    # 1. Palette check
    for col in (NODE_GAME, NODE_LOGIC, NODE_WEB, NODE_EVAL,
                EDGE_VERIFIES, EDGE_REQUIRES, EDGE_EQUIVALENT,
                EDGE_DISAGREES, EDGE_INVERTS, EDGE_GOVERNS):
        assert col.startswith("#") and len(col) == 7

    # 2. Relation descriptions check
    assert relation_description("verifies") == "Verification against reference specification or game environment"
    assert relation_description("requires") == "Strict logical prerequisite or necessity"
    assert relation_description("equivalent") == "Semantic or logical equivalence link"
    assert relation_description("disagrees") == "Dialectic disagreement with negative temperature"
    assert relation_description("inverts") == "Higher-order logical inversion or negation"
    assert relation_description("governs") == "Web formation governing lens or schema"

    # 3. UI component verification
    monkeypatch.setenv("WARP2_RUNTIME_DIR", str(tmp_path / "runtime"))
    root = tmp_path / "root"
    state = tmp_path / "state"
    root.mkdir(parents=True)
    state.mkdir(parents=True)

    from warp2.ui.observer import ObserverWindow

    try:
        app = ObserverWindow(root, state)
    except tk.TclError:
        pytest.skip("Tkinter display not available")
        return

    try:
        app.tk_root.withdraw()

        # Check that the 3 new sub-notebook tabs exist
        assert hasattr(app, "tree_kg_games")
        assert hasattr(app, "tree_kg_logic")
        assert hasattr(app, "tree_kg_webs")

        # Check domain combobox values
        domain_values = app.cmb_kg_domain.cget("values")
        assert "⚖️ Logic Web & Flow Relations" in domain_values
        assert "🎮 Games & Proving Grounds" in domain_values
        assert "🕸️ Web Formers & Lenses" in domain_values
        assert "🧠 Model Analysis & Evaluations" in domain_values

        # Mock snapshot with new domain items
        mock_kg = {
            "total_facts": 500,
            "total_historical": 550,
            "relations": {"verifies": 15, "requires": 8, "equivalent": 5},
            "concepts": [],
            "alternatives": [],
            "areas": [],
            "findings": [],
            "recipes": [],
            "points": [],
            "skills": [],
            "proofs": [],
            "problems": [],
            "games": [
                {
                    "id": "game:pacman",
                    "name": "Pacman",
                    "runs": 40,
                    "wins": 30,
                    "win_rate": "75%",
                    "last_score": 120.0,
                    "rules": ["rule1", "rule2"],
                    "description": "Retro Arcade Pacman game",
                }
            ],
            "logic_tags": [
                {
                    "source": "concept:foo",
                    "type_name": "requires",
                    "target": "concept:bar",
                    "temp": 0.85,
                    "rule_id": "rule_req_1",
                }
            ],
            "webs": [
                {
                    "name": "semantic",
                    "allowed_types": ["concept", "point"],
                    "allowed_relations": ["defines", "supports"],
                    "traversal_direction": "both",
                    "description": "Semantic knowledge lens",
                }
            ],
            "evals": [
                {
                    "model": "airllm_deep_coder",
                    "info": {
                        "overall_score": "0.92",
                        "status": "PASS",
                        "strengths": ["clean_code", "fast"],
                        "weaknesses": ["memory_heavy"],
                    },
                }
            ],
            "nodes": [
                {
                    "id": "game:pacman",
                    "label": "Pacman",
                    "domain": "games",
                    "kind": "game",
                    "definition": "Retro Arcade Pacman game",
                    "details": {
                        "win_rate": "75%",
                        "wins": 30,
                        "runs": 40,
                        "last_score": 120.0,
                        "rules": ["rule1", "rule2"],
                    },
                },
                {
                    "id": "logic:rule_req_1",
                    "label": "Rule Req 1",
                    "domain": "logic",
                    "kind": "logic",
                    "definition": "Logic relation",
                    "details": {
                        "logic_tag": {
                            "type_name": "requires",
                            "temp": 0.85,
                            "rule_id": "rule_req_1",
                        }
                    },
                },
                {
                    "id": "web:semantic",
                    "label": "Web: Semantic",
                    "domain": "webs",
                    "kind": "web",
                    "definition": "Semantic knowledge lens",
                    "details": {
                        "allowed_types": ["concept", "point"],
                        "allowed_relations": ["defines", "supports"],
                        "traversal_direction": "both",
                    },
                },
                {
                    "id": "model:airllm_deep_coder",
                    "label": "AirLLM Deep Coder",
                    "domain": "models",
                    "kind": "eval",
                    "definition": "Evaluation Profile",
                    "details": {
                        "overall_score": "0.92",
                        "status": "PASS",
                        "strengths": ["clean_code"],
                        "weaknesses": ["memory_heavy"],
                    },
                },
            ],
            "edges": [
                {
                    "from": "concept:foo",
                    "to": "concept:bar",
                    "relation": "requires",
                    "confidence": 850,
                    "temp": 0.85,
                },
                {
                    "from": "game:pacman",
                    "to": "area:game_builder",
                    "relation": "verifies",
                    "confidence": 980,
                },
            ],
        }

        mock_snap = {
            "halted": False,
            "worker_running": True,
            "ledger": {"done": 10, "open": 5, "sunk": 1, "total": 16, "share_done": 0.625},
            "models": [],
            "open_items": [],
            "projects": [],
            "recent": [],
            "gate": {"status": "CHECKED"},
            "kg": mock_kg,
        }

        # Refresh KG
        app._refresh_kg(mock_snap)

        # Verify new tables populated
        assert len(app.tree_kg_games.get_children()) == 1
        assert len(app.tree_kg_logic.get_children()) == 1
        assert len(app.tree_kg_webs.get_children()) == 1

        # Check Games table entry
        gm_row = app.tree_kg_games.item("game:pacman", "values")
        assert gm_row[0] == "Pacman"
        assert gm_row[1] == "40"
        assert gm_row[2] == "75%"
        assert gm_row[3] == "120.0"

        # Check Webs table entry
        wb_row = app.tree_kg_webs.item("web:semantic", "values")
        assert wb_row[0] == "Semantic"
        assert "concept" in wb_row[1]
        assert wb_row[2] == "both"

        # Inspect Game node
        app._inspect_node("game:pacman")
        assert "[GAME]" in app.kg_inspect_kind.cget("text")
        assert "75%" in app.kg_inspect_details.cget("text")
        assert "120.0" in app.kg_inspect_details.cget("text")

        # Inspect Logic node
        app._inspect_node("logic:rule_req_1")
        assert "[LOGIC]" in app.kg_inspect_kind.cget("text")
        assert "requires" in app.kg_inspect_details.cget("text")
        assert "0.85" in app.kg_inspect_details.cget("text")

        # Inspect Web node
        app._inspect_node("web:semantic")
        assert "[WEB]" in app.kg_inspect_kind.cget("text")
        assert "concept" in app.kg_inspect_details.cget("text")

        # Inspect Model Eval node
        app._inspect_node("model:airllm_deep_coder")
        assert "[EVAL]" in app.kg_inspect_kind.cget("text")
        assert "0.92" in app.kg_inspect_details.cget("text")
        assert "PASS" in app.kg_inspect_details.cget("text")

        # Test Domain filtering switching for new domains
        app.cmb_kg_domain.set("🎮 Games & Proving Grounds")
        app._on_kg_domain_changed()
        assert "Games" in app._kg_domain

        app.cmb_kg_domain.set("⚖️ Logic Web & Flow Relations")
        app._on_kg_domain_changed()
        assert "Logic" in app._kg_domain

        app.cmb_kg_domain.set("🕸️ Web Formers & Lenses")
        app._on_kg_domain_changed()
        assert "Web Formers" in app._kg_domain

        app.cmb_kg_domain.set("🧠 Model Analysis & Evaluations")
        app._on_kg_domain_changed()
        assert "Model Analysis" in app._kg_domain

    finally:
        app._closing = True
        try:
            app.tk_root.destroy()
        except Exception:
            pass


def test_kg_snapshot_new_elements(tmp_path: Path):
    """Verify that games, logic tags, webs, and model evals are cleanly extracted by ObserverSnapshot."""
    import json
    from warp2.store.store import Store
    from warp2.store.logic import LogicStore, LogicTag

    state_dir = tmp_path / "state"
    root_dir = tmp_path / "root"
    state_dir.mkdir(parents=True)
    root_dir.mkdir(parents=True)

    store = Store(state_dir / "store", run="test_r1", stamp={"code": "abc", "clauses": "gate-v1"})

    # Add reference game file and history
    games_dir = state_dir / "games"
    ref_dir = games_dir / "references"
    ref_dir.mkdir(parents=True)
    game_file = ref_dir / "pacman_reference.json"
    game_file.write_text(json.dumps({
        "title": "Pacman",
        "description": "Retro maze game",
        "rules": ["eat pellets", "avoid ghosts"]
    }), encoding="utf-8")

    hist_file = games_dir / "history.jsonl"
    hist_file.write_text(json.dumps({"game": "pacman", "won": True, "score": 100.0}) + "\n", encoding="utf-8")

    # Add logic tag
    lstore = LogicStore(store)
    lstore.attach(source="concept:foo", target="concept:bar", type_name="requires", temp=0.9)

    # Add model analysis diagnostic file
    diag_dir = state_dir / "diagnostics"
    diag_dir.mkdir(parents=True)
    (diag_dir / "model_analysis.json").write_text(json.dumps({
        "model_alpha": {"overall_score": "0.95", "status": "PASS"}
    }), encoding="utf-8")

    gatherer = ObserverSnapshot(root_dir, state_dir)
    kg = gatherer._read_kg()

    assert len(kg["games"]) == 1
    assert kg["games"][0]["name"] == "Pacman"
    assert kg["games"][0]["runs"] == 1
    assert kg["games"][0]["wins"] == 1

    assert len(kg["logic_tags"]) >= 1
    assert any(lt["type_name"] == "requires" for lt in kg["logic_tags"])

    assert len(kg["webs"]) >= 8  # Default WebFormer webs

    assert len(kg["evals"]) == 1
    assert kg["evals"][0]["model"] == "model_alpha"

    # Verify nodes
    node_ids = {n["id"] for n in kg["nodes"]}
    assert "game:pacman" in node_ids
    assert "concept:foo" in node_ids
    assert "concept:bar" in node_ids
    assert "web:semantic" in node_ids
    assert "model:model_alpha" in node_ids

    # Verify edge with temp
    req_edge = next((e for e in kg["edges"] if e["relation"] == "requires"), None)
    assert req_edge is not None
    assert req_edge["temp"] == 0.9

    # Verify 1-hop subgraph resolution
    sub_game = gatherer.get_entity_subgraph("game:pacman", depth=1)
    assert any(o["target"] == "area:game_builder" for o in sub_game["outbound"])

    sub_web = gatherer.get_entity_subgraph("web:semantic", depth=1)
    assert len(sub_web["outbound"]) > 0





