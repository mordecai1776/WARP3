# projects/warp_overview_maps/human_observer_map.py
"""RAPTOR-Style Visual Flowchart Renderer & Interactive Canvas Component for WARP2.

Renders authentic geometric flowchart shapes and topology on a Tkinter Canvas:
  - Start / End (Green / Red Capsule Ovals)
  - Assignment (Standard Rectangle, x <- expr)
  - Call (Double-Bordered Rectangle, Call Subchart)
  - Input (Slanted Parallelogram with inward arrow)
  - Output (Slanted Parallelogram with outward arrow)
  - Selection (Diamond Rhombus with true Yes/No branching)
  - Loop (Loop Header with feedback loopback arrow)
Supports real-time execution tracing, selection handles, and classic white / dark themes.
"""
from __future__ import annotations

import math
import tkinter as tk
from typing import Any, Callable

from projects.warp_overview_maps.canonical_architecture_graph import (
    FlowchartGraph,
    FlowchartNode,
    FlowchartEdge,
    NodeType,
    NodeStatus,
)


class RAPTORCanvasRenderer:
    """Renders a FlowchartGraph using authentic RAPTOR visual geometry on a Tkinter Canvas."""

    def __init__(self, canvas: tk.Canvas, theme: str = "classic") -> None:
        self.canvas = canvas
        self.graph: FlowchartGraph | None = None
        self.zoom: float = 1.0
        self.pan_x: float = 0.0
        self.pan_y: float = 0.0
        self.selected_node_id: str | None = None
        self.on_select_callback: Callable[[FlowchartNode], None] | None = None
        self._items_to_node: dict[int, str] = {}
        self.theme = theme  # "classic" (white) or "dark"

    def set_theme(self, theme: str) -> None:
        self.theme = theme
        self.render()

    def set_graph(self, graph: FlowchartGraph) -> None:
        self.graph = graph
        self.compute_layout()
        self.render()

    def compute_layout(self) -> None:
        """Calculate coordinates for all nodes in an authentic RAPTOR branching and looping layout."""
        if not self.graph or not self.graph.nodes:
            return

        center_x = 420.0
        cur_y = 60.0
        v_spacing = 50.0

        # Build adjacency for layout decisions
        outgoing: dict[str, list[FlowchartEdge]] = {}
        incoming: dict[str, list[FlowchartEdge]] = {}
        for edge in self.graph.edges:
            outgoing.setdefault(edge.source, []).append(edge)
            incoming.setdefault(edge.target, []).append(edge)

        # Set default dimensions
        for node in self.graph.nodes.values():
            node.width = 240.0
            node.height = 58.0
            if node.node_type == NodeType.START_END:
                node.width = 180.0
                node.height = 46.0
            elif node.node_type == NodeType.SELECTION:
                node.width = 260.0
                node.height = 68.0
            elif node.node_type in (NodeType.INPUT, NodeType.OUTPUT):
                node.width = 250.0
                node.height = 54.0

        # Identify branch nodes (nodes reached via true_branch or false_branch)
        branch_targets: set[str] = set()
        for edge in self.graph.edges:
            if edge.edge_type in ("true_branch", "false_branch"):
                branch_targets.add(edge.target)

        # Custom 3-column layout for Subsystems Architecture & Add-ons Ecosystem
        if self.graph.name == "warp_subsystems_architecture":
            cols = {
                "left": ["sys_observer", "sys_action_centre", "sys_mailbox"],
                "center": ["sys_runner", "sys_gate", "sys_record", "sys_store", "sys_vault"],
                "right": ["sys_visual", "sys_games", "sys_fleet", "sys_projects", "sys_master_eye", "sys_problem_web"],
            }
            col_x = {"left": 180.0, "center": 470.0, "right": 760.0}
            for c_name, node_ids in cols.items():
                cx = col_x[c_name]
                start_y = 70.0
                step_y = 95.0
                for i, nid in enumerate(node_ids):
                    if nid in self.graph.nodes:
                        self.graph.nodes[nid].x = cx
                        self.graph.nodes[nid].y = start_y + (i * step_y)
                        self.graph.nodes[nid].width = 240.0
                        self.graph.nodes[nid].height = 58.0
            return

        # Layout nodes sequentially along center spine, placing branch nodes side-by-side
        visited: set[str] = set()

        def place_node(nid: str, x: float, y: float) -> None:
            if nid in self.graph.nodes:
                self.graph.nodes[nid].x = x
                self.graph.nodes[nid].y = y
                visited.add(nid)

        # Traverse from start node
        ordered_ids = list(self.graph.nodes.keys())
        idx = 0
        while idx < len(ordered_ids):
            nid = ordered_ids[idx]
            if nid in visited:
                idx += 1
                continue

            node = self.graph.nodes[nid]
            outs = outgoing.get(nid, [])

            # Check if this is a branching decision
            has_true_branch = any(e.edge_type == "true_branch" for e in outs)
            has_false_branch = any(e.edge_type == "false_branch" for e in outs)

            if node.node_type == NodeType.SELECTION and (has_true_branch or has_false_branch):
                place_node(nid, center_x, cur_y)
                cur_y += node.height / 2 + v_spacing

                true_target = next((e.target for e in outs if e.edge_type == "true_branch"), None)
                false_target = next((e.target for e in outs if e.edge_type == "false_branch"), None)

                branch_y = cur_y + 30.0
                if true_target and true_target in self.graph.nodes:
                    place_node(true_target, center_x + 190.0, branch_y)
                if false_target and false_target in self.graph.nodes:
                    # Place on left or if it's terminal (like stop), on right side further
                    place_node(false_target, center_x - 190.0, branch_y)

                cur_y = branch_y + 60.0 + v_spacing
            elif nid not in branch_targets:
                place_node(nid, center_x, cur_y)
                cur_y += node.height + v_spacing

            idx += 1

    def world_to_screen(self, wx: float, wy: float) -> tuple[float, float]:
        """Transform world coordinates to canvas screen coordinates."""
        sx = (wx + self.pan_x) * self.zoom
        sy = (wy + self.pan_y) * self.zoom
        return sx, sy

    def screen_to_world(self, sx: float, sy: float) -> tuple[float, float]:
        """Transform canvas screen coordinates to world coordinates."""
        wx = (sx / self.zoom) - self.pan_x
        wy = (sy / self.zoom) - self.pan_y
        return wx, wy

    def render(self) -> None:
        """Draw the full authentic RAPTOR flowchart on canvas."""
        self.canvas.delete("all")
        self._items_to_node.clear()

        is_classic = (self.theme == "classic")
        bg_col = "#ffffff" if is_classic else "#0f172a"
        self.canvas.configure(bg=bg_col)

        if not self.graph or not self.graph.nodes:
            self.canvas.create_text(
                self.canvas.winfo_width() / 2 or 300,
                self.canvas.winfo_height() / 2 or 200,
                text="No RAPTOR flowchart graph loaded.",
                fill="#94a3b8" if not is_classic else "#64748b",
                font=("Segoe UI", 11),
            )
            return

        # 1. Subtle dotted grid
        self._draw_grid(is_classic)

        # 2. Draw Edges / Connectors with true RAPTOR routing & arrowheads
        for edge in self.graph.edges:
            self._draw_edge(edge, is_classic)

        # 3. Draw Nodes with RAPTOR geometric shapes & syntax
        for node in self.graph.nodes.values():
            self._draw_node(node, is_classic)

        # 4. Canvas Title Watermark
        title_col = "#94a3b8" if is_classic else "#475569"
        self.canvas.create_text(
            16, 16, anchor="nw",
            text=f"RAPTOR FLOWCHART · {self.graph.title.upper()}",
            fill=title_col, font=("Segoe UI", 9, "bold")
        )

    def _draw_grid(self, is_classic: bool) -> None:
        """Draw subtle alignment grid."""
        cw = max(self.canvas.winfo_width(), 1200)
        ch = max(self.canvas.winfo_height(), 2000)
        grid_step = int(32 * self.zoom)
        if grid_step < 14:
            return

        ox = int((self.pan_x * self.zoom) % grid_step)
        oy = int((self.pan_y * self.zoom) % grid_step)
        dot_col = "#e2e8f0" if is_classic else "#1e293b"

        for x in range(ox, cw, grid_step):
            for y in range(oy, ch, grid_step):
                self.canvas.create_rectangle(x, y, x + 1, y + 1, outline="", fill=dot_col)

    def _draw_edge(self, edge: FlowchartEdge, is_classic: bool) -> None:
        """Draw directed connectors with authentic RAPTOR branching and loopback routing."""
        src_node = self.graph.nodes.get(edge.source)
        tgt_node = self.graph.nodes.get(edge.target)
        if not src_node or not tgt_node:
            return

        line_col = "#000000" if is_classic else "#64748b"
        active_col = "#16a34a" if is_classic else "#38bdf8"
        is_active = (src_node.status == NodeStatus.RUNNING)
        color = active_col if is_active else line_col
        width = max(2 * self.zoom, 1.8)
        arrow_shape = (int(10 * self.zoom), int(12 * self.zoom), int(5 * self.zoom))

        # Case 1: RAPTOR Loopback Edge (Left margin straight up to loop header)
        if edge.edge_type == "loop_back":
            sx, sy = self.world_to_screen(src_node.x, src_node.y + src_node.height / 2)
            tx, ty = self.world_to_screen(tgt_node.x - tgt_node.width / 2, tgt_node.y)
            left_margin_x, _ = self.world_to_screen(tgt_node.x - 300.0, 0)

            # Drop down slightly, route left, go straight UP to target Y, route right into target
            pts = [
                sx, sy,
                sx, sy + 18 * self.zoom,
                left_margin_x, sy + 18 * self.zoom,
                left_margin_x, ty,
                tx, ty,
            ]
            self.canvas.create_line(
                pts, fill=active_col if is_active else color, width=width,
                arrow=tk.LAST, arrowshape=arrow_shape
            )
            # Loopback badge
            lx = left_margin_x + 36 * self.zoom
            ly = (sy + ty) / 2
            self._draw_edge_label(lx, ly, edge.label or "Loop back", is_classic)
            return

        # Case 2: True Branch (routes from right vertex of diamond out and down to target)
        if edge.edge_type == "true_branch":
            sx, sy = self.world_to_screen(src_node.x + src_node.width / 2, src_node.y)
            tx, ty = self.world_to_screen(tgt_node.x, tgt_node.y - tgt_node.height / 2)
            corner_x = tx

            pts = [
                sx, sy,
                corner_x, sy,
                tx, ty,
            ]
            self.canvas.create_line(
                pts, fill=color, width=width,
                arrow=tk.LAST, arrowshape=arrow_shape
            )
            self._draw_edge_label((sx + corner_x) / 2, sy - 10 * self.zoom, edge.label or "Yes", is_classic)
            return

        # Case 3: False Branch (routes from left vertex of diamond out and down to target)
        if edge.edge_type == "false_branch":
            sx, sy = self.world_to_screen(src_node.x - src_node.width / 2, src_node.y)
            tx, ty = self.world_to_screen(tgt_node.x, tgt_node.y - tgt_node.height / 2)
            corner_x = tx

            pts = [
                sx, sy,
                corner_x, sy,
                tx, ty,
            ]
            self.canvas.create_line(
                pts, fill=color, width=width,
                arrow=tk.LAST, arrowshape=arrow_shape
            )
            self._draw_edge_label((sx + corner_x) / 2, sy - 10 * self.zoom, edge.label or "No", is_classic)
            return

        # Case 4: Branch Rejoining Central Spine
        if abs(src_node.x - tgt_node.x) > 40.0:
            sx, sy = self.world_to_screen(src_node.x, src_node.y + src_node.height / 2)
            tx, ty = self.world_to_screen(tgt_node.x, tgt_node.y - tgt_node.height / 2)
            rejoin_y = ty - 24 * self.zoom

            pts = [
                sx, sy,
                sx, rejoin_y,
                tx, rejoin_y,
                tx, ty,
            ]
            self.canvas.create_line(
                pts, fill=color, width=width,
                arrow=tk.LAST, arrowshape=arrow_shape
            )
            return

        # Case 5: Direct Vertical Spine Connector
        sx, sy = self.world_to_screen(src_node.x, src_node.y + src_node.height / 2)
        tx, ty = self.world_to_screen(tgt_node.x, tgt_node.y - tgt_node.height / 2)
        self.canvas.create_line(
            sx, sy, tx, ty,
            fill=color, width=width,
            arrow=tk.LAST, arrowshape=arrow_shape
        )
        if edge.label:
            mx = (sx + tx) / 2
            my = (sy + ty) / 2
            self._draw_edge_label(mx + 20 * self.zoom, my, edge.label, is_classic)

    def _draw_edge_label(self, x: float, y: float, text: str, is_classic: bool) -> None:
        """Render a crisp label for decisions or branch paths."""
        font_size = max(int(8 * self.zoom), 7)
        pad = 6
        tw = len(text) * 6 + pad * 2
        th = 16
        bg_col = "#ffffff" if is_classic else "#0f172a"
        border_col = "#cbd5e1" if is_classic else "#334155"
        txt_col = "#1e293b" if is_classic else "#94a3b8"

        self.canvas.create_rectangle(
            x - tw / 2, y - th / 2, x + tw / 2, y + th / 2,
            fill=bg_col, outline=border_col, width=1
        )
        self.canvas.create_text(
            x, y, text=text, fill=txt_col, font=("Segoe UI", font_size, "bold")
        )

    def _draw_node(self, node: FlowchartNode, is_classic: bool) -> None:
        """Render a flowchart block using its authentic RAPTOR geometric shape and styling."""
        cx, cy = self.world_to_screen(node.x, node.y)
        w = node.width * self.zoom
        h = node.height * self.zoom

        x1 = cx - w / 2
        y1 = cy - h / 2
        x2 = cx + w / 2
        y2 = cy + h / 2

        is_selected = (node.id == self.selected_node_id)
        is_active = (node.status == NodeStatus.RUNNING)

        # Standard RAPTOR Palette
        if is_classic:
            border_col = "#000000"
            border_w = max(2 * self.zoom, 1.8)
            text_title_col = "#000000"
            text_sub_col = "#475569"

            if node.node_type == NodeType.START_END:
                is_end = "end" in node.title.lower() or "pause" in node.title.lower()
                fill_col = "#fee2e2" if is_end else "#dcfce7"
                border_col = "#b91c1c" if is_end else "#15803d"
                text_title_col = "#7f1d1d" if is_end else "#14532d"
            elif node.node_type == NodeType.ASSIGNMENT:
                fill_col = "#fef9c3"  # Soft yellow/cream
            elif node.node_type == NodeType.CALL:
                fill_col = "#f3e8ff"  # Soft lavender
            elif node.node_type in (NodeType.INPUT, NodeType.OUTPUT):
                fill_col = "#e0f2fe"  # Soft sky blue
            elif node.node_type == NodeType.SELECTION:
                fill_col = "#ffedd5"  # Soft peach/orange
            elif node.node_type == NodeType.LOOP:
                fill_col = "#fef08a"  # Soft yellow
            else:
                fill_col = "#ffffff"
        else:
            # Dark theme
            fill_col = "#1e293b"
            border_col = "#475569"
            border_w = max(2 * self.zoom, 1.5)
            text_title_col = "#f8fafc"
            text_sub_col = "#94a3b8"

        # Active Tracing / Stepping Highlight (Bright Red or Emerald Green in RAPTOR)
        if is_active:
            border_col = "#dc2626" if is_classic else "#38bdf8"
            border_w = max(3.5 * self.zoom, 3.0)
            if is_classic:
                fill_col = "#fecaca"  # Light red highlight
            else:
                fill_col = "#0c4a6e"

        shape_items = []
        ntype = node.node_type

        # 1. SHAPE GEOMETRY DISPATCH
        if ntype == NodeType.START_END:
            shape_items = self._draw_capsule(x1, y1, x2, y2, fill_col, border_col, border_w)
        elif ntype in (NodeType.INPUT, NodeType.OUTPUT):
            shape_items = self._draw_parallelogram(x1, y1, x2, y2, fill_col, border_col, border_w, is_input=(ntype == NodeType.INPUT))
        elif ntype in (NodeType.SELECTION, NodeType.LOOP):
            shape_items = self._draw_diamond(x1, y1, x2, y2, fill_col, border_col, border_w)
        elif ntype == NodeType.CALL:
            shape_items = self._draw_call_box(x1, y1, x2, y2, fill_col, border_col, border_w)
        else:
            # Assignment / Process
            shape_items = self._draw_assignment_box(x1, y1, x2, y2, fill_col, border_col, border_w)

        for item_id in shape_items:
            self._items_to_node[item_id] = node.id

        # 2. SELECTION HANDLES (8 square handles when selected, just like RAPTOR)
        if is_selected:
            handle_size = max(5 * self.zoom, 4.0)
            handle_col = "#0284c7"
            handle_pts = [
                (x1, y1), ((x1 + x2) / 2, y1), (x2, y1),
                (x1, (y1 + y2) / 2), (x2, (y1 + y2) / 2),
                (x1, y2), ((x1 + x2) / 2, y2), (x2, y2),
            ]
            for hx, hy in handle_pts:
                h_id = self.canvas.create_rectangle(
                    hx - handle_size / 2, hy - handle_size / 2,
                    hx + handle_size / 2, hy + handle_size / 2,
                    fill=handle_col, outline="#ffffff" if is_classic else "#000000", width=1
                )
                self._items_to_node[h_id] = node.id

        # 3. TEXT & LABELS
        font_title_size = max(int(9 * self.zoom), 8)
        font_sub_size = max(int(7 * self.zoom), 7)

        # Title
        t_y = cy - (7 * self.zoom) if node.subtitle else cy
        tid1 = self.canvas.create_text(
            cx, t_y,
            text=node.title,
            fill=text_title_col,
            font=("Segoe UI", font_title_size, "bold"),
            justify="center",
        )
        self._items_to_node[tid1] = node.id

        # Subtitle
        if node.subtitle:
            tid2 = self.canvas.create_text(
                cx, cy + (10 * self.zoom),
                text=node.subtitle,
                fill=text_sub_col,
                font=("Segoe UI", font_sub_size),
                justify="center",
            )
            self._items_to_node[tid2] = node.id

        # Status Badge
        if node.status_label:
            badge_bg = "#15803d" if node.status == NodeStatus.PASSED else (
                "#b91c1c" if is_active else "#64748b"
            )
            bid = self.canvas.create_text(
                x2 - (8 * self.zoom), y1 + (8 * self.zoom),
                anchor="ne",
                text=f"● {node.status_label}",
                fill=badge_bg,
                font=("Segoe UI", max(int(6 * self.zoom), 6), "bold")
            )
            self._items_to_node[bid] = node.id

    def _draw_capsule(self, x1, y1, x2, y2, fill, outline, width) -> list[int]:
        """Draw authentic rounded capsule pill shape for Start / End."""
        radius = (y2 - y1) / 2
        poly = [
            x1 + radius, y1,
            x2 - radius, y1,
            x2, y1 + radius,
            x2 - radius, y2,
            x1 + radius, y2,
            x1, y1 + radius,
        ]
        item = self.canvas.create_polygon(poly, smooth=True, fill=fill, outline=outline, width=width)
        return [item]

    def _draw_parallelogram(self, x1, y1, x2, y2, fill, outline, width, is_input: bool = True) -> list[int]:
        """Draw slanted parallelogram with direction indicator for Input / Output."""
        skew = (x2 - x1) * 0.14
        poly = [
            x1 + skew, y1,
            x2, y1,
            x2 - skew, y2,
            x1, y2,
        ]
        items = []
        item = self.canvas.create_polygon(poly, fill=fill, outline=outline, width=width)
        items.append(item)

        # Draw small arrow badge on the left margin (pointing in for Input, out for Output)
        arrow_x = x1 + skew / 2 + 8 * self.zoom
        arrow_y = (y1 + y2) / 2
        arr_len = 10 * self.zoom
        if is_input:
            a = self.canvas.create_line(arrow_x - arr_len, arrow_y, arrow_x, arrow_y, arrow=tk.LAST, width=max(1.5 * self.zoom, 1.0), fill=outline)
        else:
            a = self.canvas.create_line(arrow_x, arrow_y, arrow_x + arr_len, arrow_y, arrow=tk.LAST, width=max(1.5 * self.zoom, 1.0), fill=outline)
        items.append(a)
        return items

    def _draw_diamond(self, x1, y1, x2, y2, fill, outline, width) -> list[int]:
        """Draw decision diamond conditional."""
        mx = (x1 + x2) / 2
        my = (y1 + y2) / 2
        poly = [
            mx, y1,
            x2, my,
            mx, y2,
            x1, my,
        ]
        item = self.canvas.create_polygon(poly, fill=fill, outline=outline, width=width)
        return [item]

    def _draw_call_box(self, x1, y1, x2, y2, fill, outline, width) -> list[int]:
        """Draw Call subroutine box with double vertical stripes."""
        items = []
        r = self.canvas.create_rectangle(x1, y1, x2, y2, fill=fill, outline=outline, width=width)
        items.append(r)
        inset = 14 * self.zoom
        l1 = self.canvas.create_line(x1 + inset, y1, x1 + inset, y2, fill=outline, width=max(width * 0.8, 1.0))
        l2 = self.canvas.create_line(x2 - inset, y1, x2 - inset, y2, fill=outline, width=max(width * 0.8, 1.0))
        items.extend([l1, l2])
        return items

    def _draw_assignment_box(self, x1, y1, x2, y2, fill, outline, width) -> list[int]:
        """Draw standard assignment / process rectangle."""
        item = self.canvas.create_rectangle(x1, y1, x2, y2, fill=fill, outline=outline, width=width)
        return [item]

    def handle_click(self, screen_x: float, screen_y: float) -> FlowchartNode | None:
        """Find node under mouse click and trigger selection."""
        closest = self.canvas.find_closest(screen_x, screen_y)
        if closest and closest[0] in self._items_to_node:
            node_id = self._items_to_node[closest[0]]
            self.selected_node_id = node_id
            node = self.graph.nodes.get(node_id)
            if node and self.on_select_callback:
                self.on_select_callback(node)
            self.render()
            return node
        return None

    def zoom_in(self) -> None:
        self.zoom = min(self.zoom * 1.2, 2.5)
        self.render()

    def zoom_out(self) -> None:
        self.zoom = max(self.zoom / 1.2, 0.4)
        self.render()

    def reset_view(self) -> None:
        self.zoom = 1.0
        self.pan_x = 0.0
        self.pan_y = 0.0
        self.render()

    def zoom_to_node(self, node_id: str, target_zoom: float = 1.6) -> None:
        """Center the canvas on a specific node and zoom into it individually."""
        if not self.graph or node_id not in self.graph.nodes:
            return
        node = self.graph.nodes[node_id]
        canvas_w = self.canvas.winfo_width() or 800
        canvas_h = self.canvas.winfo_height() or 600
        self.zoom = target_zoom
        self.pan_x = (canvas_w / 2) - (node.x * self.zoom)
        self.pan_y = (canvas_h / 2) - (node.y * self.zoom)
        self.selected_node_id = node_id
        self.render()
