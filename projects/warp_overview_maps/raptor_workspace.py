# projects/warp_overview_maps/raptor_workspace.py
"""Authentic RAPTOR Flowchart Programming Environment & Workspace for WARP3.

Faithfully reproduces the layout and interactive workflow of the USAFA RAPTOR software:
  - Top Menu Bar & Toolbar (Run, Pause, Stop, Step, and Speed Slider)
  - Upper-Left Symbols Tool Palette (6 iconic RAPTOR flowchart shapes)
  - Lower-Left Watch Window (real-time variable inspection table)
  - Tabbed Workspace Area (main, VisualLearning, GameArena, ProjectEngine, Subsystems)
  - Authentic White Flowchart Canvas with True Branching & Loopback Routing
  - Bottom MasterConsole (displays standard RAPTOR execution terminal output)
"""
from __future__ import annotations

import json
import time
import tkinter as tk
from tkinter import ttk
from pathlib import Path
from typing import Any, Callable

from projects.warp_overview_maps.canonical_architecture_graph import (
    FlowchartGraph,
    FlowchartNode,
    NodeType,
    NodeStatus,
    build_warp_pipeline_flowchart,
    build_sub_visual_flowchart,
    build_sub_games_flowchart,
    build_sub_projects_flowchart,
    build_sub_cotrain_flowchart,
    build_subsystems_flowchart,
    build_sub_models_flowchart,
    build_sub_problem_web_flowchart,
    build_sub_write_gateway_flowchart,
    inject_live_telemetry_into_graph,
)
from projects.warp_overview_maps.human_observer_map import RAPTORCanvasRenderer


