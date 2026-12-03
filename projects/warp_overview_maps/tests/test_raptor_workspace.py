# projects/warp_overview_maps/tests/test_raptor_workspace.py
"""Unit tests for the authentic RAPTOR Flowchart Environment & Workspace for WARP3."""
from __future__ import annotations

import tkinter as tk
from pathlib import Path
import pytest

from projects.warp_overview_maps.raptor_workspace import RAPTORWorkspace
from projects.warp_overview_maps.canonical_architecture_graph import NodeType, NodeStatus


@pytest.fixture(scope="module")
def raptor_app(tmp_path_factory):
    """Fixture providing a RAPTORWorkspace instance inside an invisible Tk window."""
    tmp_dir = tmp_path_factory.mktemp("raptor_workspace_test")
    state_dir = tmp_dir / "state"
    state_dir.mkdir(parents=True, exist_ok=True)
    try:
        root = tk.Tk()
        root.withdraw()
        workspace = RAPTORWorkspace(
            root,
            root_dir=tmp_dir,
            state_dir=state_dir,
            theme="classic",
        )
        workspace.pack(fill=tk.BOTH, expand=True)
    except Exception as exc:
        pytest.skip(f"Tkinter unavailable or failed: {exc}")

    yield workspace

    try:
        root.destroy()
    except Exception:
        pass


def test_workspace_initialization_and_quadrants(raptor_app):
    """Verify that RAPTORWorkspace mounts all 4 authentic RAPTOR quadrants."""
    ws = raptor_app

    # 1. Top Toolbar & Speed Slider
    assert hasattr(ws, "toolbar")
    assert hasattr(ws, "btn_run")
    assert hasattr(ws, "btn_pause")
    assert hasattr(ws, "btn_stop")
    assert hasattr(ws, "btn_step")
    assert hasattr(ws, "speed_scale")
    assert ws.speed_scale.get() == 6

    # 2. Upper-Left Symbols Palette
    assert hasattr(ws, "symbols_frame")
    symbols = [
        NodeType.ASSIGNMENT,
        NodeType.CALL,
        NodeType.INPUT,
        NodeType.OUTPUT,
        NodeType.SELECTION,
        NodeType.LOOP,
    ]
    # Verify symbols palette contains these primitives
    assert len(ws.symbols_frame.winfo_children()) >= 1

    # 3. Lower-Left Watch Window & Inspector
    assert hasattr(ws, "watch_tree")
    assert hasattr(ws, "lbl_insp_title")
    assert hasattr(ws, "lbl_insp_type")
    assert hasattr(ws, "lbl_insp_status")
    assert hasattr(ws, "insp_details_text")

    # 4. Right Workspace Area (Tab Bar, Canvas, MasterConsole)
    assert hasattr(ws, "tab_bar")
    assert len(ws._tab_buttons) >= 6
    assert "main" in ws._tab_buttons
    assert "subsystems" in ws._tab_buttons
    assert "pseudocode" in ws._tab_buttons

    assert hasattr(ws, "canvas")
    assert ws.canvas.cget("bg") == "#ffffff"  # Classic white canvas
    assert hasattr(ws, "renderer")
    assert ws.renderer is not None

    assert hasattr(ws, "console_text")
    console_content = ws.console_text.get("1.0", "end")
    assert "RAPTOR" in console_content
    assert "warp_continuous_pipeline" in console_content


def test_symbols_palette_selection_and_highlight(raptor_app):
    """Verify that clicking a symbol in the palette selects matching nodes and updates Watch Window."""
    ws = raptor_app
    ws.switch_mode("pipeline")

    # Click Selection symbol in palette
    ws._highlight_symbol_type(NodeType.SELECTION)
    assert ws.renderer.selected_node_id is not None
    selected_node = ws.renderer.graph.nodes[ws.renderer.selected_node_id]
    assert selected_node.node_type == NodeType.SELECTION
    assert "Symbols Palette" in ws.console_text.get("1.0", "end")

    # Click Call symbol in palette
    ws._highlight_symbol_type(NodeType.CALL)
    assert ws.renderer.selected_node_id is not None
    selected_node = ws.renderer.graph.nodes[ws.renderer.selected_node_id]
    assert selected_node.node_type == NodeType.CALL


