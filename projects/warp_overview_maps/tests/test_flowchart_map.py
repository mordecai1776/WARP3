# projects/warp_overview_maps/tests/test_flowchart_map.py
"""Unit tests for the RAPTOR-style canonical architecture graph and flowchart derivation."""
from __future__ import annotations

from pathlib import Path
import pytest

from projects.warp_overview_maps.canonical_architecture_graph import (
    FlowchartGraph,
    FlowchartNode,
    NodeType,
    NodeStatus,
    build_warp_pipeline_flowchart,
    build_subsystems_flowchart,
)


def test_flowchart_nodes_and_topology(tmp_path):
    """Verify that the continuous pipeline flowchart contains all 5 RAPTOR geometric node types."""
    graph = build_warp_pipeline_flowchart(".", tmp_path)
    assert isinstance(graph, FlowchartGraph)
    assert len(graph.nodes) >= 15
    assert len(graph.edges) >= 15

    # Verify presence of all 5 RAPTOR geometric primitives
    node_types = {n.node_type for n in graph.nodes.values()}
    assert NodeType.START_END in node_types
    assert NodeType.INPUT_OUTPUT in node_types
    assert NodeType.PROCESS in node_types
    assert NodeType.DECISION in node_types
    assert NodeType.SUBROUTINE in node_types

    # Check specific critical stages and decisions
    assert "start_loop" in graph.nodes
    assert graph.nodes["start_loop"].node_type == NodeType.START_END

    assert "io_ingest" in graph.nodes
    assert graph.nodes["io_ingest"].node_type == NodeType.INPUT_OUTPUT

    assert "stage_visual" in graph.nodes
    assert graph.nodes["stage_visual"].node_type == NodeType.PROCESS

    assert "stage_games" in graph.nodes
    assert graph.nodes["stage_games"].node_type == NodeType.PROCESS

    assert "stage_projects" in graph.nodes
    assert graph.nodes["stage_projects"].node_type == NodeType.SUBROUTINE

    assert "dec_gate" in graph.nodes
    assert graph.nodes["dec_gate"].node_type == NodeType.DECISION

    assert "dec_loop" in graph.nodes
    assert graph.nodes["dec_loop"].node_type == NodeType.DECISION

    assert "end_loop" in graph.nodes
    assert graph.nodes["end_loop"].node_type == NodeType.START_END


def test_subsystems_architecture_flowchart(tmp_path):
    """Verify high-level subsystem architecture flowchart derivation."""
    graph = build_subsystems_flowchart(".", tmp_path)
    assert isinstance(graph, FlowchartGraph)
    assert len(graph.nodes) >= 6
    assert len(graph.edges) >= 6

    node_ids = set(graph.nodes.keys())
    assert "sys_observer" in node_ids
    assert "sys_action_centre" in node_ids
    assert "sys_runner" in node_ids
    assert "sys_gate" in node_ids
    assert "sys_store" in node_ids
    assert "sys_fleet" in node_ids


def test_block_metadata_and_inspection(tmp_path):
    """Verify that nodes carry rich inspection details for user drill-down."""
    graph = build_warp_pipeline_flowchart(".", tmp_path)
    stage_games = graph.nodes["stage_games"]
    assert stage_games.icon == "🎮"
    assert "Eye Game Arena" in stage_games.title
    assert stage_games.source_file == "projects/game_player/coded_arena.py"
    assert "subsystems" in stage_games.details

    gate_node = graph.nodes["dec_gate"]
    assert gate_node.node_type == NodeType.DECISION
    assert "Gate" in gate_node.title
    assert "gatekeeper" in gate_node.details