class RAPTORWorkspace(tk.Frame):
    """Composite Tkinter widget implementing the authentic RAPTOR programming interface."""

    def __init__(
        self,
        parent: tk.Widget,
        root_dir: Path | str,
        state_dir: Path | str,
        theme: str = "classic",
        on_run_click: Callable[[], None] | None = None,
        on_stop_click: Callable[[], None] | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(parent, **kwargs)
        self.root_dir = Path(root_dir)
        self.state_dir = Path(state_dir)
        self.theme = theme  # "classic" (white) or "dark"
        self.on_run_click = on_run_click
        self.on_stop_click = on_stop_click

        self._active_tab_name = "main"
        self._flowchart_mode: str = "pipeline"
        self.active_mode: str = "pipeline"
        self._execution_speed: int = 6  # 1 (Slow) to 10 (Fast)
        self._is_paused: bool = False
        self._graphs: dict[str, FlowchartGraph] = {}

        self._setup_ui()
        self._load_graphs()
        self._refresh_watch_variables()

    @property
    def pipeline_graph(self) -> FlowchartGraph:
        """Return the canonical pipeline flowchart graph."""
        return self._graphs.get("main")

    @property
    def subsystems_graph(self) -> FlowchartGraph:
        """Return the subsystems architecture flowchart graph."""
        return self._graphs.get("subsystems")

    def _setup_ui(self) -> None:
        """Construct the 4-quadrant RAPTOR window layout."""
        # Top Menu Bar Simulation
        self._build_menu_bar()

        # Top Tool & Execution Bar with Speed Slider
        self._build_toolbar()

        # Main horizontal split: Left Column (Symbols + Watch) vs Right Column (Workspace)
        self.main_paned = ttk.PanedWindow(self, orient=tk.HORIZONTAL)
        self.main_paned.pack(fill=tk.BOTH, expand=True)

        # 1. Left Column Frame (width ~240px)
        self.left_col_frame = tk.Frame(self.main_paned, bg="#f1f5f9" if self.theme == "classic" else "#1e293b", padx=4, pady=4)
        self.main_paned.add(self.left_col_frame, weight=1)

        # Left split: Symbols (Top) and Watch Window (Bottom)
        self.left_paned = ttk.PanedWindow(self.left_col_frame, orient=tk.VERTICAL)
        self.left_paned.pack(fill=tk.BOTH, expand=True)

        # Symbols Palette
        self.symbols_frame = tk.Frame(self.left_paned, bg="#ffffff" if self.theme == "classic" else "#0f172a", relief="groove", bd=1)
        self.left_paned.add(self.symbols_frame, weight=1)
        self._build_symbols_palette(self.symbols_frame)

        # Watch Window
        self.watch_frame = tk.Frame(self.left_paned, bg="#ffffff" if self.theme == "classic" else "#0f172a", relief="groove", bd=1)
        self.left_paned.add(self.watch_frame, weight=2)
        self._build_watch_window(self.watch_frame)

        # 2. Right Workspace Frame
        self.right_workspace_frame = tk.Frame(self.main_paned, bg="#ffffff" if self.theme == "classic" else "#0f172a")
        self.main_paned.add(self.right_workspace_frame, weight=4)

        # Workspace split: Tabs + Canvas (Top) vs MasterConsole (Bottom)
        self.right_paned = ttk.PanedWindow(self.right_workspace_frame, orient=tk.VERTICAL)
        self.right_paned.pack(fill=tk.BOTH, expand=True)

        # Flowchart Canvas area
        self.canvas_container = tk.Frame(self.right_paned, bg="#ffffff" if self.theme == "classic" else "#0f172a")
        self.right_paned.add(self.canvas_container, weight=4)
        self._build_canvas_area(self.canvas_container)

        # MasterConsole
        self.console_container = tk.Frame(self.right_paned, bg="#ffffff" if self.theme == "classic" else "#0f172a", relief="groove", bd=1)
        self.right_paned.add(self.console_container, weight=1)
        self._build_master_console(self.console_container)

    def _build_menu_bar(self) -> None:
        """Construct the Real-Time WARP System Map Header & Live Health Banner."""
        is_classic = (self.theme == "classic")
        bg_col = "#f8fafc" if is_classic else "#0f172a"
        self.menu_frame = tk.Frame(self, bg=bg_col, relief="flat", bd=1, padx=8, pady=4)
        self.menu_frame.pack(fill=tk.X, side=tk.TOP)

        # Title
        lbl_title = tk.Label(
            self.menu_frame, text="⚡ WARP3 ARCHITECTURE & REAL-TIME SYSTEM MAP",
            font=("Segoe UI", 10, "bold"), bg=bg_col,
            fg="#0284c7" if is_classic else "#38bdf8"
        )
        lbl_title.pack(side=tk.LEFT, padx=(4, 16))

        # Live telemetry pills
        pills_frame = tk.Frame(self.menu_frame, bg=bg_col)
        pills_frame.pack(side=tk.RIGHT, padx=4)

        self.lbl_pill_facts = tk.Label(
            pills_frame, text="🗄️ Work: reading…", font=("Segoe UI", 8, "bold"),
            bg="#e0f2fe" if is_classic else "#0369a1", fg="#0369a1" if is_classic else "#e0f2fe",
            padx=6, pady=2
        )
        self.lbl_pill_facts.pack(side=tk.LEFT, padx=3)

        self.lbl_pill_projects = tk.Label(
            pills_frame, text="📦 Projects: reading…", font=("Segoe UI", 8, "bold"),
            bg="#fef3c7" if is_classic else "#78350f", fg="#92400e" if is_classic else "#fef3c7",
            padx=6, pady=2
        )
        self.lbl_pill_projects.pack(side=tk.LEFT, padx=3)

        self.lbl_pill_models = tk.Label(
            pills_frame, text="🤖 Models: reading…", font=("Segoe UI", 8, "bold"),
            bg="#f3e8ff" if is_classic else "#581c87", fg="#6b21a8" if is_classic else "#f3e8ff",
            padx=6, pady=2
        )
        self.lbl_pill_models.pack(side=tk.LEFT, padx=3)

        self.lbl_pill_gate = tk.Label(
            pills_frame, text="🛡️ Gate: reading…", font=("Segoe UI", 8, "bold"),
            bg="#dcfce7" if is_classic else "#14532d", fg="#15803d" if is_classic else "#dcfce7",
            padx=6, pady=2
        )
        self.lbl_pill_gate.pack(side=tk.LEFT, padx=3)

    def _build_toolbar(self) -> None:
        """Construct the WARP operational controls, telemetry rate slider, and layer selectors."""
        is_classic = (self.theme == "classic")
        tb_bg = "#f1f5f9" if is_classic else "#1e293b"
        fg_col = "#0f172a" if is_classic else "#f8fafc"

        self.toolbar = tk.Frame(self, bg=tb_bg, padx=6, pady=3, relief="groove", bd=1)
        self.toolbar.pack(fill=tk.X, side=tk.TOP)

        # Operational Engine Controls
        self.btn_run = tk.Button(
            self.toolbar, text="▶ Resume Engine", font=("Segoe UI", 8, "bold"), relief="raised",
            bg="#22c55e" if is_classic else "#15803d", fg="#ffffff", padx=8, pady=1,
            cursor="hand2", command=self._on_run_press
        )
        self.btn_run.pack(side=tk.LEFT, padx=2)

        self.btn_pause = tk.Button(
            self.toolbar, text="⏸ Freeze Map", font=("Segoe UI", 8), relief="groove",
            bg="#fef08a" if is_classic else "#854d0e", fg="#854d0e" if is_classic else "#fef08a",
            padx=6, pady=1, cursor="hand2", command=self._on_pause_press
        )
        self.btn_pause.pack(side=tk.LEFT, padx=2)

        self.btn_stop = tk.Button(
            self.toolbar, text="🛑 ALL_STOP", font=("Segoe UI", 8, "bold"), relief="raised",
            bg="#ef4444" if is_classic else "#991b1b", fg="#ffffff", padx=8, pady=1,
            cursor="hand2", command=self._on_stop_press
        )
        self.btn_stop.pack(side=tk.LEFT, padx=2)

        self.btn_step = tk.Button(
            self.toolbar, text="👣 Next Symbol", font=("Segoe UI", 8), relief="groove",
            bg=tb_bg, fg=fg_col, padx=6, pady=1, cursor="hand2", command=self._on_step_press
        )
        self.btn_step.pack(side=tk.LEFT, padx=2)

        ttk.Separator(self.toolbar, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=6, pady=2)

        # Telemetry Rate Slider (Maintains speed_scale for backward compatibility)
        tk.Label(self.toolbar, text="Map refresh:", font=("Segoe UI", 8, "bold"), bg=tb_bg, fg=fg_col).pack(side=tk.LEFT, padx=(2, 0))
        tk.Label(self.toolbar, text="1s", font=("Segoe UI", 7), bg=tb_bg, fg="#64748b").pack(side=tk.LEFT)

        self.speed_scale = tk.Scale(
            self.toolbar, from_=1, to=10, orient=tk.HORIZONTAL, showvalue=False,
            length=75, bg=tb_bg, highlightthickness=0, command=self._on_speed_change
        )
        self.speed_scale.set(self._execution_speed)
        self.speed_scale.pack(side=tk.LEFT, padx=2)

        tk.Label(self.toolbar, text="10s", font=("Segoe UI", 7), bg=tb_bg, fg="#64748b").pack(side=tk.LEFT, padx=(0, 6))

        ttk.Separator(self.toolbar, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=4, pady=2)

        # 3 Semantic Layers of Complexity Controller
        tk.Label(self.toolbar, text="Layer:", font=("Segoe UI", 8, "bold"), bg=tb_bg, fg=fg_col).pack(side=tk.LEFT, padx=(2, 0))
        self._layer_buttons: dict[int, tk.Button] = {}
        for l, txt in [(1, "🌐 L1 Architecture & Add-ons"), (2, "⚡ L2 Real-Time Pipeline"), (3, "🔬 L3 Subsystems")]:
            btn = tk.Button(
                self.toolbar, text=txt, font=("Segoe UI", 8, "bold" if l == 2 else "normal"),
                relief="raised" if l == 2 else "flat",
                bg="#ffffff" if (is_classic and l == 2) else tb_bg,
                fg="#0284c7" if l == 2 else fg_col,
                padx=4, pady=1, cursor="hand2", command=lambda layer_num=l: self.set_layer(layer_num)
            )
            btn.pack(side=tk.LEFT, padx=1)
            self._layer_buttons[l] = btn

        ttk.Separator(self.toolbar, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=4, pady=2)

        # Zoom Controls
        tk.Button(self.toolbar, text="➕", font=("Segoe UI", 8), relief="flat", bg=tb_bg, fg=fg_col, command=self._zoom_in).pack(side=tk.LEFT, padx=1)
        tk.Button(self.toolbar, text="➖", font=("Segoe UI", 8), relief="flat", bg=tb_bg, fg=fg_col, command=self._zoom_out).pack(side=tk.LEFT, padx=1)
        tk.Button(self.toolbar, text="⟲ 100%", font=("Segoe UI", 8), relief="flat", bg=tb_bg, fg=fg_col, command=self._zoom_reset).pack(side=tk.LEFT, padx=1)
        tk.Button(
            self.toolbar, text="🔍 Zoom Part", font=("Segoe UI", 8, "bold"),
            relief="groove", bg="#0284c7" if is_classic else "#0369a1", fg="#ffffff",
            padx=5, pady=1, cursor="hand2",
            command=lambda: self.zoom_to_node(self.renderer.selected_node_id or "stage_projects")
        ).pack(side=tk.LEFT, padx=3)

        # Theme Switcher
        self.btn_theme = tk.Button(
            self.toolbar, text="🌓 Dark" if is_classic else "☀️ Classic", font=("Segoe UI", 8),
            relief="groove", bg=tb_bg, fg=fg_col, padx=6, pady=1, cursor="hand2", command=self._toggle_theme
        )
        self.btn_theme.pack(side=tk.LEFT, padx=4)

        # Live Runner Telemetry Badge on Right
        self.lbl_telemetry_status = tk.Label(
            self.toolbar, text="● RUNNER: STANDBY", font=("Segoe UI", 8, "bold"),
            bg=tb_bg, fg="#16a34a" if is_classic else "#38bdf8", padx=8
        )
        self.lbl_telemetry_status.pack(side=tk.RIGHT)
        self.lbl_flowchart_status = self.lbl_telemetry_status

    def _build_symbols_palette(self, parent: tk.Widget) -> None:
        """Construct the Active Subsystems & Alternative Add-ons Directory."""
        is_classic = (self.theme == "classic")
        bg_col = "#ffffff" if is_classic else "#0f172a"
        hdr_bg = "#e2e8f0" if is_classic else "#1e293b"
        txt_col = "#0f172a" if is_classic else "#f8fafc"

        # Header
        hdr = tk.Frame(parent, bg=hdr_bg, padx=6, pady=3)
        hdr.pack(fill=tk.X, side=tk.TOP)
        tk.Label(hdr, text="Active Systems & Add-ons", font=("Segoe UI", 8, "bold"), bg=hdr_bg, fg=txt_col).pack(side=tk.LEFT)

        # Directory Container
        body = tk.Frame(parent, bg=bg_col)
        body.pack(fill=tk.BOTH, expand=True)

        scr = ttk.Scrollbar(body, orient=tk.VERTICAL)
        canvas_dir = tk.Canvas(body, bg=bg_col, highlightthickness=0, yscrollcommand=scr.set)
        scr.configure(command=canvas_dir.yview)
        scr.pack(side=tk.RIGHT, fill=tk.Y)
        canvas_dir.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        list_frame = tk.Frame(canvas_dir, bg=bg_col)
        win_id = canvas_dir.create_window((0, 0), window=list_frame, anchor="nw")
        list_frame.bind("<Configure>", lambda e: canvas_dir.configure(scrollregion=canvas_dir.bbox("all")))
        canvas_dir.bind("<Configure>", lambda e: canvas_dir.itemconfig(win_id, width=e.width))

        self._addon_items = [
            ("⚙️", "Continuous Engine", "sys_runner", "start_node", "STANDBY", "#dcfce7", "#15803d"),
            ("🎨", "Visual Learning & Triage", "sys_visual", "stage_visual", "ACTIVE", "#fef3c7", "#b45309"),
            ("🎮", "Eye Game Player Arena", "sys_games", "stage_games", "READY", "#e0f2fe", "#0369a1"),
            ("🤖", "Model Fleet & Flaws", "sys_fleet", "stage_fleet", "READING", "#f3e8ff", "#6b21a8"),
            ("📦", "Project Engine", "sys_projects", "stage_projects", "NOT READ", "#fef9c3", "#854d0e"),
            ("🛡️", "Quality Gate & Anti-Slop", "sys_gate", "dec_gate", "READING", "#ffedd5", "#c2410c"),
            ("🗄️", "Unified Store", "sys_store", "io_receipts", "NOT READ", "#e0f2fe", "#0284c7"),
            ("🌐", "Problem Web & Defects", "sys_problem_web", "dec_gate", "READING", "#f1f5f9", "#475569"),
            ("🔒", "Guarded Write Gateway", "sys_record", "io_receipts", "SAFE", "#dcfce7", "#166534"),
            ("📬", "External Assist Mailbox", "sys_mailbox", "io_ingest", "SYNCED", "#f3e8ff", "#7e22ce"),
        ]

        self._addon_labels: dict[str, tk.Label] = {}
        for icon, title, sys_id, pipeline_id, initial_badge, bg_chip, fg_chip in self._addon_items:
            card = tk.Frame(list_frame, bg=bg_col, relief="groove", bd=1, padx=4, pady=3)
            card.pack(fill=tk.X, padx=3, pady=2)

            lbl_title = tk.Label(
                card, text=f"{icon} {title}", font=("Segoe UI", 8, "bold"),
                bg=bg_col, fg=txt_col, anchor=tk.W, cursor="hand2"
            )
            lbl_title.pack(side=tk.LEFT, fill=tk.X, expand=True)

            badge = tk.Label(
                card, text=initial_badge, font=("Segoe UI", 7, "bold"),
                bg=bg_chip if is_classic else "#1e293b",
                fg=fg_chip if is_classic else "#38bdf8",
                padx=4, pady=1
            )
            badge.pack(side=tk.RIGHT)
            self._addon_labels[sys_id] = badge

            def on_card_click(event, s_id=sys_id, p_id=pipeline_id):
                if self.renderer and self.renderer.graph:
                    if s_id in self.renderer.graph.nodes:
                        self.zoom_to_node(s_id)
                    elif p_id in self.renderer.graph.nodes:
                        self.zoom_to_node(p_id)
                    else:
                        self.zoom_to_node(s_id)
            card.bind("<Button-1>", on_card_click)
            lbl_title.bind("<Button-1>", on_card_click)

    def _build_watch_window(self, parent: tk.Widget) -> None:
        """Construct the RAPTOR Watch Window displaying live variables and block inspector."""
        is_classic = (self.theme == "classic")
        txt_col = "#0f172a" if is_classic else "#f8fafc"
        bg_col = "#ffffff" if is_classic else "#0f172a"

        # Notebook for Watch vs Inspector
        self.watch_notebook = ttk.Notebook(parent)
        self.watch_notebook.pack(fill=tk.BOTH, expand=True)

        # Tab 1: Watch Variables
        tab_vars = tk.Frame(self.watch_notebook, bg=bg_col)
        self.watch_notebook.add(tab_vars, text="🔍 Watch")

        tree_frame = tk.Frame(tab_vars, bg=bg_col)
        tree_frame.pack(fill=tk.BOTH, expand=True)

        columns = ("variable", "value")
        self.watch_tree = ttk.Treeview(tree_frame, columns=columns, show="headings", height=8)
        self.watch_tree.heading("variable", text="Variable")
        self.watch_tree.heading("value", text="Value")
        self.watch_tree.column("variable", width=95, anchor="w")
        self.watch_tree.column("value", width=125, anchor="w")

        scrollbar = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.watch_tree.yview)
        self.watch_tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.watch_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # Tab 2: Block Inspector
        tab_insp = tk.Frame(self.watch_notebook, bg=bg_col, padx=6, pady=6)
        self.watch_notebook.add(tab_insp, text="📋 Inspector")

        self.lbl_insp_title = tk.Label(
            tab_insp, text="Select a block to inspect",
            font=("Segoe UI", 9, "bold"), fg="#0284c7" if is_classic else "#38bdf8",
            bg=bg_col, anchor=tk.W, wraplength=210, justify="left"
        )
        self.lbl_insp_title.pack(fill=tk.X, pady=(0, 2))

        self.lbl_insp_type = tk.Label(
            tab_insp, text="Shape: —",
            font=("Segoe UI", 8), fg="#475569" if is_classic else "#94a3b8",
            bg=bg_col, anchor=tk.W
        )
        self.lbl_insp_type.pack(fill=tk.X, pady=(0, 2))

        self.lbl_insp_status = tk.Label(
            tab_insp, text="Status: —",
            font=("Segoe UI", 8, "bold"), fg="#16a34a" if is_classic else "#4ade80",
            bg=bg_col, anchor=tk.W
        )
        self.lbl_insp_status.pack(fill=tk.X, pady=(0, 2))

        self.lbl_insp_desc = tk.Label(
            tab_insp, text="Click any flowchart shape on the canvas to inspect.",
            font=("Segoe UI", 8), fg="#64748b" if is_classic else "#94a3b8",
            bg=bg_col, wraplength=210, justify="left", anchor=tk.W
        )
        self.lbl_insp_desc.pack(fill=tk.X, pady=(0, 3))

        self.btn_insp_zoom = tk.Button(
            tab_insp, text="🔍 Zoom Into This Part", font=("Segoe UI", 8, "bold"),
            bg="#0284c7" if is_classic else "#0369a1", fg="#ffffff", relief="flat", padx=4, pady=2, cursor="hand2",
            command=lambda: self.zoom_to_node(self.renderer.selected_node_id or "stage_projects")
        )
        self.btn_insp_zoom.pack(fill=tk.X, pady=(0, 4))

        tk.Label(
            tab_insp, text="DETAILS:", font=("Segoe UI", 7, "bold"),
            fg="#64748b" if is_classic else "#94a3b8", bg=bg_col
        ).pack(anchor=tk.W, pady=(2, 1))

        self.insp_details_text = tk.Text(
            tab_insp, bg="#f8fafc" if is_classic else "#020617",
            fg=txt_col, font=("Consolas", 8), relief="flat", height=6, wrap=tk.WORD
        )
        self.insp_details_text.pack(fill=tk.BOTH, expand=True)

    def _build_canvas_area(self, parent: tk.Widget) -> None:
        """Construct the workspace tab bar, authentic RAPTOR canvas, and pseudocode text container."""
        is_classic = (self.theme == "classic")
        tb_bg = "#e2e8f0" if is_classic else "#1e293b"

        # Workspace Tab Bar
        self.tab_bar = tk.Frame(parent, bg=tb_bg, padx=4, pady=2)
        self.tab_bar.pack(fill=tk.X, side=tk.TOP)

        self._tab_buttons: dict[str, tk.Button] = {}
        tabs = [
            ("main", "⚡ Execution Loop"),
            ("subsystems", "🏛️ Architecture & Add-ons"),
            ("sub_project_engine", "📦 Project Engine"),
            ("sub_visual_learning", "🎨 Visual Learning"),
            ("sub_eye_games", "🎮 Game Arena"),
            ("sub_model_fleet", "🤖 Model Fleet"),
            ("sub_problem_web", "🌐 Problem Web"),
            ("sub_write_gateway", "🔒 Write Gateway"),
            ("sub_eye_cotraining", "👁️ Eye CoTrainer"),
            ("pseudocode", "📜 Pseudocode"),
        ]

        for graph_key, display_name in tabs:
            btn = tk.Button(
                self.tab_bar, text=display_name, font=("Segoe UI", 8, "bold" if graph_key == "main" else "normal"),
                relief="raised" if graph_key == "main" else "flat",
                bg="#ffffff" if (is_classic and graph_key == "main") else tb_bg,
                fg="#0284c7" if graph_key == "main" else ("#1e293b" if is_classic else "#cbd5e1"),
                padx=6, pady=2, cursor="hand2", command=lambda gk=graph_key: self._switch_tab(gk)
            )
            btn.pack(side=tk.LEFT, padx=1)
            self._tab_buttons[graph_key] = btn

        # 1. Canvas & Scrollbars
        self.canvas_box = tk.Frame(parent, bg="#ffffff" if is_classic else "#0f172a")
        self.canvas_box.pack(fill=tk.BOTH, expand=True)

        self.canvas = tk.Canvas(
            self.canvas_box, bg="#ffffff" if is_classic else "#0f172a",
            highlightthickness=0
        )
        self.canvas.pack(fill=tk.BOTH, expand=True)

        # 2. Pseudocode / Overview Text Container (initially hidden)
        self.overview_text_container = tk.Frame(parent, bg="#ffffff" if is_classic else "#0f172a")
        scr_text = ttk.Scrollbar(self.overview_text_container, orient=tk.VERTICAL)
        self.overview_text = tk.Text(
            self.overview_text_container, bg="#ffffff" if is_classic else "#020617",
            fg="#0f172a" if is_classic else "#f8fafc",
            insertbackground="#0f172a" if is_classic else "#f8fafc",
            wrap=tk.WORD, font=("Consolas", 9),
            yscrollcommand=scr_text.set
        )
        scr_text.configure(command=self.overview_text.yview)
        scr_text.pack(side=tk.RIGHT, fill=tk.Y)
        self.overview_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.overview_text_container.pack_forget()

        # Connect RAPTORCanvasRenderer
        self.renderer = RAPTORCanvasRenderer(self.canvas, theme=self.theme)
        self.renderer.on_select_callback = self.on_select_flowchart_node

        # Bind canvas interaction
        self.canvas.bind("<Button-1>", self._on_canvas_click)
        self.canvas.bind("<Double-Button-1>", self._on_canvas_double_click)
        self.canvas.bind("<B1-Motion>", self._on_canvas_drag)
        self.canvas.bind("<Button-2>", self._on_canvas_pan_start)
        self.canvas.bind("<B2-Motion>", self._on_canvas_drag)
        self.canvas.bind("<Button-3>", self._on_canvas_pan_start)
        self.canvas.bind("<B3-Motion>", self._on_canvas_drag)
        self.canvas.bind("<MouseWheel>", self._on_mousewheel)
        self.canvas.bind("<Configure>", lambda e: self.renderer.render() if self.renderer else None)

    def _build_master_console(self, parent: tk.Widget) -> None:
        """Construct the Live Event Stream & Activity Journal terminal pane."""
        is_classic = (self.theme == "classic")
        hdr_bg = "#e2e8f0" if is_classic else "#1e293b"
        txt_col = "#0f172a" if is_classic else "#f8fafc"
        bg_col = "#ffffff" if is_classic else "#0f172a"

        # Header Bar
        hdr = tk.Frame(parent, bg=hdr_bg, padx=6, pady=2)
        hdr.pack(fill=tk.X, side=tk.TOP)
        tk.Label(hdr, text="Live Event Stream & Activity Journal", font=("Segoe UI", 8, "bold"), bg=hdr_bg, fg=txt_col).pack(side=tk.LEFT)

        tk.Button(
            hdr, text="Clear", font=("Segoe UI", 7), relief="flat",
            bg=hdr_bg, fg=txt_col, command=self._clear_console, padx=4
        ).pack(side=tk.RIGHT, padx=2)

        tk.Button(
            hdr, text="Copy", font=("Segoe UI", 7), relief="flat",
            bg=hdr_bg, fg=txt_col, command=self._copy_console, padx=4
        ).pack(side=tk.RIGHT, padx=2)

        # Terminal Text Area
        scr = ttk.Scrollbar(parent, orient=tk.VERTICAL)
        self.console_text = tk.Text(
            parent, bg=bg_col, fg="#0f172a" if is_classic else "#f8fafc",
            font=("Consolas", 8), height=5, wrap=tk.WORD, relief="flat",
            yscrollcommand=scr.set
        )
        scr.configure(command=self.console_text.yview)
        scr.pack(side=tk.RIGHT, fill=tk.Y)
        self.console_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self._log_console("RAPTOR Flowchart Architecture & Real-Time System Map")
        self._log_console("Workspace loaded: warp_continuous_pipeline [main]")
        self._log_console("---- Monitoring continuous loop and all alternative add-ons ----")

    def _load_graphs(self) -> None:
        """Pre-construct all main and subchart FlowchartGraph objects."""
        self._graphs["main"] = build_warp_pipeline_flowchart(self.root_dir, self.state_dir)
        self._graphs["subsystems"] = build_subsystems_flowchart(self.root_dir, self.state_dir)
        self._graphs["sub_visual_learning"] = build_sub_visual_flowchart(self.root_dir, self.state_dir)
        self._graphs["sub_eye_games"] = build_sub_games_flowchart(self.root_dir, self.state_dir)
        self._graphs["sub_project_engine"] = build_sub_projects_flowchart(self.root_dir, self.state_dir)
        self._graphs["sub_model_fleet"] = build_sub_models_flowchart(self.root_dir, self.state_dir)
        self._graphs["sub_problem_web"] = build_sub_problem_web_flowchart(self.root_dir, self.state_dir)
        self._graphs["sub_write_gateway"] = build_sub_write_gateway_flowchart(self.root_dir, self.state_dir)
        self._graphs["sub_eye_cotraining"] = build_sub_cotrain_flowchart(self.root_dir, self.state_dir)

        # Set default active graph
        if self.renderer and "main" in self._graphs:
            self.renderer.set_graph(self._graphs["main"])

    def _switch_tab(self, graph_key: str) -> None:
        """Switch workspace tabs to show subchart or main pipeline."""
        if graph_key == "pseudocode":
            self.switch_mode("pseudocode")
            return
        if graph_key not in self._graphs:
            return
        self._active_tab_name = graph_key
        self._flowchart_mode = "pipeline" if graph_key == "main" else graph_key
        self.active_mode = self._flowchart_mode
        is_classic = (self.theme == "classic")
        tb_bg = "#e2e8f0" if is_classic else "#1e293b"

        # Show canvas box, hide pseudocode
        if hasattr(self, "overview_text_container"):
            self.overview_text_container.pack_forget()
        if hasattr(self, "canvas_box"):
            self.canvas_box.pack(fill=tk.BOTH, expand=True)

        # Update tab button highlights
        for gk, btn in self._tab_buttons.items():
            if gk == graph_key:
                btn.configure(
                    relief="raised", bg="#ffffff" if is_classic else "#334155",
                    fg="#0284c7" if is_classic else "#38bdf8", font=("Segoe UI", 8, "bold")
                )
            else:
                btn.configure(
                    relief="flat", bg=tb_bg,
                    fg="#1e293b" if is_classic else "#cbd5e1", font=("Segoe UI", 8, "normal")
                )

        # Set graph in canvas renderer
        self.renderer.set_graph(self._graphs[graph_key])
        self._log_console(f"Switched subchart: {self._graphs[graph_key].title}")

    def set_layer(self, layer: int) -> None:
        """Set complexity zoom layer: 1 (Macro Overview), 2 (Pipeline Flow), 3 (Micro Internals)."""
        self._complexity_layer = layer
        is_classic = (self.theme == "classic")
        tb_bg = "#f1f5f9" if is_classic else "#1e293b"

        for l, btn in getattr(self, "_layer_buttons", {}).items():
            if l == layer:
                btn.configure(
                    relief="raised", bg="#ffffff" if is_classic else "#334155",
                    fg="#0284c7" if is_classic else "#38bdf8", font=("Segoe UI", 8, "bold")
                )
            else:
                btn.configure(
                    relief="flat", bg=tb_bg,
                    fg="#1e293b" if is_classic else "#cbd5e1", font=("Segoe UI", 8, "normal")
                )

        if layer == 1:
            self._switch_tab("subsystems")
            if self.renderer:
                self.renderer.zoom = 0.75
                self.renderer.render()
            self._log_console("🌐 Layer 1 (Macro Overview): Subsystems architecture view.")
        elif layer == 2:
            self._switch_tab("main")
            if self.renderer:
                self.renderer.zoom = 1.0
                self.renderer.render()
            self._log_console("⚡ Layer 2 (Pipeline Flow): Algorithmic flowchart execution loop.")
        elif layer == 3:
            target_id = self.renderer.selected_node_id or "stage_projects"
            self.zoom_to_node(target_id)
            self._log_console(f"🔬 Layer 3 (Micro Internals): Deep zoom on node '{target_id}'.")

    def switch_mode(self, mode: str) -> None:
        """Switch view modes: 'pipeline', 'subsystems', or 'pseudocode'."""
        self._flowchart_mode = mode
        self.active_mode = mode
        is_classic = (self.theme == "classic")
        tb_bg = "#e2e8f0" if is_classic else "#1e293b"

        if mode == "pipeline":
            self._switch_tab("main")
        elif mode == "subsystems":
            self._switch_tab("subsystems")
        elif mode == "pseudocode":
            self._active_tab_name = "pseudocode"
            if hasattr(self, "canvas_box"):
                self.canvas_box.pack_forget()
            if hasattr(self, "overview_text_container"):
                self.overview_text_container.pack(fill=tk.BOTH, expand=True)
            for gk, btn in self._tab_buttons.items():
                if gk == "pseudocode":
                    btn.configure(
                        relief="raised", bg="#ffffff" if is_classic else "#334155",
                        fg="#0284c7" if is_classic else "#38bdf8", font=("Segoe UI", 8, "bold")
                    )
                else:
                    btn.configure(
                        relief="flat", bg=tb_bg,
                        fg="#1e293b" if is_classic else "#cbd5e1", font=("Segoe UI", 8, "normal")
                    )
            self._log_console("Switched view: Pseudocode Explorer")

    def on_select_flowchart_node(self, node: Any) -> None:
        """Update inspector side panel when a flowchart block is clicked."""
        if not hasattr(self, "lbl_insp_title"):
            return
        shape_names = {
            "start_end": "Capsule (Start/End Terminal)",
            "input_output": "Parallelogram (Input/Output)",
            "input": "Parallelogram (Input)",
            "output": "Parallelogram (Output)",
            "process": "Rectangle (Processing Stage)",
            "assignment": "Rectangle (Assignment)",
            "call": "Rectangle (Subroutine Call)",
            "selection": "Diamond (Decision / Gate)",
            "loop": "Diamond / Hexagon (Loop Header)",
            "decision": "Diamond (Decision / Gate)",
            "subroutine": "Double-Border (Subsystem Call)",
        }
        type_str = node.node_type.value if hasattr(node.node_type, "value") else str(node.node_type)
        self.lbl_insp_title.configure(text=f"{getattr(node, 'icon', '')} {node.title}".strip())
        self.lbl_insp_type.configure(text=f"Shape: {shape_names.get(type_str, type_str)}")

        st_val = node.status.value if hasattr(node.status, "value") else str(node.status)
        st_color = "#16a34a" if st_val == "passed" else ("#eab308" if st_val == "running" else "#ef4444")
        self.lbl_insp_status.configure(text=f"Status: {st_val.upper()} ({node.status_label or 'OK'})", fg=st_color)
        self.lbl_insp_desc.configure(text=node.subtitle or "No description provided.")

        if hasattr(self, "insp_details_text"):
            lines = []
            if getattr(node, "source_file", None):
                lines.append(f"Source: {node.source_file}")
            if getattr(node, "category", None):
                lines.append(f"Category: {node.category}")
            for k, v in getattr(node, "details", {}).items():
                lines.append(f"{k}: {v}")
            self.insp_details_text.configure(state=tk.NORMAL)
            self.insp_details_text.delete("1.0", tk.END)
            self.insp_details_text.insert("1.0", "\n".join(lines))
            self.insp_details_text.configure(state=tk.DISABLED)

        if self.renderer:
            self.renderer.selected_node_id = node.id
            self.renderer.render()

        self._on_node_selected(node)

    def _refresh_watch_variables(self, snapshot: dict | None = None) -> None:
        """Refresh the Watch Window with live telemetry from state."""
        # Clear existing items
        for item in self.watch_tree.get_children():
            self.watch_tree.delete(item)

        snapshot = snapshot if snapshot is not None else getattr(self, "_last_snapshot", {})
        alive = snapshot.get("worker_running", False)
        all_stop = snapshot.get("halted", False)
        ledger = snapshot.get("ledger", {})
        recent = snapshot.get("recent", [])
        latest = recent[0] if recent else {}
        workers = [p for p in snapshot.get("workers", []) if p.get("state") == "running"]
        pid = workers[0].get("pid", "unknown") if workers else "unknown"
        variables = [
            ("runner_state", "HALTED" if all_stop else f"ACTIVE (PID {pid})" if alive else "STANDBY"),
            ("all_stop", "RAISED" if all_stop else "CLEAR"),
            ("last_action", latest.get("verb") or "not recorded"),
            ("last_target", latest.get("target") or "not recorded"),
            ("completed_items", ledger.get("done", "not read")),
            ("proven_items", f"{ledger.get('done', 0)} proven"),
            ("open_work", ledger.get("open", "not read")),
            ("gate_health", snapshot.get("gate", {}).get("status", "not read")),
            ("subchart", self._active_tab_name),
        ]

        if self.renderer and self.renderer.selected_node_id:
            node = self.renderer.graph.nodes.get(self.renderer.selected_node_id) if self.renderer.graph else None
            if node:
                variables.append(("selected_node", node.title))
                variables.append(("node_status", node.status_label or node.status.value))

        for var, val in variables:
            self.watch_tree.insert("", "end", values=(var, val))

        # Update telemetry badge
        status_text = "● RUNNER: ACTIVE" if alive else ("● HALTED" if all_stop else "● STANDBY")
        status_fg = "#16a34a" if alive else ("#ef4444" if all_stop else "#64748b")
        if self.lbl_telemetry_status:
            self.lbl_telemetry_status.configure(text=status_text, fg=status_fg)
        if hasattr(self, "lbl_flowchart_status") and self.lbl_flowchart_status:
            self.lbl_flowchart_status.configure(text=status_text, fg=status_fg)

    def refresh_live_state(self, snapshot: dict) -> None:
        """Update live execution indicator, header pills, and dynamic node telemetry."""
        previous = getattr(self, "_last_snapshot", {})
        self._last_snapshot = snapshot
        if self._is_paused:
            return
        now = time.monotonic()
        if now - getattr(self, "_last_paint", 0) < self._execution_speed and all(snapshot.get(k) == previous.get(k) for k in ("halted", "worker_running")):
            return
        self._last_paint = now
        is_running = snapshot.get("worker_running", False)
        is_halted = snapshot.get("halted", False)
        ledger = snapshot.get("ledger", {})
        done_count = ledger.get("done", 0)
        open_count = ledger.get("open", 0)
        projects = snapshot.get("projects", [])
        proj_count = len(projects)
        models = snapshot.get("models", [])
        num_models = len(models)
        gate = snapshot.get("gate", {})
        gate_status = gate.get("status", "CHECKED")
        safeguards = gate.get("safeguards_monitored", 0)
        pweb = snapshot.get("problem_web", {})
        num_hotspots = len(pweb.get("hotspots", []))

        status_text = "● RUNNER: ACTIVE" if is_running else ("● HALTED" if is_halted else "● STANDBY")
        status_fg = "#16a34a" if is_running else ("#ef4444" if is_halted else "#64748b")
        if hasattr(self, "lbl_flowchart_status") and self.lbl_flowchart_status:
            self.lbl_flowchart_status.configure(text=status_text, fg=status_fg)
        if hasattr(self, "lbl_telemetry_status") and self.lbl_telemetry_status:
            self.lbl_telemetry_status.configure(text=status_text, fg=status_fg)

        # Update Top Header Telemetry Pills
        if hasattr(self, "lbl_pill_facts") and self.lbl_pill_facts:
            self.lbl_pill_facts.configure(text=f"🗄️ Work: {done_count} completed / {open_count} open")
        if hasattr(self, "lbl_pill_projects") and self.lbl_pill_projects:
            self.lbl_pill_projects.configure(text=f"📦 {proj_count} Projects")
        if hasattr(self, "lbl_pill_models") and self.lbl_pill_models:
            self.lbl_pill_models.configure(text=f"🤖 {num_models} Models Online" if num_models else "🤖 0 Models Online")
        if hasattr(self, "lbl_pill_gate") and self.lbl_pill_gate:
            self.lbl_pill_gate.configure(text=f"🛡️ Gate: {gate_status} ({safeguards} monitored)")

        # Update Left Add-ons Directory Badges
        if hasattr(self, "_addon_labels"):
            runner_badge = "ACTIVE" if is_running else ("HALTED" if is_halted else "STANDBY")
            if "sys_runner" in self._addon_labels:
                self._addon_labels["sys_runner"].configure(text=runner_badge)
            if "sys_projects" in self._addon_labels:
                self._addon_labels["sys_projects"].configure(text=f"{proj_count} ACTIVE")
            if "sys_store" in self._addon_labels:
                self._addon_labels["sys_store"].configure(text=f"{done_count} PROVEN")
            if "sys_fleet" in self._addon_labels:
                self._addon_labels["sys_fleet"].configure(text=f"{num_models} ONLINE" if num_models else "0 CONFIGURED")
            if "sys_gate" in self._addon_labels:
                self._addon_labels["sys_gate"].configure(text=str(gate_status).upper())
            if "sys_problem_web" in self._addon_labels:
                self._addon_labels["sys_problem_web"].configure(text=f"{num_hotspots} HOTSPOTS" if num_hotspots else "CLEAR")

        # Inject dynamic telemetry directly into active graph nodes
        if self.renderer and self.renderer.graph:
            inject_live_telemetry_into_graph(self.renderer.graph, snapshot, self.state_dir)
            self.renderer.render()

        self._refresh_watch_variables(snapshot)

    def zoom_in(self) -> None:
        self._zoom_in()

    def zoom_out(self) -> None:
        self._zoom_out()

    def zoom_reset(self) -> None:
        self._zoom_reset()

    def _highlight_symbol_type(self, node_type: NodeType) -> None:
        """Highlight symbols of the given type when clicked in the Symbols Palette."""
        if not self.renderer or not self.renderer.graph:
            return
        matching = [n for n in self.renderer.graph.nodes.values() if n.node_type == node_type]
        if matching:
            first = matching[0]
            self.renderer.selected_node_id = first.id
            self.renderer.render()
            self._log_console(f"Symbols Palette: Selected {node_type.value} -> '{first.title}'")
            self._refresh_watch_variables()

    def _on_node_selected(self, node: FlowchartNode) -> None:
        """Callback when user clicks a node on canvas."""
        self._log_console(f"Selected block: [{node.node_type.value.upper()}] {node.title}")
        self._refresh_watch_variables()

    def _log_console(self, text: str) -> None:
        """Append a log statement to the MasterConsole."""
        if hasattr(self, "console_text") and self.console_text:
            self.console_text.insert("end", f"{text}\n")
            self.console_text.see("end")

    def _clear_console(self) -> None:
        if hasattr(self, "console_text") and self.console_text:
            self.console_text.delete("1.0", "end")

    def _copy_console(self) -> None:
        if hasattr(self, "console_text") and self.console_text:
            txt = self.console_text.get("1.0", "end")
            self.clipboard_clear()
            self.clipboard_append(txt)

    def _on_run_press(self) -> None:
        self._log_console("▶ Runner requested from map toolbar.")
        if self.on_run_click:
            self.on_run_click()
        self._refresh_watch_variables()

    def _on_pause_press(self) -> None:
        self._is_paused = not self._is_paused
        status = "PAUSED" if self._is_paused else "RESUMED"
        self.btn_pause.configure(text="▶ Unfreeze Map" if self._is_paused else "⏸ Freeze Map")
        self._log_console(f"Map display {status.lower()}. The runner is unchanged.")
        if not self._is_paused:
            self._last_paint = 0
            self.refresh_live_state(getattr(self, "_last_snapshot", {}))

    def _on_stop_press(self) -> None:
        self._log_console("⏹ STOP pressed — signaling runner.")
        if self.on_stop_click:
            self.on_stop_click()
        self._refresh_watch_variables()

    def _on_step_press(self) -> None:
        self._log_console("STEP executed: Inspecting the next symbol in the map.")
        # Advance active node visually
        if self.renderer and self.renderer.graph:
            nodes = list(self.renderer.graph.nodes.keys())
            if nodes:
                cur = self.renderer.graph.active_node_id or self.renderer.selected_node_id
                next_idx = (nodes.index(cur) + 1) % len(nodes) if cur in nodes else 0
                next_id = nodes[next_idx]
                self.renderer.selected_node_id = next_id
                self.renderer.graph.active_node_id = next_id
                self.renderer.render()
                self._refresh_watch_variables()

    def _on_speed_change(self, val: str) -> None:
        self._execution_speed = int(val)
        self._log_console(f"Execution speed set to: {self._execution_speed}/10 (Map refresh interval: {self._execution_speed}s)")

    def _toggle_theme(self) -> None:
        self.theme = "dark" if self.theme == "classic" else "classic"
        if self.renderer:
            self.renderer.set_theme(self.theme)
        if self.btn_theme:
            self.btn_theme.configure(text="🌓 Dark" if self.theme == "classic" else "☀️ Classic")
        # Update colors on child containers
        is_classic = (self.theme == "classic")
        tb_bg = "#f1f5f9" if is_classic else "#1e293b"
        fg_col = "#0f172a" if is_classic else "#f8fafc"
        self.toolbar.configure(bg=tb_bg)
        self.left_col_frame.configure(bg="#f1f5f9" if is_classic else "#1e293b")
        self.right_workspace_frame.configure(bg="#ffffff" if is_classic else "#0f172a")
        self.console_text.configure(bg="#ffffff" if is_classic else "#0f172a", fg=fg_col)
        self._refresh_watch_variables()

    def _zoom_in(self) -> None:
        if self.renderer:
            self.renderer.zoom_in()

    def _zoom_out(self) -> None:
        if self.renderer:
            self.renderer.zoom_out()

    def _zoom_reset(self) -> None:
        if self.renderer:
            self.renderer.reset_view()

    def _on_canvas_click(self, event: Any) -> None:
        self._pan_start = (event.x, event.y)
        if self.renderer:
            self.renderer.handle_click(event.x, event.y)

    def _on_canvas_double_click(self, event: Any) -> None:
        """Double click centers and zooms directly into the clicked node."""
        if self.renderer:
            node = self.renderer.handle_click(event.x, event.y)
            if node:
                self.zoom_to_node(node.id)

    def zoom_to_node(self, node_id: str) -> None:
        """Zoom and center camera directly onto an individual node."""
        if self.renderer:
            self.renderer.zoom_to_node(node_id, target_zoom=1.6)
            self._log_console(f"🔍 Focused & zoomed into block: {node_id}")
            self._refresh_watch_variables()

    def _on_canvas_pan_start(self, event: Any) -> None:
        self._pan_start = (event.x, event.y)

    def _on_canvas_drag(self, event: Any) -> None:
        if not self.renderer:
            return
        dx = event.x - self._pan_start[0]
        dy = event.y - self._pan_start[1]
        self._pan_start = (event.x, event.y)
        self.renderer.pan_x += dx / max(self.renderer.zoom, 0.1)
        self.renderer.pan_y += dy / max(self.renderer.zoom, 0.1)
        self.renderer.render()

    def _on_mousewheel(self, event: Any) -> None:
        if not self.renderer:
            return
        if event.delta > 0:
            self.renderer.zoom_in()
        else:
            self.renderer.zoom_out()
