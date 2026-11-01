# WARP2/warp2/ui/tests/test_system_map_flowchart.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/ui/tests/test_system_map_flowchart.py
#  Used by   : pytest
#  Uses      : projects/warp_overview_maps/canonical_architecture_graph.py,
#              warp2/ui/observer.py
#  Description:
#    Unit tests for the RAPTOR-Style Visual Flowchart System Map in the
#    Observer Cockpit.
#  User intention:
#    The same as the file it tests: see the header of
#    projects/warp_overview_maps/canonical_architecture_graph.py and
#    warp2/ui/observer.py.
# ============================================================================
"""Unit tests for the RAPTOR-Style Visual Flowchart System Map in the Observer Cockpit."""
from __future__ import annotations

import sys
from pathlib import Path
import pytest

from warp2.ui.observer import ObserverWindow
from projects.warp_overview_maps.canonical_architecture_graph import NodeType, NodeStatus


@pytest.fixture(scope="module")
def observer_app(tmp_path_factory):
    """Shared ObserverWindow fixture for UI tests."""
    tmp = tmp_path_factory.mktemp("flowchart_test_env")
    try:
        win = ObserverWindow(".", tmp)
        win.tk_root.withdraw()
    except Exception as exc:
        pytest.skip(f"Tkinter display error: {exc}")
    yield win
    try:
        win._closing = True
        win.tk_root.destroy()
    except Exception:
        pass


def test_observer_window_builds_flowchart_components(observer_app):
    """Verify ObserverWindow mounts RAPTOR flowchart canvas, inspector, and renderer."""
    win = observer_app
    assert hasattr(win, "raptor_canvas")
    assert win.raptor_canvas is not None
    assert hasattr(win, "flowchart_renderer")
    assert win.flowchart_renderer is not None
    assert win._pipeline_graph is not None
    assert len(win._pipeline_graph.nodes) >= 15
    assert hasattr(win, "lbl_insp_title")
    assert hasattr(win, "overview_text")


def test_flowchart_view_mode_switching(observer_app):
    """Verify switching between Pipeline, Subsystems, and Pseudocode views."""
    win = observer_app
    # Initial is pipeline
    win._switch_flowchart_mode("pipeline")
    assert win._flowchart_mode == "pipeline"
    assert win.flowchart_renderer.graph.name == "warp_continuous_pipeline"

    # Switch to subsystems
    win._switch_flowchart_mode("subsystems")
    assert win._flowchart_mode == "subsystems"
    assert win.flowchart_renderer.graph.name == "warp_subsystems_architecture"

    # Switch to pseudocode
    win._switch_flowchart_mode("pseudocode")
    assert win._flowchart_mode == "pseudocode"

    # Switch back to pipeline
    win._switch_flowchart_mode("pipeline")
    assert win._flowchart_mode == "pipeline"
    assert win.flowchart_renderer.graph.name == "warp_continuous_pipeline"


def test_flowchart_block_selection_updates_inspector(observer_app):
    """Verify selecting a flowchart node updates the Block Inspector side panel."""
    win = observer_app
    win._switch_flowchart_mode("pipeline")
    node = win._pipeline_graph.nodes["stage_games"]
    win.raptor_workspace.on_select_flowchart_node(node)

    assert "Eye Game Arena" in win.lbl_insp_title.cget("text")
    assert "Rectangle" in win.lbl_insp_type.cget("text")
    assert "PASSED" in win.lbl_insp_status.cget("text")

    decision_node = win._pipeline_graph.nodes["dec_gate"]
    win.raptor_workspace.on_select_flowchart_node(decision_node)
    assert "Gate" in win.lbl_insp_title.cget("text")
    assert "Diamond" in win.lbl_insp_type.cget("text")


def test_flowchart_zoom_and_pan_controls(observer_app):
    """Verify zoom in, zoom out, and reset navigation."""
    win = observer_app
    initial_zoom = win.flowchart_renderer.zoom
    win.raptor_workspace.zoom_in()
    assert win.flowchart_renderer.zoom > initial_zoom

    win.raptor_workspace.zoom_out()
    win.raptor_workspace.zoom_reset()
    assert win.flowchart_renderer.zoom == 1.0
    assert win.flowchart_renderer.pan_x == 0.0
    assert win.flowchart_renderer.pan_y == 0.0


def test_live_refresh_flowchart_state(observer_app):
    """Verify live snapshot updates the active runner state in the flowchart."""
    win = observer_app
    # Simulate active runner snapshot
    active_snapshot = {
        "worker_running": True,
        "halted": False,
        "ledger": {"done": 80, "open": 5, "sunk": 2},
    }
    win._refresh_flowchart_live_state(active_snapshot)
    assert "ACTIVE" in win.lbl_flowchart_status.cget("text")

    # Simulate halted snapshot
    halted_snapshot = {
        "worker_running": False,
        "halted": True,
        "ledger": {"done": 80, "open": 5, "sunk": 2},
    }
    win._refresh_flowchart_live_state(halted_snapshot)
    assert "HALTED" in win.lbl_flowchart_status.cget("text")


def test_system_map_layer_complexity_and_zoom_to_node(observer_app):
    """Verify switching layers and zooming directly into individual parts."""
    win = observer_app
    win._switch_flowchart_mode("pipeline")

    # Layer 1: Macro
    win.raptor_workspace.set_layer(1)
    assert win.raptor_workspace._complexity_layer == 1
    assert win.flowchart_renderer.graph.name == "warp_subsystems_architecture"

    # Layer 2: Pipeline
    win.raptor_workspace.set_layer(2)
    assert win.raptor_workspace._complexity_layer == 2
    assert win.flowchart_renderer.graph.name == "warp_continuous_pipeline"

    # Layer 3: Zoom into individual node
    win.zoom_to_flowchart_node("stage_projects")
    assert win.flowchart_renderer.selected_node_id == "stage_projects"
    assert win.flowchart_renderer.zoom >= 1.5