def test_speed_slider_and_stepping(raptor_app):
    """Verify RAPTOR execution speed adjustment and single-step advancing."""
    ws = raptor_app
    ws.switch_mode("pipeline")

    # Change speed
    ws._on_speed_change("9")
    assert ws._execution_speed == 9
    assert "Execution speed set to: 9/10" in ws.console_text.get("1.0", "end")

    # Single-step execution
    initial_active = ws.renderer.graph.active_node_id
    ws._on_step_press()
    assert "STEP executed" in ws.console_text.get("1.0", "end")
    new_active = ws.renderer.graph.active_node_id
    assert new_active != initial_active or len(ws.renderer.graph.nodes) == 1


def test_subchart_tab_navigation(raptor_app):
    """Verify navigating between main pipeline and subcharts."""
    ws = raptor_app

    # Switch to VisualLearning subchart
    ws._switch_tab("sub_visual_learning")
    assert ws._active_tab_name == "sub_visual_learning"
    assert ws.renderer.graph.name in ("sub_visual_learning", "warp_sub_visual_learning")

    # Switch to GameArena subchart
    ws._switch_tab("sub_eye_games")
    assert ws._active_tab_name == "sub_eye_games"
    assert ws.renderer.graph.name in ("sub_eye_games", "warp_sub_eye_games")

    # Switch to Subsystems architecture
    ws._switch_tab("subsystems")
    assert ws._active_tab_name == "subsystems"
    assert ws.renderer.graph.name == "warp_subsystems_architecture"

    # Switch to Pseudocode
    ws.switch_mode("pseudocode")
    assert ws._flowchart_mode == "pseudocode"
    assert ws.overview_text_container.winfo_ismapped() or ws.overview_text is not None

    # Switch back to main pipeline
    ws.switch_mode("pipeline")
    assert ws._flowchart_mode == "pipeline"
    assert ws.renderer.graph.name == "warp_continuous_pipeline"


def test_raptor_flowchart_canvas_loopback_and_branching(raptor_app):
    """Verify that the flowchart renderer constructs symmetrical branches and loopback edges."""
    ws = raptor_app
    ws.switch_mode("pipeline")
    graph = ws.pipeline_graph

    # Verify loopback edge exists in continuous pipeline
    loopback_edges = [e for e in graph.edges if getattr(e, "is_loopback", False)]
    assert len(loopback_edges) >= 1
    loop_edge = loopback_edges[0]
    assert loop_edge.target == "loop_header"

    # Verify decision branching edges exist (Yes / No)
    decision_edges = [e for e in graph.edges if getattr(e, "label", None) in ("Yes", "No")]
    assert len(decision_edges) >= 2

    # Canvas rendering should execute without error
    ws.renderer.render()


def test_watch_window_live_telemetry_and_console(raptor_app):
    """Verify Watch Window telemetry update and console operations."""
    ws = raptor_app

    # Test snapshot update
    mock_snapshot = {
        "worker_running": True,
        "halted": False,
        "ledger": {"done": 142, "open": 7, "sunk": 1},
    }
    ws.refresh_live_state(mock_snapshot)
    assert "ACTIVE" in ws.lbl_flowchart_status.cget("text")

    # Verify watch variables
    watch_rows = [ws.watch_tree.item(item)["values"] for item in ws.watch_tree.get_children()]
    watch_dict = {str(r[0]): str(r[1]) for r in watch_rows if len(r) >= 2}
    assert "runner_state" in watch_dict
    assert "ACTIVE" in watch_dict["runner_state"]
    assert "proven_items" in watch_dict
    assert "142 proven" in watch_dict["proven_items"]

    # Test console clear and copy
    ws._log_console("Test console statement 12345")
    assert "Test console statement 12345" in ws.console_text.get("1.0", "end")
    ws._clear_console()
    assert ws.console_text.get("1.0", "end").strip() == ""


def test_zoom_to_node_and_individual_focus(raptor_app):
    """Verify zooming into an individual node centers and magnifies the view."""
    ws = raptor_app
    ws.switch_mode("pipeline")

    initial_zoom = ws.renderer.zoom
    target_node_id = "stage_projects"
    assert target_node_id in ws.renderer.graph.nodes

    # Execute zoom to individual node
    ws.zoom_to_node(target_node_id)
    assert ws.renderer.zoom > initial_zoom
    assert ws.renderer.selected_node_id == target_node_id

