# WARP2/warp2/ui/observer.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/ui/observer.py
#  Used by   : Andrew, launchers (`python -m warp2.ui.observer`, `WARP2.bat`),
#              CLI (`python -m warp2.run cockpit`).
#  Uses      : (stdlib) tkinter, ttk, pathlib, time, sys; warp2.ui.snapshot,
#              warp2.ui.theme, warp2.record.stop, warp2.record.all_stop (the
#              emergency stop: flag, then kill), warp2.ui.make_tab (the
#              Make Cycle tab), warp2.ui.webs_tab (the Webs tab).
#  Description:
#    Standalone Read-Only Observer GUI Cockpit — the human control window over WARP2.
#    Renders real-time model progress, action trajectory, work ledger, and features
#    an emergency ALL_STOP halt button and auto-refreshing dashboard.
#  User intention (Andrew):
#    "One launcher, one stop, one monitor. The standalone own-window observer...
#    The GUI never writes state except for the emergency stop."
# ============================================================================
from __future__ import annotations

import math
import os
import sys
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk
from typing import Any

from warp2.record.stop import Halt
from warp2.ui.snapshot import ObserverSnapshot
from warp2.ui.theme import (
    ACCENT_BLUE,
    ACCENT_GREEN,
    ACCENT_RED,
    ACCENT_YELLOW,
    BG_CARD,
    BG_DARK,
    BG_INPUT,
    EDGE_ALTERNATIVE,
    EDGE_CAUSES,
    EDGE_COMPOSES,
    EDGE_CONTAINS,
    EDGE_DEFINES,
    EDGE_DEPENDS,
    EDGE_DERIVES,
    EDGE_DIMMED,
    EDGE_DISAGREES,
    EDGE_EQUIVALENT,
    EDGE_GOVERNS,
    EDGE_INVERTS,
    EDGE_PRACTICES,
    EDGE_REMEDIES,
    EDGE_REQUIRES,
    EDGE_SUPPORTS,
    EDGE_VERIFIES,
    FG_PRIMARY,
    FG_SECONDARY,
    NODE_ALTERNATIVE,
    NODE_AREA,
    NODE_COMPONENT,
    NODE_COMPOSITE,
    NODE_CONCEPT,
    NODE_DIMMED,
    NODE_EVAL,
    NODE_FINDING,
    NODE_GAME,
    NODE_LOGIC,
    NODE_POINT,
    NODE_PROBLEM,
    NODE_PROOF,
    NODE_RECIPE,
    NODE_SELECTED,
    NODE_SKILL,
    NODE_WEB,
    STOP_RED,
    EQ_STRUCTURAL,
    EQ_LOGIC,
    EQ_ACTION,
    EQ_SEMANTIC,
    PRIORITY_P0,
    PRIORITY_P1,
    PRIORITY_P2,
    OUTCOME_SUCCESS,
    OUTCOME_HALT,
    OUTCOME_DEFER,
    OUTCOME_INFO,
    SEV_CRITICAL,
    SEV_MAJOR,
    SEV_MINOR,
    SEV_COSMETIC,
    SALIENCE_NOMINAL,
    SALIENCE_ADVISORY,
    SALIENCE_WARNING,
    SALIENCE_CRITICAL,
    BG_BOARDROOM,
    CARD_BOARDROOM,
    ACCENT_BOARDROOM,
    project_title,
    relation_description,
    role_title,
    surface,
)
from warp2.ui.environment import (
    AdaptiveSalienceEngine,
    EnvironmentMode,
    EnvironmentProfile,
    OperatorPersona,
    SalienceLevel,
    ThreatEvent,
)
from warp2.ui.micro_systems import (
    ASTSyntaxProbe,
    DiffInspectorProbe,
    KnowledgeEgoProbe,
    MicroSystemRegistry,
    ModelFlawRadar,
    VRAMHardwareProbe,
)
from warp2.record.swallowed import noted


# How often the record is read, and how often the window is repainted. The
# reading happens on its own thread and the painting on Tk's, so these are two
# independent rates rather than one budget — a read that takes longer than its
# interval delays the next read and nothing else.
GATHER_SECONDS = 2.0
# Intention: how often the code map asks whether the source has changed. It
# is a picture of the tree, not a reading of the run, so once a minute is
# plenty — and it is on its own thread, so a slow build costs the cockpit
# nothing (2026-09-20).
MAP_SECONDS = 60.0
PAINT_MS = 1000


class ObserverWindow:
    """The Desktop GUI Cockpit for WARP2."""

    def __init__(self, root_dir: Path | str, state_dir: Path | str) -> None:
        """Intention: make the cockpit window — its paths, reader, Tk root and all view state — then build it and start painting."""
        self.root_dir = Path(root_dir).resolve()
        self.state_dir = Path(state_dir).resolve()
        self.snapshot_gatherer = ObserverSnapshot(self.root_dir, self.state_dir)
        self.stop = Halt(self.state_dir)

        self.tk_root = tk.Tk()
        self.tk_root.title("WARP2 Cockpit — Autonomous Sovereign Operating Environment")
        self.tk_root.geometry("1100x740")
        self.tk_root.minsize(880, 580)
        self.tk_root.configure(bg=BG_DARK)

        self._kg_positions: dict[str, tuple[float, float]] = {}
        self._kg_selected_node: str | None = None
        self._kg_dragged_node: str | None = None
        self._kg_drag_offset: tuple[float, float] = (0.0, 0.0)
        self._kg_data: dict[str, Any] = {}
        self._kg_domain: str = "🏛️ All Domains & Unified Topology"
        self._kg_search: str = ""
        self._kg_focused_node: str | None = None
        self._kg_history_stack: list[str] = []
        self._kg_history_index: int = -1
        self._kg_subgraph_data: dict[str, Any] | None = None
        self._kg_show_temporal_history: bool = False
        self._kg_zoom: float = 1.0
        self._kg_pan_x: float = 0.0
        self._kg_pan_y: float = 0.0
        self._kg_panning: bool = False
        self._kg_pan_start: tuple[float, float] = (0.0, 0.0)
        self._kg_hovered_node: str | None = None
        self._kg_layer: int = 1  # 1: Macro Webs, 2: Web Spine, 3: Ego-Graph
        self._kg_selected_web: str | None = None
        self._kg_web_bounds: dict[str, tuple[float, float, float, float]] = {}

        # System Map / RAPTOR Flowchart State
        self.flowchart_renderer: Any = None
        self._flowchart_mode: str = "pipeline"
        self._flowchart_pan_start: tuple[float, float] = (0.0, 0.0)
        self._pipeline_graph: Any = None
        self._subsystems_graph: Any = None

        # Environment Profile & Adaptive Salience State
        self.environment_profile = EnvironmentProfile.load(self.state_dir)
        self.adaptive_engine = AdaptiveSalienceEngine()
        self._active_threat: ThreatEvent | None = None
        self._threat_dismissed: bool = False

        self._setup_styles()
        self._build_layout()
        self._apply_environment_mode()
        self._latest: dict[str, Any] | None = None
        # Intention: what was last painted, and the code map built off the
        # Tk thread — see `_refresh` and `_gather_forever`.
        self._painted: dict[str, Any] | None = None
        self._code_map = ""
        self._code_stamp = None
        self._trouble = ""
        self._closing = False
        self._reader = threading.Thread(target=self._gather_forever,
                                        name="warp2-cockpit-reader", daemon=True)
        self._reader.start()
        # Intention: THE CODE MAP GETS ITS OWN THREAD (2026-09-20). It was
        # built on the reader's thread, and it builds a whole WARP2 machine —
        # store, pathway, fleet — which, while the loop is running and holding
        # the same store, can wait a very long time. Measured: after the
        # source changed, the cockpit froze on its first reading and never
        # took another, so every tab showed the first moment of the run for
        # ever. The readings are what the cockpit is for; the map is not
        # allowed to stop them.
        self._mapper = threading.Thread(target=self._map_forever,
                                        name="warp2-cockpit-mapper", daemon=True)
        self._mapper.start()
        self._refresh(initial=True)
        self._schedule_refresh()

    # Intention: the reading half, off the UI thread, for ever. A failure keeps
    # the last good picture on screen and says so rather than blanking it —
    # a cockpit that goes empty when a read fails is a cockpit that lies about
    # the machine.
    def _gather_forever(self) -> None:
        while not self._closing:
            began = time.monotonic()
            try:
                fresh = self.snapshot_gatherer.gather()
                # Intention: an unchanged reading is not handed on, so the
                # painter has nothing to redo (see `_refresh`).
                if fresh != self._latest:
                    self._latest = fresh
                self._trouble = ""
            except Exception as trouble:
                self._trouble = f"{type(trouble).__name__}: {trouble}"
            # Intention: THE READER MAY NOT CROWD OUT THE WINDOW. Python runs
            # one thread at a time, so a reader that gathered back to back —
            # 10 s a reading on the live record, every two seconds — left the
            # window's own thread almost no turns. It now rests three times as
            # long as its last reading took (never less than GATHER_SECONDS),
            # so it holds at most about a quarter of the time.
            time.sleep(max(GATHER_SECONDS, 3.0 * (time.monotonic() - began)))

    def _map_forever(self) -> None:
        """The code map, on its own thread, checked now and then.

        Intention: it only does anything when a source file has changed, and
        when it does it may be slow or may wait on the running loop. Here,
        that costs nothing but this thread.
        """
        while not self._closing:
            self._build_code_map()
            time.sleep(MAP_SECONDS)

    def _build_code_map(self) -> None:
        """The code map, rebuilt on this reader thread only when the source changed.

        Intention: THE COCKPIT WAS TOO SLOW TO USE (Andrew, 2026-09-18). Every
        second, on the Tk thread, `_refresh` built a whole WARP2 machine —
        store, pathway, fleet, action memory — and walked every source file's
        AST to write this text, and never closed the machine. Now it is built
        here, off the window's thread, when a file under warp2/ has changed
        since the last map, and the machine is closed after.
        """
        # Intention: NOT WHILE THE LOOP IS RUNNING (2026-09-20). This builds
        # a second WARP2 machine, which opens the same store the loop is
        # writing to — a second writer on one lane, and the thing most likely
        # to wait. The map is a picture of the tree, not of the run, so it
        # waits for a quiet moment instead.
        if (self._latest or {}).get("worker_running"):
            if not self._code_map:
                self._code_map = "CODE MAP: not built while the worker is running."
            return
        try:
            stamp = max((p.stat().st_mtime for p in (Path(self.root_dir) / "warp2").rglob("*.py")),
                        default=0.0)
        except OSError:
            return
        if stamp == self._code_stamp:
            return
        try:
            from warp2.overview import build as build_overview, pseudocode
            from warp2.run import build as build_machine
            machine = build_machine(self.root_dir, self.state_dir, run_id="observer-map")
            try:
                self._code_map = pseudocode(build_overview(self.root_dir, machine))
            finally:
                machine.close()
        except Exception as exc:
            self._code_map = f"CODE MAP UNAVAILABLE: {exc}"
        self._code_stamp = stamp

    def _setup_styles(self) -> None:
        """Intention: give the ttk tabs, tables and bars the cockpit's dark colours and fonts."""
        style = ttk.Style(self.tk_root)
        style.theme_use("clam")

        # Configure notebook and treeview for dark mode
        style.configure("TNotebook", background=BG_DARK, borderwidth=0)
        style.configure("TNotebook.Tab", background=BG_CARD, foreground=FG_PRIMARY,
                        padding=[12, 6], font=("Segoe UI", 10, "bold"))
        style.map("TNotebook.Tab",
                  background=[("selected", ACCENT_BLUE)],
                  foreground=[("selected", BG_DARK)])

        style.configure("Treeview", background=BG_CARD, foreground=FG_PRIMARY,
                        fieldbackground=BG_CARD, rowheight=24, font=("Consolas", 9))
        style.configure("Treeview.Heading", background=BG_INPUT, foreground=FG_PRIMARY,
                        font=("Segoe UI", 9, "bold"))
        style.map("Treeview", background=[("selected", ACCENT_BLUE)],
                  foreground=[("selected", BG_DARK)])

        style.configure("TProgressbar", thickness=14, troughcolor=BG_INPUT,
                        background=ACCENT_GREEN)

    def _build_layout(self) -> None:
        # 1. Top Control Bar (ALL_STOP + Status)
        """Intention: build the whole window once — top bar, metric cards, alert banner, tabs, micro-tool shelf, footer."""
        top_bar = tk.Frame(self.tk_root, bg=BG_CARD, height=64, padx=16, pady=12)
        top_bar.pack(fill=tk.X, side=tk.TOP)

        title_frame = tk.Frame(top_bar, bg=BG_CARD)
        title_frame.pack(side=tk.LEFT, fill=tk.Y)

        self.title_lbl = tk.Label(title_frame, text="WARP2 COCKPIT",
                                  font=("Segoe UI", 14, "bold"), fg=ACCENT_BLUE, bg=BG_CARD)
        self.title_lbl.pack(anchor=tk.W)

        self.status_lbl = tk.Label(title_frame, text="STATUS: CHECKING",
                                   font=("Segoe UI", 9, "bold"), fg=ACCENT_GREEN, bg=BG_CARD)
        self.status_lbl.pack(anchor=tk.W)

        # Environment Mode & Persona Selector
        mode_frame = tk.Frame(top_bar, bg=BG_CARD, padx=12)
        mode_frame.pack(side=tk.LEFT, padx=(16, 0))

        lbl_mode_title = tk.Label(
            mode_frame, text="ENVIRONMENT / OPERATIONAL LENS:", font=("Segoe UI", 7, "bold"),
            fg=FG_SECONDARY, bg=BG_CARD
        )
        lbl_mode_title.pack(anchor=tk.W)

        self.cmb_env_mode = ttk.Combobox(
            mode_frame,
            values=[
                "🏛️ Boardroom Horizon (The Mean)",
                "⚡ Andrew / Operator Focus",
                "📐 Subsystem Architect",
                "🛡️ Formal Quality Gatekeeper",
                "🤖 Fleet Commander",
                "⚠️ Defect Triage",
            ],
            state="readonly",
            width=28,
            font=("Segoe UI", 8),
        )
        if self.environment_profile.mode == EnvironmentMode.GLOBAL_MEAN:
            self.cmb_env_mode.set("🏛️ Boardroom Horizon (The Mean)")
        elif self.environment_profile.active_persona == OperatorPersona.ARCHITECT:
            self.cmb_env_mode.set("📐 Subsystem Architect")
        elif self.environment_profile.active_persona == OperatorPersona.GATEKEEPER:
            self.cmb_env_mode.set("🛡️ Formal Quality Gatekeeper")
        elif self.environment_profile.active_persona == OperatorPersona.FLEET_COMMANDER:
            self.cmb_env_mode.set("🤖 Fleet Commander")
        elif self.environment_profile.active_persona == OperatorPersona.TRIAGE:
            self.cmb_env_mode.set("⚠️ Defect Triage")
        else:
            self.cmb_env_mode.set("⚡ Andrew / Operator Focus")

        self.cmb_env_mode.pack(anchor=tk.W)
        self.cmb_env_mode.bind("<<ComboboxSelected>>", self._on_env_mode_changed)

        # Control Buttons on Right
        btn_frame = tk.Frame(top_bar, bg=BG_CARD)
        btn_frame.pack(side=tk.RIGHT, fill=tk.Y)

        self.btn_stop = tk.Button(
            btn_frame, text="🛑  ALL STOP", font=("Segoe UI", 11, "bold"),
            bg=STOP_RED, fg="white", activebackground="#B91C1C", activeforeground="white",
            padx=16, pady=4, relief=tk.RAISED, cursor="hand2", command=self._on_stop_clicked
        )
        self.btn_stop.pack(side=tk.LEFT, padx=6)

        self.btn_resume = tk.Button(
            btn_frame, text="▶  RESUME / CLEAR", font=("Segoe UI", 10, "bold"),
            bg=BG_INPUT, fg=FG_PRIMARY, activebackground=ACCENT_GREEN, activeforeground=BG_DARK,
            padx=12, pady=4, relief=tk.FLAT, cursor="hand2", command=self._on_resume_clicked
        )
        self.btn_resume.pack(side=tk.LEFT, padx=6)

        # Intention: THE WAY IN, FROM THE THING THAT SHOWS WHAT IS GOING ON.
        # Andrew, 2026-09-07: "I ran the bat and I only got one window — it
        # should either always open the user part or have a button to open it
        # in the cockpit, do both." The launcher opens both now; this is the
        # other half, for when the action centre has been closed and the cockpit
        # is still up. It opens as a window of THIS one, so closing it leaves
        # the cockpit alone and no second process is started.
        self.btn_ask = tk.Button(
            btn_frame, text="✋  ASK FOR SOMETHING", font=("Segoe UI", 10, "bold"),
            bg=BG_INPUT, fg=FG_PRIMARY, activebackground=ACCENT_BLUE,
            activeforeground=BG_DARK, padx=12, pady=4, relief=tk.FLAT,
            cursor="hand2", command=self._on_ask_clicked
        )
        self.btn_ask.pack(side=tk.LEFT, padx=6)

        # 2. Metric Cards Grid
        metrics_frame = tk.Frame(self.tk_root, bg=BG_DARK, padx=16, pady=10)
        metrics_frame.pack(fill=tk.X, side=tk.TOP)

        self.card_ledger = self._create_card(metrics_frame, "WORK LEDGER", "0 Done / 0 Open")
        self.card_ledger.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=4)

        self.card_progress = self._create_card(metrics_frame, "PROGRESS", "0.0%")
        self.card_progress.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=4)

        self.card_models = self._create_card(metrics_frame, "FLEET & HARDWARE", "0 Models")
        self.card_models.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=4)

        self.card_gate = self._create_card(metrics_frame, "QUALITY GATE", "Reading gate checks")
        self.card_gate.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=4)

        # 2b. Adaptive Threat Escalation Banner (Dynamic Salience)
        self.frame_escalation_banner = tk.Frame(
            self.tk_root, bg="#450A0A", highlightthickness=1, highlightbackground=SALIENCE_CRITICAL,
            padx=16, pady=6
        )

        self.lbl_escalation_badge = tk.Label(
            self.frame_escalation_banner, text="🚨 THREAT ALERT", font=("Segoe UI", 8, "bold"),
            bg="#450A0A", fg=SALIENCE_CRITICAL
        )
        self.lbl_escalation_badge.pack(side=tk.LEFT, padx=(0, 8))

        self.lbl_escalation_text = tk.Label(
            self.frame_escalation_banner, text="System Alert Description", font=("Segoe UI", 8),
            bg="#450A0A", fg=FG_PRIMARY, anchor=tk.W
        )
        self.lbl_escalation_text.pack(side=tk.LEFT, fill=tk.X, expand=True)

        self.btn_escalation_action = tk.Button(
            self.frame_escalation_banner, text="Remediate", font=("Segoe UI", 8, "bold"),
            bg=BG_INPUT, fg=FG_PRIMARY, activebackground=ACCENT_BLUE, activeforeground=BG_DARK,
            padx=10, pady=2, relief=tk.FLAT, cursor="hand2", command=self._on_escalation_action_clicked
        )
        self.btn_escalation_action.pack(side=tk.RIGHT, padx=4)

        self.btn_escalation_dismiss = tk.Button(
            self.frame_escalation_banner, text="✕ Dismiss", font=("Segoe UI", 7),
            bg=BG_CARD, fg=FG_SECONDARY, padx=6, pady=1, relief=tk.FLAT, cursor="hand2",
            command=self._on_escalation_dismiss_clicked
        )
        self.btn_escalation_dismiss.pack(side=tk.RIGHT, padx=2)

        # 3. Notebook / Tabs
        self.notebook = ttk.Notebook(self.tk_root)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=16, pady=10)

        # Tab 1: Trajectory
        self.tab_trajectory = tk.Frame(self.notebook, bg=BG_CARD, padx=8, pady=8)
        self.notebook.add(self.tab_trajectory, text="Activity Trajectory")
        self._build_trajectory_tab(self.tab_trajectory)

        # Tab 2: Models & Leases
        self.tab_models = tk.Frame(self.notebook, bg=BG_CARD, padx=8, pady=8)
        self.notebook.add(self.tab_models, text="Model Fleet")
        self._build_models_tab(self.tab_models)

        # Tab 3: Work Queue
        self.tab_queue = tk.Frame(self.notebook, bg=BG_CARD, padx=8, pady=8)
        self.notebook.add(self.tab_queue, text="Work Queue")
        self._build_queue_tab(self.tab_queue)

        # Tab 4: Projects
        self.tab_projects = tk.Frame(self.notebook, bg=BG_CARD, padx=8, pady=8)
        self.notebook.add(self.tab_projects, text="Projects")
        self._build_projects_tab(self.tab_projects)

        # Tab 5: Knowledge Graph
        self.tab_kg = tk.Frame(self.notebook, bg=BG_CARD, padx=8, pady=8)
        self.notebook.add(self.tab_kg, text="Knowledge Graph")
        self._build_kg_tab(self.tab_kg)

        self.tab_overview = tk.Frame(self.notebook, bg=BG_CARD, padx=8, pady=8)
        self.notebook.add(self.tab_overview, text="System Map")
        self._build_overview_tab(self.tab_overview)

        # Tab 6: Problem Web
        self.tab_problem_web = tk.Frame(self.notebook, bg=BG_CARD, padx=8, pady=8)
        self.notebook.add(self.tab_problem_web, text="Problem Web")
        self._build_problems_tab(self.tab_problem_web)

        # Tab 7: Make Cycle (warp2/ui/make_tab.py) — every job, level and step.
        self.tab_make = tk.Frame(self.notebook, bg=BG_CARD, padx=8, pady=8)
        self.notebook.add(self.tab_make, text="Make Cycle")
        from warp2.ui.make_tab import MakeTab
        self.make_tab = MakeTab(self.tab_make, self.state_dir)

        # Tab 8: Webs (warp2/ui/webs_tab.py) — the connection KG above the base.
        self.tab_webs = tk.Frame(self.notebook, bg=BG_CARD, padx=8, pady=8)
        self.notebook.add(self.tab_webs, text="Webs")
        from warp2.ui.webs_tab import WebsTab
        self.webs_tab = WebsTab(self.tab_webs, self.state_dir)

        # 3b. Extensible Situational Micro-Systems Shelf
        self.frame_micro_dock = tk.Frame(self.tk_root, bg=BG_CARD, padx=12, pady=4, relief=tk.FLAT)
        self.frame_micro_dock.pack(fill=tk.X, side=tk.BOTTOM)

        lbl_shelf = tk.Label(
            self.frame_micro_dock, text="🛠️ SITUATIONAL MICRO-SYSTEMS:",
            font=("Segoe UI", 8, "bold"), fg=ACCENT_BLUE, bg=BG_CARD
        )
        lbl_shelf.pack(side=tk.LEFT, padx=(2, 8))

        self._micro_buttons: dict[str, tk.Button] = {}
        for mdef in MicroSystemRegistry.get_all():
            btn = tk.Button(
                self.frame_micro_dock,
                text=f"{mdef.icon} {mdef.name.split()[0]}",
                font=("Segoe UI", 8),
                bg=BG_INPUT,
                fg=FG_PRIMARY,
                activebackground=ACCENT_BLUE,
                activeforeground=BG_DARK,
                padx=6,
                pady=1,
                relief=tk.FLAT,
                cursor="hand2",
                command=lambda mid=mdef.id: self._open_micro_system(mid),
            )
            btn.pack(side=tk.LEFT, padx=3)
            self._micro_buttons[mdef.id] = btn

        # 4. Status Bar at Bottom
        self.footer = tk.Label(
            self.tk_root, text="WARP2 sovereign environment · Reading only",
            font=("Segoe UI", 8), fg=FG_SECONDARY, bg=BG_DARK, anchor=tk.W, padx=16, pady=4
        )
        self.footer.pack(fill=tk.X, side=tk.BOTTOM)

    def _on_ask_clicked(self) -> None:
        """Open the action centre, or bring it forward if it is already open."""
        existing = getattr(self, "_ask_window", None)
        if existing is not None and existing.winfo_exists():
            existing.deiconify()
            existing.lift()
            return
        from warp2.ask.window import open_the_action_centre
        made = tk.Toplevel(self.tk_root)
        if open_the_action_centre(self.state_dir, root=made, root_dir=self.root_dir) is None:
            made.destroy()
            messagebox.showerror("WARP2", "The action centre could not open.")
            return
        self._ask_window = made

    def _create_card(self, parent: tk.Widget, title: str, initial_val: str) -> tk.Frame:
        """Intention: make one small metric card (title over value); the value label is kept on the frame for updates."""
        frame = tk.Frame(parent, bg=BG_CARD, padx=12, pady=10, relief=tk.FLAT)
        lbl_title = tk.Label(frame, text=title, font=("Segoe UI", 8, "bold"),
                             fg=FG_SECONDARY, bg=BG_CARD)
        lbl_title.pack(anchor=tk.W)
        lbl_val = tk.Label(frame, text=initial_val, font=("Segoe UI", 12, "bold"),
                           fg=FG_PRIMARY, bg=BG_CARD)
        lbl_val.pack(anchor=tk.W, pady=(4, 0))
        frame._val_label = lbl_val  # type: ignore
        return frame

    def _on_env_mode_changed(self, event: Any = None) -> None:
        """Handle user changing operational mode / persona from top combobox."""
        val = self.cmb_env_mode.get()
        if "Boardroom" in val:
            self.environment_profile.mode = EnvironmentMode.GLOBAL_MEAN
            self.environment_profile.active_persona = OperatorPersona.GENERAL
        elif "Architect" in val:
            self.environment_profile.mode = EnvironmentMode.USER_FOCUS
            self.environment_profile.active_persona = OperatorPersona.ARCHITECT
        elif "Gatekeeper" in val:
            self.environment_profile.mode = EnvironmentMode.USER_FOCUS
            self.environment_profile.active_persona = OperatorPersona.GATEKEEPER
        elif "Fleet" in val:
            self.environment_profile.mode = EnvironmentMode.USER_FOCUS
            self.environment_profile.active_persona = OperatorPersona.FLEET_COMMANDER
        elif "Triage" in val:
            self.environment_profile.mode = EnvironmentMode.USER_FOCUS
            self.environment_profile.active_persona = OperatorPersona.TRIAGE
        else:
            self.environment_profile.mode = EnvironmentMode.USER_FOCUS
            self.environment_profile.active_persona = OperatorPersona.GENERAL

        self.environment_profile.save(self.state_dir)
        self._apply_environment_mode()

    def _apply_environment_mode(self) -> None:
        """Apply active environment settings to window chrome and tab focus."""
        prof = self.environment_profile
        if prof.mode == EnvironmentMode.GLOBAL_MEAN:
            self.title_lbl.configure(
                text="WARP2 COCKPIT · BOARDROOM HORIZON (THE MEAN)", fg=ACCENT_BOARDROOM
            )
            if hasattr(self, "frame_micro_dock") and self.frame_micro_dock.winfo_manager() == "pack":
                self.frame_micro_dock.pack_forget()
            if hasattr(self, "notebook") and hasattr(self, "tab_overview"):
                self.notebook.select(self.tab_overview)
        else:
            persona_name = prof.active_persona.upper()
            self.title_lbl.configure(
                text=f"WARP2 COCKPIT · OPERATOR FOCUS [{persona_name}]", fg=ACCENT_BLUE
            )
            if hasattr(self, "frame_micro_dock") and self.frame_micro_dock.winfo_manager() != "pack":
                if hasattr(self, "footer"):
                    self.frame_micro_dock.pack(fill=tk.X, side=tk.BOTTOM, before=self.footer)
                else:
                    self.frame_micro_dock.pack(fill=tk.X, side=tk.BOTTOM)
            if hasattr(self, "notebook"):
                if prof.active_persona == OperatorPersona.ARCHITECT and hasattr(self, "tab_projects"):
                    self.notebook.select(self.tab_projects)
                elif prof.active_persona == OperatorPersona.FLEET_COMMANDER and hasattr(self, "tab_models"):
                    self.notebook.select(self.tab_models)
                elif prof.active_persona == OperatorPersona.TRIAGE and hasattr(self, "tab_problem_web"):
                    self.notebook.select(self.tab_problem_web)
                elif prof.active_persona == OperatorPersona.GATEKEEPER and hasattr(self, "tab_overview"):
                    self.notebook.select(self.tab_overview)

    def _on_escalation_action_clicked(self) -> None:
        """Execute recommended remediation when escalation action button is pressed."""
        if not self._active_threat:
            return
        t = self._active_threat
        if hasattr(self, "notebook") and hasattr(self, t.target_tab):
            self.notebook.select(getattr(self, t.target_tab))
        if t.remediation_action == "resume":
            self._on_resume_clicked()
        elif t.remediation_action in ("apply_batch", "view_hotspot"):
            if hasattr(self, "lbl_pweb_diag_result"):
                # Intention: this said remediation was "Active" and that
                # defects were being repaired, with nothing run and nothing
                # repaired (2026-09-20). It names the hotspot instead.
                self.lbl_pweb_diag_result.configure(
                    text=f"Hotspot: {t.title}. Nothing has been run — the menders act at the gate, on a write.",
                    fg=FG_SECONDARY,
                )
        elif t.remediation_action == "tune_equalizer":
            self._open_micro_system("model_flaw")
        elif t.recommended_micro_tool:
            self._open_micro_system(t.recommended_micro_tool)

    def _on_escalation_dismiss_clicked(self) -> None:
        """Dismiss active threat escalation banner for the current session."""
        self._threat_dismissed = True
        if hasattr(self, "frame_escalation_banner") and self.frame_escalation_banner.winfo_manager() == "pack":
            self.frame_escalation_banner.pack_forget()

    def _open_micro_system(self, micro_id: str) -> None:
        """Open a dedicated situational micro-tool flyout dialog."""
        mdef = MicroSystemRegistry.get(micro_id)
        if not mdef:
            return
        win = tk.Toplevel(self.tk_root)
        win.title(f"{mdef.icon} {mdef.name}")
        win.geometry("520x340")
        win.configure(bg=BG_CARD)
        win.transient(self.tk_root)

        header = tk.Frame(win, bg=BG_CARD, padx=12, pady=8)
        header.pack(fill=tk.X)
        tk.Label(
            header, text=f"{mdef.icon} {mdef.name.upper()}",
            font=("Segoe UI", 10, "bold"), fg=ACCENT_BLUE, bg=BG_CARD
        ).pack(anchor=tk.W)
        tk.Label(
            header, text=mdef.description, font=("Segoe UI", 8),
            fg=FG_SECONDARY, bg=BG_CARD
        ).pack(anchor=tk.W)

        content = tk.Frame(win, bg=BG_DARK, padx=12, pady=10)
        content.pack(fill=tk.BOTH, expand=True, padx=8, pady=4)

        if micro_id == "ast_syntax":
            tk.Label(content, text="Enter Python snippet or expression to parse AST invariants:", font=("Segoe UI", 8, "bold"), fg=FG_PRIMARY, bg=BG_DARK).pack(anchor=tk.W)
            txt_code = tk.Text(content, height=5, font=("Consolas", 9), bg=BG_INPUT, fg=FG_PRIMARY, insertbackground=FG_PRIMARY)
            txt_code.insert("1.0", "while True:\n    x = compute_step()\n    if x is None:\n        break")
            txt_code.pack(fill=tk.X, pady=4)
            lbl_res = tk.Label(content, text="Ready to validate AST.", font=("Consolas", 8), fg=ACCENT_GREEN, bg=BG_DARK, justify=tk.LEFT, anchor=tk.W)
            lbl_res.pack(fill=tk.X, pady=4)

            def do_validate():
                """Intention: check the typed Python with the AST probe and show valid or invalid in the dialog."""
                res = ASTSyntaxProbe.validate_code(txt_code.get("1.0", tk.END))
                if res["valid"]:
                    lbl_res.configure(text=f"VALID: {res['node_count']} AST nodes. {res['message']}", fg=ACCENT_GREEN)
                else:
                    lbl_res.configure(text=f"INVALID: {res['message']}", fg=ACCENT_RED)
            tk.Button(content, text="🔬 Parse & Diagnose AST", font=("Segoe UI", 8, "bold"), bg=BG_INPUT, fg=ACCENT_BLUE, padx=8, pady=3, relief=tk.FLAT, cursor="hand2", command=do_validate).pack(anchor=tk.E, pady=4)

        elif micro_id == "model_flaw":
            comp_list = self._latest.get("model_analysis", []) if self._latest else []
            all_flaws: list[str] = []
            for cp in comp_list:
                all_flaws.extend(cp.get("signature_flaws", []))
            depths = ModelFlawRadar.recommend_depths(all_flaws)
            lines = ["MODEL FLEET DEFECT SENSITIVITY RADAR:", "", f"Observed Signature Flaws: {', '.join(all_flaws) or 'none reported'}", "", "Recommended Adaptive Equalizer Depth Tuning:"]
            for band, d in depths.items():
                lines.append(f"  • {band.upper():12}: Depth {d} (Attention Level {'HIGH' if d>=3 else 'BALANCED'})")
            tk.Label(content, text="\n".join(lines), font=("Consolas", 9), fg=FG_PRIMARY, bg=BG_DARK, justify=tk.LEFT, anchor=tk.W).pack(anchor=tk.W)

        elif micro_id == "knowledge_ego":
            tk.Label(content, text="Semantic Concept Lookup (the store's facts):", font=("Segoe UI", 8, "bold"), fg=FG_PRIMARY, bg=BG_DARK).pack(anchor=tk.W)
            ent_q = tk.Entry(content, font=("Segoe UI", 9), bg=BG_INPUT, fg=FG_PRIMARY, insertbackground=FG_PRIMARY)
            ent_q.insert(0, "store")
            ent_q.pack(fill=tk.X, pady=4)
            lbl_kg_res = tk.Label(content, text="Ready to search knowledge graph.", font=("Consolas", 8), fg=FG_SECONDARY, bg=BG_DARK, justify=tk.LEFT, anchor=tk.W)
            lbl_kg_res.pack(fill=tk.BOTH, expand=True, pady=4)

            def do_kg_search():
                """Intention: look the typed word up in the last snapshot's graph nodes and list the matches."""
                snap = self._latest or {}
                res = KnowledgeEgoProbe.query_concept(ent_q.get(), snap)
                match_txt = "\n".join(f"  • {m.get('id', '')} ({m.get('kind', 'concept')})" for m in res['top_matches']) or "  No matching concepts found."
                lbl_kg_res.configure(text=f"Matched {res['match_count']} concepts:\n{match_txt}", fg=ACCENT_BLUE)
            tk.Button(content, text="🕸️ Query Knowledge Graph", font=("Segoe UI", 8, "bold"), bg=BG_INPUT, fg=ACCENT_BLUE, padx=8, pady=3, relief=tk.FLAT, cursor="hand2", command=do_kg_search).pack(anchor=tk.E, pady=4)

        elif micro_id == "vram_hardware":
            models = self._latest.get("models", []) if self._latest else []
            info = VRAMHardwareProbe.calculate_footprint(models)
            total_gb = info.get("graphics_memory_total_gb")
            used_gb = info.get("graphics_memory_used_gb")
            lines = [
                "LOCAL HARDWARE & CONTEXT:", "",
                f"Configured Models        : {info['loaded_model_count']}",
                f"With a context budget    : {info['models_with_budget']}",
                f"Total Context Window     : {info['total_context_tokens']:,} tokens",
                ("Graphics Memory          : not measured (no card answered)" if total_gb is None
                 else f"Graphics Memory          : {used_gb} GB used of {total_gb} GB"),
            ]
            tk.Label(content, text="\n".join(lines), font=("Consolas", 9), fg=FG_PRIMARY, bg=BG_DARK, justify=tk.LEFT, anchor=tk.W).pack(anchor=tk.W)

        elif micro_id == "diff_inspector":
            projs = self._latest.get("projects", []) if self._latest else []
            info = DiffInspectorProbe.inspect_projects(projs)
            lines = [
                "WORKTREE INSPECTOR:", "",
                f"Projects            : {info['active_projects']}",
                f"Total Python Sources: {info['total_files']}", "",
                "Counts only — pending changes are not read here.",
            ]
            tk.Label(content, text="\n".join(lines), font=("Consolas", 9), fg=FG_PRIMARY, bg=BG_DARK, justify=tk.LEFT, anchor=tk.W).pack(anchor=tk.W)

    def _build_trajectory_tab(self, parent: tk.Widget) -> None:
        # Top HUD: Throughput Telemetry & Sparkline Canvas
        """Intention: build the Activity Trajectory tab — throughput line, sparkline canvas and recent activity."""
        top_hud = tk.Frame(parent, bg=BG_CARD)
        top_hud.pack(side=tk.TOP, fill=tk.X, pady=(0, 6))

        self.lbl_traj_throughput = tk.Label(
            top_hud,
            text="THROUGHPUT: reading…",
            font=("Segoe UI", 8, "bold"),
            fg=ACCENT_GREEN,
            bg=BG_CARD,
            anchor=tk.W,
        )
        self.lbl_traj_throughput.pack(fill=tk.X, pady=(0, 2))

        self.canvas_traj_sparkline = tk.Canvas(
            top_hud, height=36, bg=BG_DARK, highlightthickness=1, highlightbackground=BG_INPUT
        )
        self.canvas_traj_sparkline.pack(fill=tk.X)

        # Center: Treeview Stream
        mid_frame = tk.Frame(parent, bg=BG_CARD)
        mid_frame.pack(fill=tk.BOTH, expand=True)

        cols = ("time", "verb", "target", "outcome", "score", "latency")
        self.tree_traj = ttk.Treeview(mid_frame, columns=cols, show="headings")
        self.tree_traj.heading("time", text="Timestamp")
        self.tree_traj.heading("verb", text="Action Verb")
        self.tree_traj.heading("target", text="Target Subject")
        self.tree_traj.heading("outcome", text="Outcome")
        self.tree_traj.heading("score", text="Sureness")
        self.tree_traj.heading("latency", text="Duration")

        self.tree_traj.column("time", width=140, anchor=tk.W)
        self.tree_traj.column("verb", width=120, anchor=tk.W)
        self.tree_traj.column("target", width=280, anchor=tk.W)
        self.tree_traj.column("outcome", width=100, anchor=tk.CENTER)
        self.tree_traj.column("score", width=80, anchor=tk.E)
        self.tree_traj.column("latency", width=80, anchor=tk.E)

        # Tag styles for outcomes
        self.tree_traj.tag_configure("success", foreground=OUTCOME_SUCCESS)
        self.tree_traj.tag_configure("halt", foreground=OUTCOME_HALT)
        self.tree_traj.tag_configure("defer", foreground=OUTCOME_DEFER)
        self.tree_traj.tag_configure("info", foreground=OUTCOME_INFO)

        scroll = ttk.Scrollbar(mid_frame, orient=tk.VERTICAL, command=self.tree_traj.yview)
        self.tree_traj.configure(yscroll=scroll.set)
        self.tree_traj.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)

        self.tree_traj.bind("<<TreeviewSelect>>", self._on_traj_select)

        # Bottom Drawer: Inspection Drawer
        self.frame_traj_detail = tk.Frame(
            parent, bg=BG_CARD, padx=8, pady=6, highlightthickness=1, highlightbackground=BG_INPUT
        )
        self.frame_traj_detail.pack(fill=tk.X, side=tk.BOTTOM, pady=(6, 0))

        self.lbl_traj_detail_title = tk.Label(
            self.frame_traj_detail,
            text="SELECTED TRAJECTORY EVENT",
            font=("Segoe UI", 8, "bold"),
            fg=ACCENT_BLUE,
            bg=BG_CARD,
            anchor=tk.W,
        )
        self.lbl_traj_detail_title.pack(anchor=tk.W)

        self.txt_traj_detail = tk.Label(
            self.frame_traj_detail,
            text="Select an event from the stream above to inspect detailed parameters and timing.",
            font=("Consolas", 8),
            fg=FG_SECONDARY,
            bg=BG_CARD,
            anchor=tk.W,
            justify=tk.LEFT,
            wraplength=950,
        )
        self.txt_traj_detail.pack(fill=tk.X, anchor=tk.W, pady=(2, 0))

    def _draw_traj_sparkline(self, recent: list[dict]) -> None:
        """Render recent execution latency and outcome sparkline bars."""
        if not hasattr(self, "canvas_traj_sparkline"):
            return
        c = self.canvas_traj_sparkline
        c.delete("all")
        w = max(c.winfo_width(), 600)
        h = max(c.winfo_height(), 36)

        if not recent:
            c.create_text(w // 2, h // 2, text="Awaiting execution stream...", fill=FG_SECONDARY, font=("Segoe UI", 8))
            # Intention: NO STEPS IS NOT A PERFECT SCORE (2026-09-20). The
            # label used to be left reading "100% SUCCESS RATE" because this
            # return came before it was updated.
            if hasattr(self, "lbl_traj_throughput"):
                self.lbl_traj_throughput.configure(
                    text="THROUGHPUT: no steps recorded · latency and success rate not measured",
                    fg=FG_SECONDARY)
            return

        total = len(recent)
        # Intention: only the steps that recorded a time are averaged
        # (2026-09-20: a step with none counted as 0.00 s and pulled the
        # average down as though it had been instant).
        latencies = [float(r["seconds"]) for r in recent if r.get("seconds") is not None]
        avg_lat = (sum(latencies) / len(latencies)) if latencies else None
        success_cnt = sum(1 for r in recent if str(r.get("outcome", "")).lower() in ("success", "pass", "ok", "true"))
        success_pct = (success_cnt / total * 100) if total > 0 else 0.0

        if hasattr(self, "lbl_traj_throughput"):
            col = ACCENT_GREEN if success_pct >= 90 else (ACCENT_YELLOW if success_pct >= 70 else ACCENT_RED)
            self.lbl_traj_throughput.configure(
                text=(f"THROUGHPUT: {total} steps recorded · LATENCY: "
                      + ("not recorded" if avg_lat is None else f"{avg_lat:.2f}s avg")
                      + f" · {success_pct:.0f}% SUCCESS RATE"),
                fg=col,
            )

        display_steps = recent[-60:]
        n = len(display_steps)
        bar_w = max(4.0, (w - 20) / max(n, 1))
        max_lat = max(latencies[-60:] + [1.0])

        c.create_line(10, h - 4, w - 10, h - 4, fill=BG_INPUT, width=1)

        for i, step in enumerate(display_steps):
            outcome = str(step.get("outcome", "")).lower()
            if outcome in ("success", "pass", "ok", "true"):
                color = OUTCOME_SUCCESS
            elif outcome in ("halt", "fail", "error", "exception"):
                color = OUTCOME_HALT
            elif outcome in ("defer", "retry", "warn"):
                color = OUTCOME_DEFER
            else:
                color = OUTCOME_INFO

            lat = float(step.get("seconds") or 0.0)
            bar_h = max(4.0, min(h - 8.0, (lat / max_lat) * (h - 8.0)))
            x0 = 10 + i * bar_w
            x1 = x0 + max(2.0, bar_w - 2.0)
            y0 = h - 4 - bar_h
            y1 = h - 4
            c.create_rectangle(x0, y0, x1, y1, fill=color, outline="")

    def _on_traj_select(self, event: Any = None) -> None:
        """Populate lower detail drawer on trajectory row click."""
        sel = self.tree_traj.selection()
        if not sel:
            return
        vals = self.tree_traj.item(sel[0], "values")
        if vals and len(vals) >= 6:
            ts, verb, target, outcome, score, latency = vals
            self.lbl_traj_detail_title.configure(text=f"TRAJECTORY EVENT: [{verb.upper()}] -> {outcome.upper()}")
            self.txt_traj_detail.configure(
                text=f"Timestamp: {ts} | Target: {target} | Sureness: {score} | Latency: {latency}"
            )

    def _build_models_tab(self, parent: tk.Widget) -> None:
        """Intention: build the Model Fleet tab — the model roster table, context bar and the lower details pane."""
        paned = ttk.PanedWindow(parent, orient=tk.VERTICAL)
        paned.pack(fill=tk.BOTH, expand=True)

        # Top Pane: Model Fleet Roster & Context Window HUD
        top_frame = tk.Frame(paned, bg=BG_CARD, padx=6, pady=4)
        paned.add(top_frame, weight=2)

        lbl_roster = tk.Label(top_frame, text="MODEL FLEET & HARDWARE CONTEXT ROSTER",
                              font=("Segoe UI", 9, "bold"), fg=FG_PRIMARY, bg=BG_CARD, anchor=tk.W)
        lbl_roster.pack(fill=tk.X, pady=(2, 2))

        self.canvas_model_context = tk.Canvas(
            top_frame, height=22, bg=BG_DARK, highlightthickness=1, highlightbackground=BG_INPUT
        )
        self.canvas_model_context.pack(fill=tk.X, pady=(0, 4))

        cols = ("name", "role", "provider", "context", "status")
        self.tree_models = ttk.Treeview(top_frame, columns=cols, show="headings", height=5)
        self.tree_models.heading("name", text="Model Name")
        self.tree_models.heading("role", text="Standing Role")
        self.tree_models.heading("provider", text="Provider")
        self.tree_models.heading("context", text="Context Window")
        self.tree_models.heading("status", text="Fleet State")

        self.tree_models.column("name", width=200, anchor=tk.W)
        self.tree_models.column("role", width=180, anchor=tk.W)
        self.tree_models.column("provider", width=120, anchor=tk.W)
        self.tree_models.column("context", width=100, anchor=tk.CENTER)
        self.tree_models.column("status", width=120, anchor=tk.CENTER)
        self.tree_models.pack(fill=tk.BOTH, expand=True)

        # Bottom Pane: Equalizer Dials & Competence Cards Notebook
        bottom_frame = tk.Frame(paned, bg=BG_CARD)
        paned.add(bottom_frame, weight=3)

        sub_nb = ttk.Notebook(bottom_frame)
        sub_nb.pack(fill=tk.BOTH, expand=True, pady=(6, 0))

        # Sub-tab A: Lens Web Equalizer Dials
        tab_lens = tk.Frame(sub_nb, bg=BG_CARD, padx=4, pady=4)
        sub_nb.add(tab_lens, text="🎚️ Lens Web Equalizer Dials")

        self.canvas_lens_eq = tk.Canvas(
            tab_lens, height=130, bg=BG_DARK, highlightthickness=1, highlightbackground=BG_INPUT
        )
        self.canvas_lens_eq.pack(side=tk.TOP, fill=tk.X, pady=(0, 4))

        # Intention: the lens was folded into the tag network (2026-09-18).
        # The table shows what each model's board has learned about the two
        # ways of reading the graph for context, and how many uses back it.
        lens_cols = ("model", "task", "near", "wide", "favoured", "trials")
        self.tree_lens = ttk.Treeview(tab_lens, columns=lens_cols, show="headings", height=5)
        self.tree_lens.heading("model", text="Model")
        self.tree_lens.heading("task", text="Task Kind")
        self.tree_lens.heading("near", text="Near (weight)")
        self.tree_lens.heading("wide", text="Wide (weight)")
        self.tree_lens.heading("favoured", text="Favoured")
        self.tree_lens.heading("trials", text="Uses")

        self.tree_lens.column("model", width=180, anchor=tk.W)
        self.tree_lens.column("task", width=90, anchor=tk.CENTER)
        self.tree_lens.column("near", width=110, anchor=tk.E)
        self.tree_lens.column("wide", width=110, anchor=tk.E)
        self.tree_lens.column("favoured", width=90, anchor=tk.CENTER)
        self.tree_lens.column("trials", width=70, anchor=tk.E)
        self.tree_lens.pack(fill=tk.BOTH, expand=True)

        # Sub-tab B: Model Competence & Diagnosis
        tab_comp = tk.Frame(sub_nb, bg=BG_CARD, padx=4, pady=4)
        sub_nb.add(tab_comp, text="🩺 Model Analysis & Competence")

        comp_cols = ("model", "trials", "success_rate", "syntax_rate", "gate_rate", "signature_flaws")
        self.tree_competence = ttk.Treeview(tab_comp, columns=comp_cols, show="headings", height=6)
        self.tree_competence.heading("model", text="Model")
        self.tree_competence.heading("trials", text="Observed Runs")
        self.tree_competence.heading("success_rate", text="Success Rate")
        self.tree_competence.heading("syntax_rate", text="Syntax Pass")
        self.tree_competence.heading("gate_rate", text="Gate Acceptance")
        self.tree_competence.heading("signature_flaws", text="Signature Flaws / Diagnosis")

        self.tree_competence.column("model", width=180, anchor=tk.W)
        self.tree_competence.column("trials", width=100, anchor=tk.CENTER)
        self.tree_competence.column("success_rate", width=95, anchor=tk.CENTER)
        self.tree_competence.column("syntax_rate", width=95, anchor=tk.CENTER)
        self.tree_competence.column("gate_rate", width=110, anchor=tk.CENTER)
        self.tree_competence.column("signature_flaws", width=260, anchor=tk.W)

        self.tree_competence.tag_configure("high_pass", foreground=ACCENT_GREEN)
        self.tree_competence.tag_configure("med_pass", foreground=ACCENT_YELLOW)
        self.tree_competence.tag_configure("low_pass", foreground=ACCENT_RED)
        self.tree_competence.pack(fill=tk.BOTH, expand=True)

    def _draw_model_context_bar(self, models: list[dict]) -> None:
        """Render proportional model context window capacity distribution."""
        if not hasattr(self, "canvas_model_context"):
            return
        c = self.canvas_model_context
        c.delete("all")
        w = max(c.winfo_width(), 600)
        h = max(c.winfo_height(), 22)

        if not models:
            c.create_text(w // 2, h // 2, text="Awaiting model context budget telemetries...", fill=FG_SECONDARY, font=("Segoe UI", 8))
            return

        # Intention: ONLY MODELS WITH A RECORDED BUDGET ARE DRAWN
        # (2026-09-20). A missing budget used to be counted as 4,096 and
        # the bar was drawn against that invented total.
        models = [m for m in models if int(m.get("context_budget", 0) or 0) > 0]
        total_ctx = sum(int(m.get("context_budget", 0) or 0) for m in models)
        if total_ctx <= 0:
            c.create_text(w // 2, h // 2, text="No model context budgets recorded",
                          fill=FG_SECONDARY, font=("Segoe UI", 8))
            return

        colors = [ACCENT_BLUE, EQ_LOGIC, ACCENT_YELLOW, ACCENT_GREEN, "#FB923C"]
        cur_x = 4.0
        avail_w = w - 8.0

        for i, m in enumerate(models):
            ctx = int(m.get("context_budget", 0) or 0)
            seg_w = max(12.0, (ctx / total_ctx) * avail_w)
            seg_col = colors[i % len(colors)]
            c.create_rectangle(cur_x, 3, cur_x + seg_w, h - 3, fill=seg_col, outline=BG_DARK)
            if seg_w > 65:
                name_short = m.get("name", "").split("/")[-1][:12]
                c.create_text(cur_x + seg_w / 2, h / 2, text=f"{name_short} ({ctx//1024}k)", fill=BG_DARK, font=("Segoe UI", 7, "bold"))
            cur_x += seg_w

    def _draw_lens_eq_canvas(self, lens_profs: list[dict]) -> None:
        """One bar per reading for the first board: its learned weight, 1..1000.

        Intention: the old picture drew the lens's fixed dials, which never
        moved. This draws the learned weights, which do. 500 is where every
        reading starts, so a bar past the middle has earned its place.
        """
        if not hasattr(self, "canvas_lens_eq"):
            return
        c = self.canvas_lens_eq
        c.delete("all")
        w = max(c.winfo_width(), 600)
        first = lens_profs[0] if lens_profs else {}
        readings = first.get("readings") or {"near": 500, "wide": 500}
        title = f"CONTEXT READINGS — {first.get('model', 'no model')} / {first.get('task_kind', '')}"
        c.create_text(12, 12, text=title, fill=FG_SECONDARY, font=("Segoe UI", 8, "bold"), anchor=tk.W)
        track_x0, track_x1 = 120, w - 90
        for idx, (name, colour) in enumerate((("near", EQ_STRUCTURAL), ("wide", EQ_LOGIC))):
            y = 40 + idx * 30
            weight = float(readings.get(name, 500))
            ratio = min(1.0, max(0.0, weight / 1000.0))
            c.create_text(12, y, text=f"{name.upper():6} {int(weight)}", fill=colour,
                          font=("Consolas", 8, "bold"), anchor=tk.W)
            c.create_rectangle(track_x0, y - 4, track_x1, y + 4, fill="#1E293B", outline=BG_INPUT)
            c.create_rectangle(track_x0, y - 4, track_x0 + ratio * (track_x1 - track_x0), y + 4,
                               fill=colour, outline="")
            mid = track_x0 + 0.5 * (track_x1 - track_x0)
            c.create_line(mid, y - 7, mid, y + 7, fill=FG_SECONDARY)

    def _build_queue_tab(self, parent: tk.Widget) -> None:
        # Top HUD: Backlog Progress & Health
        """Intention: build the Work Queue tab — pending/done/sunk counts, the backlog bar and the queue tables."""
        top_hud = tk.Frame(parent, bg=BG_CARD)
        top_hud.pack(side=tk.TOP, fill=tk.X, pady=(0, 6))

        self.lbl_queue_metrics = tk.Label(
            top_hud,
            text="WORK QUEUE: 0 Pending | 0 Done | 0 Sunk",
            font=("Segoe UI", 8, "bold"),
            fg=ACCENT_BLUE,
            bg=BG_CARD,
            anchor=tk.W,
        )
        self.lbl_queue_metrics.pack(fill=tk.X, pady=(0, 2))

        self.canvas_queue_backlog = tk.Canvas(
            top_hud, height=24, bg=BG_DARK, highlightthickness=1, highlightbackground=BG_INPUT
        )
        self.canvas_queue_backlog.pack(fill=tk.X)

        # Center: Treeview
        mid_frame = tk.Frame(parent, bg=BG_CARD)
        mid_frame.pack(fill=tk.BOTH, expand=True)

        cols = ("item", "kind", "target", "rank")
        self.tree_queue = ttk.Treeview(mid_frame, columns=cols, show="headings")
        self.tree_queue.heading("item", text="Item ID")
        self.tree_queue.heading("kind", text="Work Kind")
        self.tree_queue.heading("target", text="Target")
        self.tree_queue.heading("rank", text="Rank / Priority")

        self.tree_queue.column("item", width=180, anchor=tk.W)
        self.tree_queue.column("kind", width=120, anchor=tk.W)
        self.tree_queue.column("target", width=300, anchor=tk.W)
        self.tree_queue.column("rank", width=80, anchor=tk.E)

        self.tree_queue.tag_configure("p0", foreground=PRIORITY_P0)
        self.tree_queue.tag_configure("p1", foreground=PRIORITY_P1)
        self.tree_queue.tag_configure("p2", foreground=PRIORITY_P2)

        scr_queue = ttk.Scrollbar(mid_frame, orient=tk.VERTICAL, command=self.tree_queue.yview)
        self.tree_queue.configure(yscroll=scr_queue.set)
        self.tree_queue.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scr_queue.pack(side=tk.RIGHT, fill=tk.Y)

        self.tree_queue.bind("<<TreeviewSelect>>", self._on_queue_select)

        # Bottom Drawer: Item Inspector
        self.frame_queue_detail = tk.Frame(
            parent, bg=BG_CARD, padx=8, pady=6, highlightthickness=1, highlightbackground=BG_INPUT
        )
        self.frame_queue_detail.pack(fill=tk.X, side=tk.BOTTOM, pady=(6, 0))

        self.lbl_queue_detail_title = tk.Label(
            self.frame_queue_detail,
            text="SELECTED WORK ITEM",
            font=("Segoe UI", 8, "bold"),
            fg=ACCENT_BLUE,
            bg=BG_CARD,
            anchor=tk.W,
        )
        self.lbl_queue_detail_title.pack(anchor=tk.W)

        self.lbl_queue_detail_desc = tk.Label(
            self.frame_queue_detail,
            text="Select an item in the work queue above to view scheduling and target details.",
            font=("Consolas", 8),
            fg=FG_SECONDARY,
            bg=BG_CARD,
            anchor=tk.W,
            justify=tk.LEFT,
        )
        self.lbl_queue_detail_desc.pack(fill=tk.X, anchor=tk.W, pady=(2, 0))

    def _draw_queue_backlog_bar(self, ledger: dict) -> None:
        """Render stacked proportional backlog meter (Done vs Open vs Sunk)."""
        if not hasattr(self, "canvas_queue_backlog"):
            return
        c = self.canvas_queue_backlog
        c.delete("all")
        w = max(c.winfo_width(), 600)
        h = max(c.winfo_height(), 24)

        done = ledger.get("done", 0)
        open_cnt = ledger.get("open", 0)
        sunk = ledger.get("sunk", 0)
        total = done + open_cnt + sunk

        if hasattr(self, "lbl_queue_metrics"):
            self.lbl_queue_metrics.configure(
                text=f"WORK QUEUE: {open_cnt} Pending Tasks | {done} Completed | {sunk} Sunk / Retried"
            )

        if total <= 0:
            c.create_text(w // 2, h // 2, text="Work queue is clear · No pending tasks", fill=FG_SECONDARY, font=("Segoe UI", 8))
            return

        avail_w = w - 8.0
        done_w = (done / total) * avail_w
        open_w = (open_cnt / total) * avail_w
        sunk_w = (sunk / total) * avail_w

        cur_x = 4.0
        if done_w > 0:
            c.create_rectangle(cur_x, 3, cur_x + done_w, h - 3, fill=OUTCOME_SUCCESS, outline=BG_DARK)
            if done_w > 50:
                c.create_text(cur_x + done_w / 2, h / 2, text=f"Done {done}", fill=BG_DARK, font=("Segoe UI", 7, "bold"))
            cur_x += done_w

        if open_w > 0:
            c.create_rectangle(cur_x, 3, cur_x + open_w, h - 3, fill=ACCENT_BLUE, outline=BG_DARK)
            if open_w > 50:
                c.create_text(cur_x + open_w / 2, h / 2, text=f"Open {open_cnt}", fill=BG_DARK, font=("Segoe UI", 7, "bold"))
            cur_x += open_w

        if sunk_w > 0:
            c.create_rectangle(cur_x, 3, cur_x + sunk_w, h - 3, fill="#64748B", outline=BG_DARK)
            if sunk_w > 50:
                c.create_text(cur_x + sunk_w / 2, h / 2, text=f"Sunk {sunk}", fill=FG_PRIMARY, font=("Segoe UI", 7, "bold"))

    def _on_queue_select(self, event: Any = None) -> None:
        """Populate lower drawer on queue item selection."""
        sel = self.tree_queue.selection()
        if not sel:
            return
        vals = self.tree_queue.item(sel[0], "values")
        if vals and len(vals) >= 4:
            item_id, kind, target, rank = vals
            self.lbl_queue_detail_title.configure(text=f"WORK ITEM: {item_id} [{kind.upper()}]")
            self.lbl_queue_detail_desc.configure(
                text=f"Target: {target} | Scheduling Rank: {rank}"
            )

    def _build_projects_tab(self, parent: tk.Widget) -> None:
        # Top HUD: Code Mass Distribution
        """Intention: build the Projects tab — the project summary, code mass bar and the project tables."""
        top_hud = tk.Frame(parent, bg=BG_CARD)
        top_hud.pack(side=tk.TOP, fill=tk.X, pady=(0, 6))

        self.lbl_proj_summary = tk.Label(
            top_hud,
            text="PROJECT ECOSYSTEM: reading…",
            font=("Segoe UI", 8, "bold"),
            fg=ACCENT_BLUE,
            bg=BG_CARD,
            anchor=tk.W,
        )
        self.lbl_proj_summary.pack(fill=tk.X, pady=(0, 2))

        self.canvas_proj_mass = tk.Canvas(
            top_hud, height=24, bg=BG_DARK, highlightthickness=1, highlightbackground=BG_INPUT
        )
        self.canvas_proj_mass.pack(fill=tk.X)

        # Center: Split pane (Projects List Left, Detail / Focus Card Right)
        paned = ttk.PanedWindow(parent, orient=tk.HORIZONTAL)
        paned.pack(fill=tk.BOTH, expand=True)

        left_frame = tk.Frame(paned, bg=BG_CARD)
        paned.add(left_frame, weight=3)

        cols = ("name", "title", "files", "path")
        self.tree_proj = ttk.Treeview(left_frame, columns=cols, show="headings")
        self.tree_proj.heading("name", text="Project ID")
        self.tree_proj.heading("title", text="Designation")
        self.tree_proj.heading("files", text="Python Files")
        self.tree_proj.heading("path", text="Working Directory")

        self.tree_proj.column("name", width=140, anchor=tk.W)
        self.tree_proj.column("title", width=200, anchor=tk.W)
        self.tree_proj.column("files", width=90, anchor=tk.CENTER)
        self.tree_proj.column("path", width=300, anchor=tk.W)

        scr_proj = ttk.Scrollbar(left_frame, orient=tk.VERTICAL, command=self.tree_proj.yview)
        self.tree_proj.configure(yscroll=scr_proj.set)
        self.tree_proj.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scr_proj.pack(side=tk.RIGHT, fill=tk.Y)

        self.tree_proj.bind("<<TreeviewSelect>>", self._on_proj_select)

        # Right Frame: Project Card Inspector & Quick Focus
        self.frame_proj_card = tk.Frame(paned, bg=BG_CARD, padx=10, pady=8)
        paned.add(self.frame_proj_card, weight=2)

        lbl_card_head = tk.Label(
            self.frame_proj_card,
            text="🎯 SUBSYSTEM FOCUS INSPECTOR",
            font=("Segoe UI", 8, "bold"),
            fg=ACCENT_BLUE,
            bg=BG_CARD,
            anchor=tk.W,
        )
        lbl_card_head.pack(fill=tk.X, pady=(0, 4))

        self.lbl_proj_card_name = tk.Label(
            self.frame_proj_card,
            text="Select a project",
            font=("Segoe UI", 11, "bold"),
            fg=FG_PRIMARY,
            bg=BG_CARD,
            anchor=tk.W,
        )
        self.lbl_proj_card_name.pack(fill=tk.X, pady=(2, 2))

        self.lbl_proj_card_title = tk.Label(
            self.frame_proj_card,
            text="Designation: —",
            font=("Segoe UI", 9),
            fg=ACCENT_YELLOW,
            bg=BG_CARD,
            anchor=tk.W,
        )
        self.lbl_proj_card_title.pack(fill=tk.X, pady=(1, 2))

        self.lbl_proj_card_files = tk.Label(
            self.frame_proj_card,
            text="Code Mass: — files",
            font=("Segoe UI", 9),
            fg=FG_SECONDARY,
            bg=BG_CARD,
            anchor=tk.W,
        )
        self.lbl_proj_card_files.pack(fill=tk.X, pady=(1, 2))

        self.lbl_proj_card_path = tk.Label(
            self.frame_proj_card,
            text="Path: —",
            font=("Consolas", 8),
            fg=FG_SECONDARY,
            bg=BG_CARD,
            anchor=tk.W,
            justify=tk.LEFT,
            wraplength=280,
        )
        self.lbl_proj_card_path.pack(fill=tk.X, pady=(1, 10))

        self.btn_proj_focus_map = tk.Button(
            self.frame_proj_card,
            text="🎯 Focus in System Map",
            font=("Segoe UI", 8, "bold"),
            bg=BG_INPUT,
            fg=ACCENT_BLUE,
            activebackground=ACCENT_BLUE,
            activeforeground=BG_DARK,
            padx=10,
            pady=4,
            relief=tk.FLAT,
            cursor="hand2",
            command=self._on_proj_focus_map_clicked,
        )
        self.btn_proj_focus_map.pack(anchor=tk.W)
        self._selected_proj_name: str | None = None

    def _draw_proj_mass_bar(self, projects: list[dict]) -> None:
        """Render proportional distribution bar of codebase mass by Python file count."""
        if not hasattr(self, "canvas_proj_mass"):
            return
        c = self.canvas_proj_mass
        c.delete("all")
        w = max(c.winfo_width(), 600)
        h = max(c.winfo_height(), 24)

        if not projects:
            c.create_text(w // 2, h // 2, text="Discovering project repositories...", fill=FG_SECONDARY, font=("Segoe UI", 8))
            # Intention: the same fix as the trajectory HUD — an empty list
            # left "14 PROJECTS" on the label (2026-09-20).
            if hasattr(self, "lbl_proj_summary"):
                self.lbl_proj_summary.configure(text="PROJECT ECOSYSTEM: none found")
            return

        total_files = sum(int(p.get("python_files", 0)) for p in projects)
        if hasattr(self, "lbl_proj_summary"):
            self.lbl_proj_summary.configure(
                text=f"PROJECT ECOSYSTEM: {len(projects)} SUBSYSTEMS · {total_files} TOTAL PYTHON SOURCE FILES"
            )

        if total_files <= 0:
            total_files = len(projects)

        palette = [
            ACCENT_BLUE, "#34D399", "#C084FC", "#FBBF24", "#F472B6",
            "#2DD4BF", "#FB923C", "#818CF8", "#38BDF8", "#4ADE80",
            "#FACC15", "#A78BFA", "#E11D48", "#60A5FA"
        ]

        avail_w = w - 8.0
        cur_x = 4.0
        for i, p in enumerate(projects):
            cnt = int(p.get("python_files", 1))
            seg_w = max(6.0, (cnt / total_files) * avail_w)
            seg_col = palette[i % len(palette)]
            c.create_rectangle(cur_x, 3, cur_x + seg_w, h - 3, fill=seg_col, outline=BG_DARK)
            if seg_w > 55:
                pname = p.get("name", "")[:8]
                c.create_text(cur_x + seg_w / 2, h / 2, text=f"{pname} ({cnt})", fill=BG_DARK, font=("Segoe UI", 7, "bold"))
            cur_x += seg_w

    def _on_proj_select(self, event: Any = None) -> None:
        """Populate project inspector card when row clicked."""
        sel = self.tree_proj.selection()
        if not sel:
            return
        vals = self.tree_proj.item(sel[0], "values")
        if vals and len(vals) >= 4:
            pname, title, files, ppath = vals
            self._selected_proj_name = pname
            self.lbl_proj_card_name.configure(text=pname.upper())
            self.lbl_proj_card_title.configure(text=f"Designation: {title}")
            self.lbl_proj_card_files.configure(text=f"Code Mass: {files} Python source files")
            self.lbl_proj_card_path.configure(text=f"Path: {ppath}")

    def _on_proj_focus_map_clicked(self) -> None:
        """Focus selected project in RAPTOR System Map."""
        if self._selected_proj_name:
            self._focus_project_in_map(self._selected_proj_name)

    def _focus_project_in_map(self, proj_name: str) -> None:
        """Switch to System Map tab and focus on the selected project subsystem."""
        if hasattr(self, "notebook") and hasattr(self, "tab_overview"):
            self.notebook.select(self.tab_overview)
        if hasattr(self, "raptor_workspace") and self.raptor_workspace:
            self._switch_flowchart_mode("subsystems")
            target_node = None
            if self.raptor_workspace.renderer and self.raptor_workspace.renderer.graph:
                for nid in self.raptor_workspace.renderer.graph.nodes.keys():
                    if proj_name.lower() in nid.lower():
                        target_node = nid
                        break
            if not target_node:
                target_node = "sys_projects" if "sys_projects" in getattr(self.raptor_workspace.renderer.graph, "nodes", {}) else "stage_projects"
            self.zoom_to_flowchart_node(target_node)

    def _build_kg_tab(self, parent: tk.Widget) -> None:
        """Construct the interactive Deep Knowledge Graph visualizer, growth directory, and multi-web explorer."""
        paned = ttk.PanedWindow(parent, orient=tk.HORIZONTAL)
        paned.pack(fill=tk.BOTH, expand=True)

        # ----------------- Pane 1: Left Overarching Webs & Growth Directory -----------------
        dir_frame = tk.Frame(paned, bg=BG_CARD, padx=6, pady=6)
        paned.add(dir_frame, weight=2)

        lbl_dir_title = tk.Label(
            dir_frame, text="OVERARCHING WEBS & GROWTH",
            font=("Segoe UI", 8, "bold"), fg=ACCENT_BLUE, bg=BG_CARD, anchor=tk.W
        )
        lbl_dir_title.pack(fill=tk.X, pady=(2, 4))

        cols_dir = ("facts", "rate")
        self.tree_kg_webs_dir = ttk.Treeview(dir_frame, columns=cols_dir, show="tree headings", height=9)
        self.tree_kg_webs_dir.heading("#0", text="Web System")
        self.tree_kg_webs_dir.heading("facts", text="Volume")
        self.tree_kg_webs_dir.heading("rate", text="Velocity")
        self.tree_kg_webs_dir.column("#0", width=130, anchor=tk.W)
        self.tree_kg_webs_dir.column("facts", width=95, anchor=tk.E)
        self.tree_kg_webs_dir.column("rate", width=75, anchor=tk.CENTER)
        self.tree_kg_webs_dir.pack(fill=tk.BOTH, expand=True)
        self.tree_kg_webs_dir.bind("<<TreeviewSelect>>", self._on_web_dir_select)

        # High-Impact Anchors Sub-Directory
        lbl_anc_title = tk.Label(
            dir_frame, text="⭐ ANCHORS (first held)",
            font=("Segoe UI", 8, "bold"), fg=ACCENT_YELLOW, bg=BG_CARD, anchor=tk.W
        )
        lbl_anc_title.pack(fill=tk.X, pady=(8, 4))

        cols_anc = ("web",)
        self.tree_kg_anchors = ttk.Treeview(dir_frame, columns=cols_anc, show="tree headings", height=7)
        self.tree_kg_anchors.heading("#0", text="Anchor Concept")
        self.tree_kg_anchors.heading("web", text="Domain")
        self.tree_kg_anchors.column("#0", width=160, anchor=tk.W)
        self.tree_kg_anchors.column("web", width=80, anchor=tk.CENTER)
        self.tree_kg_anchors.pack(fill=tk.BOTH, expand=True)
        self.tree_kg_anchors.bind("<<TreeviewSelect>>", self._on_anchor_dir_select)

        # ----------------- Pane 2: Center Canvas & Layer Controls -----------------
        center_frame = tk.Frame(paned, bg=BG_DARK)
        paned.add(center_frame, weight=5)

        # Top Knowledge Growth Telemetry Pulse & Layer Bar
        telemetry_bar = tk.Frame(center_frame, bg=BG_CARD, padx=8, pady=4)
        telemetry_bar.pack(fill=tk.X, side=tk.TOP)

        self.lbl_kg_growth_badge = tk.Label(
            telemetry_bar,
            text="⚡ KNOWLEDGE: reading…",
            font=("Segoe UI", 8, "bold"),
            fg=ACCENT_GREEN,
            bg=BG_CARD,
        )
        self.lbl_kg_growth_badge.pack(side=tk.LEFT, padx=(2, 8))

        # Complexity Zoom Layer Toggle Buttons
        layer_btn_frame = tk.Frame(telemetry_bar, bg=BG_CARD)
        layer_btn_frame.pack(side=tk.RIGHT)

        self.btn_kg_layer_1 = tk.Button(
            layer_btn_frame, text="🌐 Macro Webs (L1)", font=("Segoe UI", 8, "bold"),
            bg=BG_INPUT, fg=ACCENT_BLUE, activebackground=ACCENT_BLUE, activeforeground=BG_DARK,
            padx=6, pady=1, relief=tk.FLAT, cursor="hand2", command=lambda: self._set_kg_layer(1)
        )
        self.btn_kg_layer_1.pack(side=tk.LEFT, padx=2)

        self.btn_kg_layer_2 = tk.Button(
            layer_btn_frame, text="🕸️ Web Spine (L2)", font=("Segoe UI", 8, "bold"),
            bg=BG_INPUT, fg=ACCENT_YELLOW, activebackground=ACCENT_YELLOW, activeforeground=BG_DARK,
            padx=6, pady=1, relief=tk.FLAT, cursor="hand2", command=lambda: self._set_kg_layer(2)
        )
        self.btn_kg_layer_2.pack(side=tk.LEFT, padx=2)

        self.btn_kg_layer_3 = tk.Button(
            layer_btn_frame, text="🎯 Fact Ego (L3)", font=("Segoe UI", 8, "bold"),
            bg=BG_INPUT, fg=FG_PRIMARY, activebackground=ACCENT_GREEN, activeforeground=BG_DARK,
            padx=6, pady=1, relief=tk.FLAT, cursor="hand2", command=lambda: self._set_kg_layer(3)
        )
        self.btn_kg_layer_3.pack(side=tk.LEFT, padx=2)

        # Toolbar at top of canvas
        tb_frame = tk.Frame(center_frame, bg=BG_CARD, padx=8, pady=4)
        tb_frame.pack(fill=tk.X, side=tk.TOP)

        lbl_domain = tk.Label(tb_frame, text="Domain:", font=("Segoe UI", 8, "bold"),
                              fg=FG_PRIMARY, bg=BG_CARD)
        lbl_domain.pack(side=tk.LEFT, padx=(2, 4))

        self.cmb_kg_domain = ttk.Combobox(
            tb_frame,
            values=[
                "🏛️ All Domains & Unified Topology",
                "💡 Concepts, Alternatives & Definitions",
                "🏗️ System Architecture & Dependencies",
                "🔬 Research Findings & Inquiries",
                "📖 Cookbook & Proven Code Idioms",
                "🌐 Overgraph & Distilled Tagnet",
                "🎓 Skills & Model Mastery",
                "⚖️ Logic Web & Flow Relations",
                "🎮 Games & Proving Grounds",
                "🕸️ Web Formers & Lenses",
                "🧠 Model Analysis & Evaluations",
                "⚠️ Problems & Defect Hierarchy",
                "🎯 Focused Subgraph (Neighborhood)",
            ],
            state="readonly",
            width=24,
            font=("Segoe UI", 8),
        )
        self.cmb_kg_domain.set("🏛️ All Domains & Unified Topology")
        self.cmb_kg_domain.bind("<<ComboboxSelected>>", self._on_kg_domain_changed)
        self.cmb_kg_domain.pack(side=tk.LEFT, padx=(0, 4))

        # Breadcrumbs navigation buttons
        self.btn_kg_back = tk.Button(
            tb_frame, text="◀ Back", font=("Segoe UI", 8, "bold"),
            bg=BG_INPUT, fg=FG_PRIMARY, activebackground=ACCENT_BLUE, activeforeground=BG_DARK,
            padx=4, pady=1, relief=tk.FLAT, cursor="hand2", command=self._on_kg_back
        )
        self.btn_kg_back.pack(side=tk.LEFT, padx=1)

        self.btn_kg_forward = tk.Button(
            tb_frame, text="Forward ▶", font=("Segoe UI", 8, "bold"),
            bg=BG_INPUT, fg=FG_PRIMARY, activebackground=ACCENT_BLUE, activeforeground=BG_DARK,
            padx=4, pady=1, relief=tk.FLAT, cursor="hand2", command=self._on_kg_forward
        )
        self.btn_kg_forward.pack(side=tk.LEFT, padx=1)

        self.btn_kg_full_domain = tk.Button(
            tb_frame, text="🌐 Full", font=("Segoe UI", 8, "bold"),
            bg=BG_INPUT, fg=FG_PRIMARY, activebackground=ACCENT_BLUE, activeforeground=BG_DARK,
            padx=4, pady=1, relief=tk.FLAT, cursor="hand2", command=self._on_kg_full_domain
        )
        self.btn_kg_full_domain.pack(side=tk.LEFT, padx=1)

        # Interactive Zoom & Physics Layout Controls
        self.btn_kg_zoom_in = tk.Button(
            tb_frame, text="🔍+", font=("Segoe UI", 8, "bold"),
            bg=BG_INPUT, fg=FG_PRIMARY, activebackground=ACCENT_BLUE, activeforeground=BG_DARK,
            padx=4, pady=1, relief=tk.FLAT, cursor="hand2", command=self._on_kg_zoom_in
        )
        self.btn_kg_zoom_in.pack(side=tk.LEFT, padx=1)

        self.btn_kg_zoom_out = tk.Button(
            tb_frame, text="🔍-", font=("Segoe UI", 8, "bold"),
            bg=BG_INPUT, fg=FG_PRIMARY, activebackground=ACCENT_BLUE, activeforeground=BG_DARK,
            padx=4, pady=1, relief=tk.FLAT, cursor="hand2", command=self._on_kg_zoom_out
        )
        self.btn_kg_zoom_out.pack(side=tk.LEFT, padx=1)

        self.btn_kg_fit = tk.Button(
            tb_frame, text="⛶ Fit", font=("Segoe UI", 8, "bold"),
            bg=BG_INPUT, fg=FG_PRIMARY, activebackground=ACCENT_BLUE, activeforeground=BG_DARK,
            padx=4, pady=1, relief=tk.FLAT, cursor="hand2", command=self._fit_kg_view
        )
        self.btn_kg_fit.pack(side=tk.LEFT, padx=1)

        self.btn_kg_relax = tk.Button(
            tb_frame, text="⚡ Relax", font=("Segoe UI", 8, "bold"),
            bg=BG_INPUT, fg=ACCENT_YELLOW, activebackground=ACCENT_YELLOW, activeforeground=BG_DARK,
            padx=4, pady=1, relief=tk.FLAT, cursor="hand2", command=lambda: self._relax_kg_layout(iterations=40)
        )
        self.btn_kg_relax.pack(side=tk.LEFT, padx=1)

        self.btn_kg_reset = tk.Button(
            tb_frame, text="↺ Reset", font=("Segoe UI", 8, "bold"),
            bg=BG_INPUT, fg=FG_PRIMARY, activebackground=ACCENT_BLUE, activeforeground=BG_DARK,
            padx=4, pady=1, relief=tk.FLAT, cursor="hand2", command=self._reset_kg_layout
        )
        self.btn_kg_reset.pack(side=tk.RIGHT, padx=2)

        lbl_search = tk.Label(tb_frame, text="Search:", font=("Segoe UI", 8, "bold"),
                              fg=FG_PRIMARY, bg=BG_CARD)
        lbl_search.pack(side=tk.RIGHT, padx=(4, 2))

        self.var_kg_search = tk.StringVar()
        self.var_kg_search.trace_add("write", self._on_kg_search_changed)
        self.ent_kg_search = tk.Entry(
            tb_frame,
            textvariable=self.var_kg_search,
            font=("Segoe UI", 8),
            bg=BG_INPUT,
            fg=FG_PRIMARY,
            insertbackground=FG_PRIMARY,
            relief=tk.FLAT,
            width=10,
        )
        self.ent_kg_search.pack(side=tk.RIGHT, padx=(0, 2))

        # Graph Canvas
        self.kg_canvas = tk.Canvas(center_frame, bg=BG_DARK, highlightthickness=0)
        self.kg_canvas.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        # Canvas Status / Tip Footer
        self.lbl_kg_canvas_status = tk.Label(
            center_frame,
            text="Scroll wheel: Zoom · Drag background: Pan · Hover: Spotlight · Click web card: Drill to Web Spine · Double-click: Ego-Graph",
            font=("Segoe UI", 8),
            fg=FG_SECONDARY,
            bg=BG_DARK,
            anchor=tk.W,
            padx=8,
            pady=3,
        )
        self.lbl_kg_canvas_status.pack(fill=tk.X, side=tk.BOTTOM)

        # Interactive Canvas Event Bindings
        self.kg_canvas.bind("<Button-1>", self._on_canvas_click)
        self.kg_canvas.bind("<Double-Button-1>", self._on_canvas_double_click)
        self.kg_canvas.bind("<B1-Motion>", self._on_canvas_drag)
        self.kg_canvas.bind("<ButtonRelease-1>", self._on_canvas_release)
        self.kg_canvas.bind("<Button-2>", self._on_canvas_pan_start)
        self.kg_canvas.bind("<B2-Motion>", self._on_canvas_drag)
        self.kg_canvas.bind("<Button-3>", self._on_canvas_pan_start)
        self.kg_canvas.bind("<B3-Motion>", self._on_canvas_drag)
        self.kg_canvas.bind("<MouseWheel>", self._on_canvas_zoom)
        self.kg_canvas.bind("<Button-4>", self._on_canvas_zoom)
        self.kg_canvas.bind("<Button-5>", self._on_canvas_zoom)
        self.kg_canvas.bind("<Motion>", self._on_canvas_motion)
        self.kg_canvas.bind("<Leave>", self._on_canvas_leave)
        self.kg_canvas.bind("<Configure>", lambda event: self._redraw_kg_canvas())

        # ----------------- Pane 3: Right Stats, 360° Inspector & Browsers -----------------
        right_frame = tk.Frame(paned, bg=BG_CARD, padx=8, pady=6)
        paned.add(right_frame, weight=3)

        # Stat Summary Bar
        stat_bar = tk.Frame(right_frame, bg=BG_CARD, pady=2)
        stat_bar.pack(fill=tk.X, side=tk.TOP)

        self.lbl_kg_total_facts = tk.Label(
            stat_bar,
            text="Live Facts: 0",
            font=("Segoe UI", 11, "bold"),
            fg=ACCENT_GREEN,
            bg=BG_CARD,
        )
        self.lbl_kg_total_facts.pack(anchor=tk.W)

        self.lbl_kg_concept_count = tk.Label(
            stat_bar,
            text="reading…",
            font=("Segoe UI", 8),
            fg=FG_SECONDARY,
            bg=BG_CARD,
        )
        self.lbl_kg_concept_count.pack(anchor=tk.W, pady=(1, 4))

        # 360° Entity Inspector Card Frame
        inspect_frame = tk.LabelFrame(
            right_frame,
            text=" 360° ENTITY INSPECTOR ",
            font=("Segoe UI", 9, "bold"),
            fg=ACCENT_BLUE,
            bg=BG_CARD,
            padx=8,
            pady=6,
        )
        inspect_frame.pack(fill=tk.X, side=tk.TOP, pady=(0, 6))

        top_inspect_row = tk.Frame(inspect_frame, bg=BG_CARD)
        top_inspect_row.pack(fill=tk.X)

        self.kg_inspect_title = tk.Label(
            top_inspect_row,
            text="Select an entity to inspect",
            font=("Segoe UI", 11, "bold"),
            fg=FG_PRIMARY,
            bg=BG_CARD,
        )
        self.kg_inspect_title.pack(side=tk.LEFT, anchor=tk.W)

        self.kg_inspect_domain = tk.Label(
            top_inspect_row,
            text="",
            font=("Segoe UI", 8, "bold"),
            fg=ACCENT_YELLOW,
            bg=BG_CARD,
        )
        self.kg_inspect_domain.pack(side=tk.RIGHT, padx=(4, 0))

        self.kg_inspect_kind = tk.Label(
            top_inspect_row,
            text="",
            font=("Segoe UI", 8, "bold"),
            fg=ACCENT_BLUE,
            bg=BG_CARD,
        )
        self.kg_inspect_kind.pack(side=tk.RIGHT)

        self.kg_inspect_id = tk.Label(
            inspect_frame,
            text="Click a node on the canvas or select a row in any table below",
            font=("Consolas", 8),
            fg=FG_SECONDARY,
            bg=BG_CARD,
            anchor=tk.W,
        )
        self.kg_inspect_id.pack(fill=tk.X, pady=(2, 2))

        # Confidence Bar Row
        self.conf_frame = tk.Frame(inspect_frame, bg=BG_CARD)
        self.conf_frame.pack(fill=tk.X, pady=(2, 4))

        lbl_c = tk.Label(self.conf_frame, text="Sureness / Confidence:", font=("Segoe UI", 8),
                         fg=FG_SECONDARY, bg=BG_CARD)
        lbl_c.pack(side=tk.LEFT)

        self.kg_inspect_conf_bar = ttk.Progressbar(self.conf_frame, length=120, mode="determinate")
        self.kg_inspect_conf_bar.pack(side=tk.LEFT, padx=6)

        self.kg_inspect_conf_lbl = tk.Label(self.conf_frame, text="—", font=("Segoe UI", 8, "bold"),
                                            fg=ACCENT_GREEN, bg=BG_CARD)
        self.kg_inspect_conf_lbl.pack(side=tk.LEFT)

        self.kg_inspect_def = tk.Label(
            inspect_frame,
            text="Full knowledge graph facts, deep relations, and lineage are inspected here.",
            font=("Segoe UI", 9),
            fg=FG_PRIMARY,
            bg=BG_CARD,
            justify=tk.LEFT,
            wraplength=340,
            anchor=tk.W,
        )
        self.kg_inspect_def.pack(fill=tk.X, pady=(1, 3))

        self.kg_inspect_details = tk.Label(
            inspect_frame,
            text="",
            font=("Segoe UI", 8, "italic"),
            fg=FG_SECONDARY,
            bg=BG_CARD,
            justify=tk.LEFT,
            wraplength=340,
            anchor=tk.W,
        )
        self.kg_inspect_details.pack(fill=tk.X, pady=(1, 4))

        # Inspector Action Buttons Row
        inspect_btn_row = tk.Frame(inspect_frame, bg=BG_CARD)
        inspect_btn_row.pack(fill=tk.X, pady=(2, 4))

        self.btn_kg_focus_subgraph = tk.Button(
            inspect_btn_row,
            text="🎯 Focus Subgraph",
            font=("Segoe UI", 8, "bold"),
            bg=BG_INPUT,
            fg=ACCENT_BLUE,
            activebackground=ACCENT_BLUE,
            activeforeground=BG_DARK,
            padx=8,
            pady=2,
            relief=tk.FLAT,
            cursor="hand2",
            command=lambda: self._focus_subgraph(self._kg_selected_node),
        )
        self.btn_kg_focus_subgraph.pack(side=tk.LEFT, padx=(0, 4))

        self.btn_kg_toggle_history = tk.Button(
            inspect_btn_row,
            text="📜 Temporal History",
            font=("Segoe UI", 8, "bold"),
            bg=BG_INPUT,
            fg=FG_PRIMARY,
            activebackground=ACCENT_GREEN,
            activeforeground=BG_DARK,
            padx=8,
            pady=2,
            relief=tk.FLAT,
            cursor="hand2",
            command=self._toggle_temporal_history,
        )
        self.btn_kg_toggle_history.pack(side=tk.LEFT)

        # Connected Relations Tree (Inbound & Outbound)
        lbl_conn = tk.Label(
            inspect_frame,
            text="CONNECTED RELATIONS (Inbound & Outbound):",
            font=("Segoe UI", 8, "bold"),
            fg=FG_SECONDARY,
            bg=BG_CARD,
            anchor=tk.W,
        )
        lbl_conn.pack(fill=tk.X, pady=(4, 1))

        conn_frame = tk.Frame(inspect_frame, bg=BG_CARD)
        conn_frame.pack(fill=tk.X)

        cols_conn = ("dir", "rel", "target")
        self.tree_kg_inspect_connections = ttk.Treeview(conn_frame, columns=cols_conn, show="headings", height=3)
        self.tree_kg_inspect_connections.heading("dir", text="Dir")
        self.tree_kg_inspect_connections.heading("rel", text="Relation")
        self.tree_kg_inspect_connections.heading("target", text="Connected Subject")

        self.tree_kg_inspect_connections.column("dir", width=36, anchor=tk.CENTER)
        self.tree_kg_inspect_connections.column("rel", width=85, anchor=tk.W)
        self.tree_kg_inspect_connections.column("target", width=210, anchor=tk.W)

        scroll_conn = ttk.Scrollbar(conn_frame, orient=tk.VERTICAL, command=self.tree_kg_inspect_connections.yview)
        self.tree_kg_inspect_connections.configure(yscroll=scroll_conn.set)
        self.tree_kg_inspect_connections.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll_conn.pack(side=tk.RIGHT, fill=tk.Y)

        self.tree_kg_inspect_connections.bind("<<TreeviewSelect>>", self._on_connections_select)

        # Temporal Audit Trail Frame (Toggled)
        self.frame_kg_history = tk.Frame(inspect_frame, bg=BG_CARD)
        lbl_hist = tk.Label(
            self.frame_kg_history,
            text="TEMPORAL ASSERTION AUDIT TRAIL:",
            font=("Segoe UI", 8, "bold"),
            fg=ACCENT_YELLOW,
            bg=BG_CARD,
            anchor=tk.W,
        )
        lbl_hist.pack(fill=tk.X, pady=(3, 1))

        cols_h = ("id", "rel", "attr", "val", "valid_from")
        self.tree_kg_inspect_history = ttk.Treeview(self.frame_kg_history, columns=cols_h, show="headings", height=3)
        self.tree_kg_inspect_history.heading("id", text="Seq")
        self.tree_kg_inspect_history.heading("rel", text="Rel")
        self.tree_kg_inspect_history.heading("attr", text="Attr")
        self.tree_kg_inspect_history.heading("val", text="Claim Value")
        self.tree_kg_inspect_history.heading("valid_from", text="Valid From")

        self.tree_kg_inspect_history.column("id", width=40, anchor=tk.E)
        self.tree_kg_inspect_history.column("rel", width=60, anchor=tk.W)
        self.tree_kg_inspect_history.column("attr", width=60, anchor=tk.W)
        self.tree_kg_inspect_history.column("val", width=110, anchor=tk.W)
        self.tree_kg_inspect_history.column("valid_from", width=80, anchor=tk.W)

        self.tree_kg_inspect_history.pack(fill=tk.BOTH, expand=True)

        # Bottom Sub-Notebook: 6 Deep Browsers
        sub_notebook = ttk.Notebook(right_frame)
        sub_notebook.pack(fill=tk.BOTH, expand=True, pady=(4, 0))

        # Tab 1: Concepts & Alternatives
        tab_c = tk.Frame(sub_notebook, bg=BG_CARD, padx=2, pady=2)
        sub_notebook.add(tab_c, text="Concepts")
        cols_c = ("name", "kind", "alt_to", "conf")
        self.tree_kg_concepts = ttk.Treeview(tab_c, columns=cols_c, show="headings")
        self.tree_kg_concepts.heading("name", text="Concept")
        self.tree_kg_concepts.heading("kind", text="Kind")
        self.tree_kg_concepts.heading("alt_to", text="Alternative To")
        self.tree_kg_concepts.heading("conf", text="Sureness")
        self.tree_kg_concepts.column("name", width=120, anchor=tk.W)
        self.tree_kg_concepts.column("kind", width=75, anchor=tk.CENTER)
        self.tree_kg_concepts.column("alt_to", width=110, anchor=tk.W)
        self.tree_kg_concepts.column("conf", width=60, anchor=tk.E)
        scr_c = ttk.Scrollbar(tab_c, orient=tk.VERTICAL, command=self.tree_kg_concepts.yview)
        self.tree_kg_concepts.configure(yscroll=scr_c.set)
        self.tree_kg_concepts.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scr_c.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree_kg_concepts.bind("<<TreeviewSelect>>", lambda e: self._on_tree_select(self.tree_kg_concepts, e))

        # Tab 2: Architecture & Dependencies
        tab_arch = tk.Frame(sub_notebook, bg=BG_CARD, padx=2, pady=2)
        sub_notebook.add(tab_arch, text="Architecture")
        cols_a = ("area", "project", "deps")
        self.tree_kg_architecture = ttk.Treeview(tab_arch, columns=cols_a, show="headings")
        self.tree_kg_architecture.heading("area", text="Project Area")
        self.tree_kg_architecture.heading("project", text="Project")
        self.tree_kg_architecture.heading("deps", text="Prerequisite (depends_on)")
        self.tree_kg_architecture.column("area", width=130, anchor=tk.W)
        self.tree_kg_architecture.column("project", width=90, anchor=tk.W)
        self.tree_kg_architecture.column("deps", width=140, anchor=tk.W)
        scr_a = ttk.Scrollbar(tab_arch, orient=tk.VERTICAL, command=self.tree_kg_architecture.yview)
        self.tree_kg_architecture.configure(yscroll=scr_a.set)
        self.tree_kg_architecture.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scr_a.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree_kg_architecture.bind("<<TreeviewSelect>>", lambda e: self._on_tree_select(self.tree_kg_architecture, e))

        # Tab 3: Research Findings
        tab_f = tk.Frame(sub_notebook, bg=BG_CARD, padx=2, pady=2)
        sub_notebook.add(tab_f, text="Research")
        cols_f = ("question", "conf", "found_at")
        self.tree_kg_findings = ttk.Treeview(tab_f, columns=cols_f, show="headings")
        self.tree_kg_findings.heading("question", text="Inquiry / Finding")
        self.tree_kg_findings.heading("conf", text="Sureness")
        self.tree_kg_findings.heading("found_at", text="Found At")
        self.tree_kg_findings.column("question", width=210, anchor=tk.W)
        self.tree_kg_findings.column("conf", width=60, anchor=tk.E)
        self.tree_kg_findings.column("found_at", width=95, anchor=tk.W)
        scr_f = ttk.Scrollbar(tab_f, orient=tk.VERTICAL, command=self.tree_kg_findings.yview)
        self.tree_kg_findings.configure(yscroll=scr_f.set)
        self.tree_kg_findings.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scr_f.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree_kg_findings.bind("<<TreeviewSelect>>", lambda e: self._on_tree_select(self.tree_kg_findings, e))

        # Tab 4: Cookbook Recipes
        tab_rc = tk.Frame(sub_notebook, bg=BG_CARD, padx=2, pady=2)
        sub_notebook.add(tab_rc, text="Cookbook")
        cols_rc = ("name", "from_file", "served")
        self.tree_kg_recipes = ttk.Treeview(tab_rc, columns=cols_rc, show="headings")
        self.tree_kg_recipes.heading("name", text="Idiom Snippet")
        self.tree_kg_recipes.heading("from_file", text="Origin Module")
        self.tree_kg_recipes.heading("served", text="Served")
        self.tree_kg_recipes.column("name", width=120, anchor=tk.W)
        self.tree_kg_recipes.column("from_file", width=180, anchor=tk.W)
        self.tree_kg_recipes.column("served", width=65, anchor=tk.E)
        scr_rc = ttk.Scrollbar(tab_rc, orient=tk.VERTICAL, command=self.tree_kg_recipes.yview)
        self.tree_kg_recipes.configure(yscroll=scr_rc.set)
        self.tree_kg_recipes.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scr_rc.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree_kg_recipes.bind("<<TreeviewSelect>>", lambda e: self._on_tree_select(self.tree_kg_recipes, e))

        # Tab 5: Overgraph Tagnet
        tab_p = tk.Frame(sub_notebook, bg=BG_CARD, padx=2, pady=2)
        sub_notebook.add(tab_p, text="Overgraph")
        cols_p = ("term", "kind", "facts")
        self.tree_kg_points = ttk.Treeview(tab_p, columns=cols_p, show="headings")
        self.tree_kg_points.heading("term", text="Distilled Semantic Term")
        self.tree_kg_points.heading("kind", text="Kind")
        self.tree_kg_points.heading("facts", text="Covered Facts")
        self.tree_kg_points.column("term", width=190, anchor=tk.W)
        self.tree_kg_points.column("kind", width=75, anchor=tk.CENTER)
        self.tree_kg_points.column("facts", width=95, anchor=tk.E)
        scr_p = ttk.Scrollbar(tab_p, orient=tk.VERTICAL, command=self.tree_kg_points.yview)
        self.tree_kg_points.configure(yscroll=scr_p.set)
        self.tree_kg_points.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scr_p.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree_kg_points.bind("<<TreeviewSelect>>", lambda e: self._on_tree_select(self.tree_kg_points, e))

        # Tab 6: Skills & Model Mastery
        tab_sk = tk.Frame(sub_notebook, bg=BG_CARD, padx=2, pady=2)
        sub_notebook.add(tab_sk, text="Skills")
        cols_sk = ("name", "intention", "decided", "tested")
        self.tree_kg_skills = ttk.Treeview(tab_sk, columns=cols_sk, show="headings")
        self.tree_kg_skills.heading("name", text="Curriculum Skill")
        self.tree_kg_skills.heading("intention", text="Intention / Ability")
        self.tree_kg_skills.heading("decided", text="Decided By")
        self.tree_kg_skills.heading("tested", text="Tested / Passes")
        self.tree_kg_skills.column("name", width=110, anchor=tk.W)
        self.tree_kg_skills.column("intention", width=200, anchor=tk.W)
        self.tree_kg_skills.column("decided", width=85, anchor=tk.CENTER)
        self.tree_kg_skills.column("tested", width=80, anchor=tk.E)
        scr_sk = ttk.Scrollbar(tab_sk, orient=tk.VERTICAL, command=self.tree_kg_skills.yview)
        self.tree_kg_skills.configure(yscroll=scr_sk.set)
        self.tree_kg_skills.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scr_sk.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree_kg_skills.bind("<<TreeviewSelect>>", lambda e: self._on_tree_select(self.tree_kg_skills, e))

        # Tab 7: Relations Matrix
        tab_rel = tk.Frame(sub_notebook, bg=BG_CARD, padx=2, pady=2)
        sub_notebook.add(tab_rel, text="Relations")
        cols_r = ("relation", "count", "meaning")
        self.tree_kg_relations = ttk.Treeview(tab_rel, columns=cols_r, show="headings")
        self.tree_kg_relations.heading("relation", text="Relation")
        self.tree_kg_relations.heading("count", text="Live Facts")
        self.tree_kg_relations.heading("meaning", text="Meaning / Semantic Role")
        self.tree_kg_relations.column("relation", width=95, anchor=tk.W)
        self.tree_kg_relations.column("count", width=75, anchor=tk.E)
        self.tree_kg_relations.column("meaning", width=190, anchor=tk.W)
        scr_r = ttk.Scrollbar(tab_rel, orient=tk.VERTICAL, command=self.tree_kg_relations.yview)
        self.tree_kg_relations.configure(yscroll=scr_r.set)
        self.tree_kg_relations.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scr_r.pack(side=tk.RIGHT, fill=tk.Y)

        # Tab 8: Common Problems & Defect Taxonomy
        tab_pr = tk.Frame(sub_notebook, bg=BG_CARD, padx=2, pady=2)
        sub_notebook.add(tab_pr, text="Problems")
        cols_pr = ("defect", "tier", "hits", "remediation")
        self.tree_kg_problems = ttk.Treeview(tab_pr, columns=cols_pr, show="headings")
        self.tree_kg_problems.heading("defect", text="Defect Pattern")
        self.tree_kg_problems.heading("tier", text="Tier")
        self.tree_kg_problems.heading("hits", text="Hits")
        self.tree_kg_problems.heading("remediation", text="Targeted Remediation Batch")
        self.tree_kg_problems.column("defect", width=140, anchor=tk.W)
        self.tree_kg_problems.column("tier", width=65, anchor=tk.CENTER)
        self.tree_kg_problems.column("hits", width=45, anchor=tk.E)
        self.tree_kg_problems.column("remediation", width=160, anchor=tk.W)
        scr_pr = ttk.Scrollbar(tab_pr, orient=tk.VERTICAL, command=self.tree_kg_problems.yview)
        self.tree_kg_problems.configure(yscroll=scr_pr.set)
        self.tree_kg_problems.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scr_pr.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree_kg_problems.bind("<<TreeviewSelect>>", lambda e: self._on_tree_select(self.tree_kg_problems, e))

        # Tab 9: Games & Verification Proving Ground
        tab_gm = tk.Frame(sub_notebook, bg=BG_CARD, padx=2, pady=2)
        sub_notebook.add(tab_gm, text="Games")
        cols_gm = ("game", "runs", "win_rate", "score")
        self.tree_kg_games = ttk.Treeview(tab_gm, columns=cols_gm, show="headings")
        self.tree_kg_games.heading("game", text="Proving Game")
        self.tree_kg_games.heading("runs", text="Runs")
        self.tree_kg_games.heading("win_rate", text="Win Rate")
        self.tree_kg_games.heading("score", text="Last Score")
        self.tree_kg_games.column("game", width=140, anchor=tk.W)
        self.tree_kg_games.column("runs", width=55, anchor=tk.E)
        self.tree_kg_games.column("win_rate", width=70, anchor=tk.CENTER)
        self.tree_kg_games.column("score", width=75, anchor=tk.E)
        scr_gm = ttk.Scrollbar(tab_gm, orient=tk.VERTICAL, command=self.tree_kg_games.yview)
        self.tree_kg_games.configure(yscroll=scr_gm.set)
        self.tree_kg_games.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scr_gm.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree_kg_games.bind("<<TreeviewSelect>>", lambda e: self._on_tree_select(self.tree_kg_games, e))

        # Tab 10: Logic Web & Flow Relations
        tab_lg = tk.Frame(sub_notebook, bg=BG_CARD, padx=2, pady=2)
        sub_notebook.add(tab_lg, text="Logic")
        cols_lg = ("source", "rel", "target", "temp")
        self.tree_kg_logic = ttk.Treeview(tab_lg, columns=cols_lg, show="headings")
        self.tree_kg_logic.heading("source", text="Source Concept")
        self.tree_kg_logic.heading("rel", text="Logic Tag")
        self.tree_kg_logic.heading("target", text="Target Concept")
        self.tree_kg_logic.heading("temp", text="Temperature")
        self.tree_kg_logic.column("source", width=120, anchor=tk.W)
        self.tree_kg_logic.column("rel", width=80, anchor=tk.CENTER)
        self.tree_kg_logic.column("target", width=120, anchor=tk.W)
        self.tree_kg_logic.column("temp", width=75, anchor=tk.E)
        scr_lg = ttk.Scrollbar(tab_lg, orient=tk.VERTICAL, command=self.tree_kg_logic.yview)
        self.tree_kg_logic.configure(yscroll=scr_lg.set)
        self.tree_kg_logic.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scr_lg.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree_kg_logic.bind("<<TreeviewSelect>>", lambda e: self._on_tree_select(self.tree_kg_logic, e))

        # Tab 11: Web Formations & Lens Systems
        tab_wb = tk.Frame(sub_notebook, bg=BG_CARD, padx=2, pady=2)
        sub_notebook.add(tab_wb, text="Webs")
        cols_wb = ("name", "types", "traversal")
        self.tree_kg_webs = ttk.Treeview(tab_wb, columns=cols_wb, show="headings")
        self.tree_kg_webs.heading("name", text="Web Lens")
        self.tree_kg_webs.heading("types", text="Governed Types & Relations")
        self.tree_kg_webs.heading("traversal", text="Traversal")
        self.tree_kg_webs.column("name", width=95, anchor=tk.W)
        self.tree_kg_webs.column("types", width=190, anchor=tk.W)
        self.tree_kg_webs.column("traversal", width=85, anchor=tk.CENTER)
        scr_wb = ttk.Scrollbar(tab_wb, orient=tk.VERTICAL, command=self.tree_kg_webs.yview)
        self.tree_kg_webs.configure(yscroll=scr_wb.set)
        self.tree_kg_webs.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scr_wb.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree_kg_webs.bind("<<TreeviewSelect>>", lambda e: self._on_tree_select(self.tree_kg_webs, e))

    def _on_web_dir_select(self, event: Any = None) -> None:
        """Intention: when a web is picked in the webs list, open that web's layer and show it in the inspector."""
        sel = self.tree_kg_webs_dir.selection()
        if not sel:
            return
        item_id = sel[0]
        w_key = item_id.replace("web:", "")
        self._kg_selected_web = w_key
        self._set_kg_layer(2)
        self._inspect_node(f"web:{w_key}")

    def _on_anchor_dir_select(self, event: Any = None) -> None:
        """Intention: when an anchor is picked in the anchors list, focus the graph on that node's neighbourhood."""
        sel = self.tree_kg_anchors.selection()
        if not sel:
            return
        item_id = sel[0]
        tags = self.tree_kg_anchors.item(item_id, "tags")
        anchor_id = tags[0] if tags else item_id
        self._kg_selected_node = anchor_id
        self._focus_subgraph(anchor_id)

    def _set_kg_layer(self, layer: int) -> None:
        """Set complexity zoom layer: 1 (Macro Webs), 2 (Web Spine), 3 (Fact Ego)."""
        self._kg_layer = layer
        if layer == 1:
            self._kg_focused_node = None
            self._kg_selected_web = None
            self._kg_domain = "🏛️ All Domains & Unified Topology"
            self.cmb_kg_domain.set(self._kg_domain)
            self._kg_zoom = 1.0
            self._kg_pan_x = 0.0
            self._kg_pan_y = 0.0
        elif layer == 2:
            self._kg_focused_node = None
            if not self._kg_selected_web:
                self._kg_selected_web = "semantic"
            self._fit_kg_view()
        elif layer == 3:
            if not self._kg_focused_node:
                target = self._kg_selected_node
                if not target:
                    nodes = self._kg_data.get("nodes", [])
                    # Intention: with no nodes there is nothing to focus.
                    # It used to fall back to "concept:neural_dispatch",
                    # which may not exist (2026-09-20).
                    target = nodes[0]["id"] if nodes else ""
                if not target:
                    self.lbl_kg_canvas_status.configure(text="🔍 L3: nothing in the graph to look at yet")
                    return
                self._focus_subgraph(target)
                return
            self._fit_kg_view()
        self._redraw_kg_canvas()

    def _on_kg_domain_changed(self, event: Any = None) -> None:
        """Intention: switch the graph view to the domain picked in the drop-down (all, focused, or one web)."""
        self._kg_domain = self.cmb_kg_domain.get()
        if self._kg_domain == "🎯 Focused Subgraph (Neighborhood)":
            if self._kg_selected_node:
                self._focus_subgraph(self._kg_selected_node)
            else:
                nodes = self._kg_data.get("nodes", [])
                if nodes:
                    self._focus_subgraph(nodes[0]["id"])
        elif self._kg_domain == "🏛️ All Domains & Unified Topology":
            self._set_kg_layer(1)
        else:
            dom_to_web = {
                "💡 Concepts, Alternatives & Definitions": "semantic",
                "🏗️ System Architecture & Dependencies": "structural",
                "🔬 Research Findings & Inquiries": "provenance",
                "📖 Cookbook & Proven Code Idioms": "action",
                "🌐 Overgraph & Distilled Tagnet": "semantic",
                "🎓 Skills & Model Mastery": "action",
                "⚖️ Logic Web & Flow Relations": "logic",
                "🎮 Games & Proving Grounds": "structural",
                "🕸️ Web Formers & Lenses": "lens",
                "🧠 Model Analysis & Evaluations": "lens",
                "⚠️ Problems & Defect Hierarchy": "problem",
            }
            self._kg_selected_web = dom_to_web.get(self._kg_domain, "semantic")
            self._kg_layer = 2
            self._kg_focused_node = None
            self._redraw_kg_canvas()

    def _on_kg_search_changed(self, *args: Any) -> None:
        """Intention: keep the search text in step with the box; a search moves off the top layer, then redraws."""
        self._kg_search = self.var_kg_search.get().strip().lower()
        if self._kg_search and self._kg_layer == 1:
            self._kg_layer = 2
        self._redraw_kg_canvas()

    def _on_kg_back(self) -> None:
        """Intention: go back one step in the focused-node history, without adding a new history entry."""
        if self._kg_history_index > 0:
            self._kg_history_index -= 1
            node_id = self._kg_history_stack[self._kg_history_index]
            self._focus_subgraph(node_id, record_history=False)

    def _on_kg_forward(self) -> None:
        """Intention: go forward one step in the focused-node history, without adding a new history entry."""
        if self._kg_history_index < len(self._kg_history_stack) - 1:
            self._kg_history_index += 1
            node_id = self._kg_history_stack[self._kg_history_index]
            self._focus_subgraph(node_id, record_history=False)

    def _on_kg_full_domain(self) -> None:
        """Intention: button handler that returns the graph to the top layer (all webs)."""
        self._set_kg_layer(1)

    def _on_kg_zoom_in(self) -> None:
        """Intention: zoom button handler — zoom in by 1.25 around the middle of the canvas."""
        w = max(self.kg_canvas.winfo_width(), 540)
        h = max(self.kg_canvas.winfo_height(), 460)
        self._zoom_at(w / 2.0, h / 2.0, 1.25)

    def _on_kg_zoom_out(self) -> None:
        """Intention: zoom button handler — zoom out by 1.25 around the middle of the canvas."""
        w = max(self.kg_canvas.winfo_width(), 540)
        h = max(self.kg_canvas.winfo_height(), 460)
        self._zoom_at(w / 2.0, h / 2.0, 1.0 / 1.25)

    def _zoom_at(self, mx: float, my: float, factor: float) -> None:
        """Intention: zoom by a factor while keeping the point under (mx, my) still; zoom is held between 0.25 and 3.5."""
        w = max(self.kg_canvas.winfo_width(), 540)
        h = max(self.kg_canvas.winfo_height(), 460)
        cx, cy = w / 2.0, h / 2.0
        old_zoom = self._kg_zoom
        new_zoom = max(0.25, min(3.5, old_zoom * factor))
        k = new_zoom / old_zoom
        self._kg_pan_x = (mx - cx) - ((mx - cx) - self._kg_pan_x) * k
        self._kg_pan_y = (my - cy) - ((my - cy) - self._kg_pan_y) * k
        self._kg_zoom = new_zoom
        self._redraw_kg_canvas()

    def _on_canvas_zoom(self, event: Any) -> None:
        """Intention: mouse wheel handler — zoom at the pointer (Windows delta, or X11 buttons 4 and 5)."""
        if hasattr(event, "delta") and event.delta:
            factor = 1.15 if event.delta > 0 else (1.0 / 1.15)
        elif getattr(event, "num", None) == 4:
            factor = 1.15
        elif getattr(event, "num", None) == 5:
            factor = 1.0 / 1.15
        else:
            return
        self._zoom_at(event.x, event.y, factor)

    def _on_canvas_pan_start(self, event: Any) -> None:
        """Intention: start panning the graph; remember where the drag began relative to the current pan."""
        self._kg_panning = True
        self._kg_pan_start = (event.x - self._kg_pan_x, event.y - self._kg_pan_y)

    def _fit_kg_view(self) -> None:
        """Intention: set zoom and pan so every placed node fits on the canvas; reset them when nothing is placed."""
        if not self._kg_positions:
            self._kg_zoom = 1.0
            self._kg_pan_x = 0.0
            self._kg_pan_y = 0.0
            self._redraw_kg_canvas()
            return

        xs = [x for x, y in self._kg_positions.values()]
        ys = [y for x, y in self._kg_positions.values()]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)

        w = max(self.kg_canvas.winfo_width(), 540)
        h = max(self.kg_canvas.winfo_height(), 460)
        cx, cy = w / 2.0, h / 2.0

        span_x = max(max_x - min_x + 90.0, 100.0)
        span_y = max(max_y - min_y + 90.0, 100.0)

        fit_zoom = min((w - 50.0) / span_x, (h - 50.0) / span_y)
        self._kg_zoom = max(0.3, min(2.0, fit_zoom))
        center_x = (min_x + max_x) / 2.0
        center_y = (min_y + max_y) / 2.0
        self._kg_pan_x = (cx - center_x) * self._kg_zoom
        self._kg_pan_y = (cy - center_y) * self._kg_zoom
        self._redraw_kg_canvas()

    def _relax_kg_layout(self, iterations: int = 40) -> None:
        """Force-directed relaxation to cleanly untangle and space nodes."""
        if len(self._kg_positions) <= 1:
            return

        raw_edges = self._kg_data.get("edges", [])
        nodes = list(self._kg_positions.keys())
        n_count = len(nodes)

        w = max(self.kg_canvas.winfo_width(), 540)
        h = max(self.kg_canvas.winfo_height(), 460)
        cx, cy = w / 2.0, h / 2.0

        area = max(w * h * 0.7, 90000.0)
        k = math.sqrt(area / max(n_count, 1)) * 0.95
        k2 = k * k

        adj_edges: list[tuple[str, str]] = []
        for e in raw_edges:
            u, v = e.get("from", ""), e.get("to", "")
            if u in self._kg_positions and v in self._kg_positions and u != v:
                adj_edges.append((u, v))

        temp = min(w, h) * 0.16
        dt = temp / max(iterations, 1)

        for _ in range(iterations):
            disp_x: dict[str, float] = {nid: 0.0 for nid in nodes}
            disp_y: dict[str, float] = {nid: 0.0 for nid in nodes}

            # Repulsion between all pairs
            for i in range(n_count):
                u = nodes[i]
                ux, uy = self._kg_positions[u]
                for j in range(i + 1, n_count):
                    v = nodes[j]
                    vx, vy = self._kg_positions[v]
                    dx = ux - vx
                    dy = uy - vy
                    dist = math.hypot(dx, dy)
                    if dist < 0.01:
                        dx = 1.0
                        dy = 0.5
                        dist = math.hypot(dx, dy)
                    rep_f = k2 / dist
                    fx = (dx / dist) * rep_f
                    fy = (dy / dist) * rep_f
                    disp_x[u] += fx
                    disp_y[u] += fy
                    disp_x[v] -= fx
                    disp_y[v] -= fy

            # Attraction along edges
            for u, v in adj_edges:
                ux, uy = self._kg_positions[u]
                vx, vy = self._kg_positions[v]
                dx = ux - vx
                dy = uy - vy
                dist = math.hypot(dx, dy)
                if dist > 0.01:
                    att_f = (dist * dist) / k
                    fx = (dx / dist) * att_f
                    fy = (dy / dist) * att_f
                    disp_x[u] -= fx
                    disp_y[u] -= fy
                    disp_x[v] += fx
                    disp_y[v] += fy

            # Centering force
            for u in nodes:
                ux, uy = self._kg_positions[u]
                disp_x[u] += (cx - ux) * 0.05
                disp_y[u] += (cy - uy) * 0.05

            # Apply displacement step
            for u in nodes:
                dx = disp_x[u]
                dy = disp_y[u]
                dist = math.hypot(dx, dy)
                if dist > 0.001:
                    step = min(dist, temp) / dist
                    nx = self._kg_positions[u][0] + dx * step
                    ny = self._kg_positions[u][1] + dy * step
                    self._kg_positions[u] = (nx, ny)

            temp = max(1.0, temp - dt)

        self._redraw_kg_canvas()

    def _reset_kg_layout(self) -> None:
        """Intention: forget all node positions and zoom/pan, so the graph is laid out fresh on the next draw."""
        self._kg_positions.clear()
        self._kg_zoom = 1.0
        self._kg_pan_x = 0.0
        self._kg_pan_y = 0.0
        self._redraw_kg_canvas()

    def _toggle_temporal_history(self) -> None:
        """Intention: show or hide the graph's history panel and flip the button text and colour to match."""
        self._kg_show_temporal_history = not self._kg_show_temporal_history
        if self._kg_show_temporal_history:
            self.frame_kg_history.pack(fill=tk.X, pady=(4, 2))
            self.btn_kg_toggle_history.configure(text="Hide History ▲", bg=ACCENT_GREEN, fg=BG_DARK)
        else:
            self.frame_kg_history.pack_forget()
            self.btn_kg_toggle_history.configure(text="📜 Temporal History", bg=BG_INPUT, fg=FG_PRIMARY)

    def _focus_subgraph(self, node_id: str | None, record_history: bool = True) -> None:
        """Intention: centre the graph on one node — fetch its neighbours, record it in back/forward history, redraw."""
        if not node_id:
            return
        self._kg_focused_node = node_id
        self._kg_selected_node = node_id
        self._kg_domain = "🎯 Focused Subgraph (Neighborhood)"
        self.cmb_kg_domain.set(self._kg_domain)

        if record_history:
            if not self._kg_history_stack or self._kg_history_stack[self._kg_history_index] != node_id:
                self._kg_history_stack = self._kg_history_stack[:self._kg_history_index + 1]
                self._kg_history_stack.append(node_id)
                self._kg_history_index = len(self._kg_history_stack) - 1

        self._kg_subgraph_data = self.snapshot_gatherer.get_entity_subgraph(node_id, depth=1)
        self._kg_positions.clear()
        self._inspect_node(node_id)
        self._redraw_kg_canvas()

    def _on_canvas_motion(self, event: Any) -> None:
        """Intention: track which node the pointer is over and redraw only when that changes (hover highlight)."""
        nid = self._find_node_at(event.x, event.y)
        if nid != self._kg_hovered_node:
            self._kg_hovered_node = nid
            self._redraw_kg_canvas()

    def _on_canvas_leave(self, event: Any) -> None:
        """Intention: clear the hover highlight when the pointer leaves the graph canvas."""
        if self._kg_hovered_node is not None:
            self._kg_hovered_node = None
            self._redraw_kg_canvas()

    def _redraw_kg_canvas(self) -> None:
        """Intention: clear and redraw the graph canvas, picking the layer to draw (all webs, one web, or focused node)."""
        if not hasattr(self, "kg_canvas"):
            return
        self.kg_canvas.delete("all")

        raw_nodes = self._kg_data.get("nodes", [])
        raw_edges = self._kg_data.get("edges", [])
        if not raw_nodes and not self._kg_data.get("web_growth"):
            self.kg_canvas.create_text(
                220, 150,
                text="Knowledge graph facts loading or empty…",
                font=("Segoe UI", 11),
                fill=FG_SECONDARY,
            )
            return

        w = max(self.kg_canvas.winfo_width(), 540)
        h = max(self.kg_canvas.winfo_height(), 460)
        cx = w / 2.0
        cy = h / 2.0

        def to_scr(wx: float, wy: float) -> tuple[float, float]:
            """Intention: turn a graph position into a screen position using the current zoom and pan."""
            return (
                cx + (wx - cx) * self._kg_zoom + self._kg_pan_x,
                cy + (wy - cy) * self._kg_zoom + self._kg_pan_y,
            )

        # Layer 1: Macro Overarching Webs Overview (Default)
        if self._kg_layer == 1 and not self._kg_focused_node and not self._kg_search:
            self._draw_l1_macro_webs(w, h, cx, cy, to_scr)

        # Layer 3: Ego-Graph Focused Neighborhood
        elif self._kg_layer == 3 or self._kg_domain == "🎯 Focused Subgraph (Neighborhood)" or self._kg_focused_node:
            self._draw_l3_ego_graph(w, h, cx, cy, to_scr)

        # Layer 2: Web Spine Topology
        else:
            self._draw_l2_web_spine(w, h, cx, cy, to_scr)

    def _draw_l1_macro_webs(self, w: float, h: float, cx: float, cy: float, to_scr: Any) -> None:
        """Render Layer 1: The 9 Overarching Webs in a clean, non-overlapping grid with cross-web flow corridors."""
        from warp2.ui.theme import WEB_COLORS, WEB_ICONS, WEB_TITLES, WEB_DESCRIPTIONS, WEB_CORRIDORS

        self._kg_web_bounds.clear()
        web_growth = self._kg_data.get("web_growth", {})

        # Grid placement: 3 columns x 3 rows
        # Col 0: Grounding/Source (Training, Provenance, Problem)
        # Col 1: Core System (Semantic, Structural, Action)
        # Col 2: Reasoning/Balance (Logic, Karma, Lens)
        grid = {
            "training": (-250.0, -145.0),
            "provenance": (-250.0, 0.0),
            "problem": (-250.0, 145.0),
            "semantic": (0.0, -145.0),
            "structural": (0.0, 0.0),
            "action": (0.0, 145.0),
            "logic": (250.0, -145.0),
            "karma": (250.0, 0.0),
            "lens": (250.0, 145.0),
        }
        # Intention: a relation nobody has placed in a web is counted as
        # "other" (warp2/ui/web_counts.py). It gets a card only when it
        # holds something, so a forgotten relation is seen instead of
        # quietly dropped (2026-09-20).
        if int((web_growth.get("other") or {}).get("fact_count", 0) or 0) > 0:
            grid["other"] = (0.0, 290.0)

        # Store positions
        for w_key, (ox, oy) in grid.items():
            self._kg_positions[f"web:{w_key}"] = (cx + ox, cy + oy)

        card_w = max(160.0, 215.0 * self._kg_zoom)
        card_h = max(75.0, 105.0 * self._kg_zoom)

        # 1. Draw cross-web flow corridors / bridges
        for src, tgt, label in WEB_CORRIDORS:
            if f"web:{src}" in self._kg_positions and f"web:{tgt}" in self._kg_positions:
                sx, sy = to_scr(*self._kg_positions[f"web:{src}"])
                tx, ty = to_scr(*self._kg_positions[f"web:{tgt}"])

                dx = tx - sx
                dy = ty - sy
                dist = math.hypot(dx, dy)
                if dist > 1.0:
                    trim_s = card_w * 0.38
                    trim_t = card_w * 0.38
                    start_x = sx + (dx / dist) * trim_s
                    start_y = sy + (dy / dist) * trim_s
                    end_x = tx - (dx / dist) * trim_t
                    end_y = ty - (dy / dist) * trim_t

                    corridor_col = WEB_COLORS.get(src, FG_SECONDARY)
                    arrow_size = (int(max(5, 7 * self._kg_zoom)), int(max(6, 9 * self._kg_zoom)), int(max(2, 3 * self._kg_zoom)))
                    self.kg_canvas.create_line(
                        start_x, start_y, end_x, end_y,
                        fill=corridor_col, width=max(1.5, 2.0 * self._kg_zoom),
                        dash=(4, 2), arrow=tk.LAST, arrowshape=arrow_size
                    )

                    # Midpoint badge
                    mx = (start_x + end_x) / 2.0
                    my = (start_y + end_y) / 2.0
                    lbl_w = len(label) * 3.2 * min(self._kg_zoom, 1.2) + 6
                    self.kg_canvas.create_rectangle(
                        mx - lbl_w, my - 7, mx + lbl_w, my + 7,
                        fill="#0F172A", outline=corridor_col, width=1
                    )
                    self.kg_canvas.create_text(
                        mx, my, text=label,
                        font=("Segoe UI", max(6, int(7 * min(self._kg_zoom, 1.1)))),
                        fill=FG_PRIMARY
                    )

        # 2. Draw Web Cards
        active_focus = self._kg_hovered_node or self._kg_selected_node
        for w_key, (ox, oy) in grid.items():
            wx, wy = self._kg_positions[f"web:{w_key}"]
            sx, sy = to_scr(wx, wy)

            x1 = sx - card_w / 2.0
            y1 = sy - card_h / 2.0
            x2 = sx + card_w / 2.0
            y2 = sy + card_h / 2.0
            self._kg_web_bounds[w_key] = (x1, y1, x2, y2)

            w_info = web_growth.get(w_key, {})
            icon = WEB_ICONS.get(w_key, "🕸️")
            title = WEB_TITLES.get(w_key, w_key.title())
            theme_col = WEB_COLORS.get(w_key, ACCENT_BLUE)

            is_sel = (self._kg_selected_web == w_key or active_focus == f"web:{w_key}")

            # Outer glow
            if is_sel:
                self.kg_canvas.create_rectangle(
                    x1 - 4, y1 - 4, x2 + 4, y2 + 4,
                    outline=ACCENT_YELLOW, width=2
                )

            # Card background
            self.kg_canvas.create_rectangle(
                x1, y1, x2, y2,
                fill="#162032", outline=theme_col, width=2 if is_sel else 1
            )

            # Header band
            hdr_h = 24.0 * min(self._kg_zoom, 1.2)
            self.kg_canvas.create_rectangle(
                x1, y1, x2, y1 + hdr_h,
                fill="#0F172A", outline=theme_col, width=1
            )

            # Icon & Title
            title_str = f"{icon} {title}"
            f_size = max(7, int(9 * min(self._kg_zoom, 1.2)))
            self.kg_canvas.create_text(
                x1 + 8, y1 + hdr_h / 2.0,
                text=title_str, anchor=tk.W,
                font=("Segoe UI", f_size, "bold"),
                fill=theme_col
            )

            # Facts & Volume
            facts = w_info.get("fact_count", 0)
            pct = w_info.get("share_pct", 0.0)
            f_text = f"Volume: {facts:,} facts ({pct}%)"
            body_f_size = max(7, int(8 * min(self._kg_zoom, 1.1)))
            self.kg_canvas.create_text(
                x1 + 8, y1 + hdr_h + 14 * min(self._kg_zoom, 1.2),
                text=f_text, anchor=tk.W,
                font=("Segoe UI", body_f_size, "bold"),
                fill=FG_PRIMARY
            )

            # Velocity — measured, or said to be unmeasured (2026-09-20)
            rate = w_info.get("growth_rate")
            new_today = int(w_info.get("new_today", 0) or 0)
            v_text = ("Growth: not measured" if rate is None
                      else f"Growth: +{rate}% in a day ({new_today:,} new)")
            v_col = ACCENT_GREEN if rate else FG_SECONDARY
            self.kg_canvas.create_text(
                x1 + 8, y1 + hdr_h + 28 * min(self._kg_zoom, 1.2),
                text=v_text, anchor=tk.W,
                font=("Segoe UI", body_f_size),
                fill=v_col
            )

            # Top Anchors
            anchors = w_info.get("anchors", [])
            if anchors:
                a_str = " · ".join(anchors[:2])
                self.kg_canvas.create_text(
                    x1 + 8, y1 + hdr_h + 42 * min(self._kg_zoom, 1.2),
                    text=f"Anchors: {a_str}"[:34], anchor=tk.W,
                    font=("Segoe UI", max(6, body_f_size - 1)),
                    fill=FG_SECONDARY
                )

        self.lbl_kg_canvas_status.configure(
            text=f"🌐 L1: {len(grid)} Overarching Webs · Click any web card to drill down into its Hub Spine · Hover to spotlight"
        )

    def _draw_l2_web_spine(self, w: float, h: float, cx: float, cy: float, to_scr: Any) -> None:
        """Render Layer 2: Clean, non-overlapping Web Spine showing top-impact anchor nodes and directional flows."""
        from warp2.ui.theme import WEB_COLORS, WEB_TITLES

        w_key = self._kg_selected_web or "semantic"
        theme_col = WEB_COLORS.get(w_key, ACCENT_BLUE)
        web_title = WEB_TITLES.get(w_key, w_key.title())

        raw_nodes = self._kg_data.get("nodes", [])
        raw_edges = self._kg_data.get("edges", [])

        # Filter nodes matching web/domain or search
        filtered_nodes = []
        for n in raw_nodes:
            dom = n.get("domain", "")
            nid = n.get("id", "")

            is_match = False
            if w_key == "semantic" and dom in ("concept", "overgraph"):
                is_match = True
            elif w_key == "structural" and (dom in ("architecture", "system") or nid.startswith(("area:", "project:"))):
                is_match = True
            elif w_key == "action" and (dom in ("cookbook", "skills") or nid.startswith("recipe:")):
                is_match = True
            elif w_key == "logic" and (dom == "logic" or nid.startswith("logic:")):
                is_match = True
            elif w_key == "problem" and (dom == "problem" or nid.startswith("problem:")):
                is_match = True
            elif w_key == "training" and (dom == "training" or nid.startswith("training:")):
                is_match = True
            elif w_key == "provenance" and (dom in ("research", "findings") or nid.startswith("finding:")):
                is_match = True
            elif w_key in ("karma", "lens", "webs") and dom in ("webs", "models"):
                is_match = True
            elif not is_match and (self._kg_domain != "🏛️ All Domains & Unified Topology"):
                if self._kg_domain == "💡 Concepts, Alternatives & Definitions" and dom == "concept":
                    is_match = True
                elif self._kg_domain == "🏗️ System Architecture & Dependencies" and dom == "architecture":
                    is_match = True
                elif self._kg_domain == "🔬 Research Findings & Inquiries" and dom == "research":
                    is_match = True
                elif self._kg_domain == "📖 Cookbook & Proven Code Idioms" and dom == "cookbook":
                    is_match = True
                elif self._kg_domain == "🌐 Overgraph & Distilled Tagnet" and dom == "overgraph":
                    is_match = True
                elif self._kg_domain == "🎓 Skills & Model Mastery" and dom == "skills":
                    is_match = True
                elif self._kg_domain == "⚠️ Problems & Defect Hierarchy" and dom == "problem":
                    is_match = True
                elif self._kg_domain == "⚖️ Logic Web & Flow Relations" and dom == "logic":
                    is_match = True
                elif self._kg_domain == "🎮 Games & Proving Grounds" and dom == "games":
                    is_match = True
                elif self._kg_domain == "🕸️ Web Formers & Lenses" and dom == "webs":
                    is_match = True
                elif self._kg_domain == "🧠 Model Analysis & Evaluations" and dom == "models":
                    is_match = True

            if not is_match and not (self._kg_selected_web or self._kg_search):
                is_match = True

            if self._kg_search:
                lbl = n.get("label", "").lower()
                df = n.get("definition", "").lower()
                if self._kg_search not in lbl and self._kg_search not in nid.lower() and self._kg_search not in df:
                    continue
                is_match = True

            if is_match:
                filtered_nodes.append(n)

        # Intention: the first 18 the store holds — not a ranking. They were
        # called "high-impact" and "impactful" with nothing measuring impact
        # (2026-09-20).
        visible_nodes = filtered_nodes[:18]
        if not visible_nodes:
            visible_nodes = raw_nodes[:12]

        visible_ids = {n["id"] for n in visible_nodes}
        edges_to_draw = [
            e for e in raw_edges
            if e.get("from") in visible_ids and e.get("to") in visible_ids
        ]

        # Intention: three rows to lay them out — an order on the canvas,
        # not a standing. Nothing here measures which anchor matters more.
        tier1 = visible_nodes[:4]
        tier2 = visible_nodes[4:10]
        tier3 = visible_nodes[10:]

        def _place_tier(nodes_tier: list[dict[str, Any]], y_offset: float) -> None:
            """Intention: place one row of nodes evenly across the canvas at a set height from the centre."""
            c = len(nodes_tier)
            if c == 0:
                return
            x_spacing = max(110.0, min(240.0, (w * 0.8) / max(c, 1)))
            start_x = cx - ((c - 1) * x_spacing) / 2.0
            for idx, item in enumerate(nodes_tier):
                self._kg_positions[item["id"]] = (
                    start_x + idx * x_spacing,
                    cy + y_offset,
                )

        _place_tier(tier1, -120.0)
        _place_tier(tier2, 0.0)
        _place_tier(tier3, 120.0)

        # Draw edges and nodes using shared helper
        self._draw_nodes_and_edges(visible_nodes, edges_to_draw, visible_ids, to_scr)

        self.lbl_kg_canvas_status.configure(
            text=f"🕸️ L2: {web_title} · {len(visible_nodes)} anchors (first held) · Click to inspect · Double-click to view Ego-Graph"
        )

    def _draw_l3_ego_graph(self, w: float, h: float, cx: float, cy: float, to_scr: Any) -> None:
        """Render Layer 3: Focused Entity Neighborhood (Ego-Graph) with clear Inbound & Outbound separation."""
        f_node = self._kg_focused_node or self._kg_selected_node or ""
        if not f_node:
            self.lbl_kg_canvas_status.configure(text="🔍 L3: pick an anchor to look at")
            return
        raw_nodes = self._kg_data.get("nodes", [])
        node_map = {n["id"]: n for n in raw_nodes}

        sub = self.snapshot_gatherer.get_entity_subgraph(f_node, depth=1)
        inbound = sub.get("inbound", [])
        outbound = sub.get("outbound", [])

        # Center focused node
        self._kg_positions[f_node] = (cx, cy)

        # Inbound on left column (wx = cx - 220.0)
        in_count = len(inbound)
        if in_count > 0:
            step_in = min(60.0, 320.0 / max(in_count, 1))
            start_in = cy - ((in_count - 1) * step_in) / 2.0
            for idx, inb in enumerate(inbound):
                src = inb["source"]
                self._kg_positions[src] = (cx - 220.0, start_in + idx * step_in)

        # Outbound on right column (wx = cx + 220.0)
        out_count = len(outbound)
        if out_count > 0:
            step_out = min(60.0, 320.0 / max(out_count, 1))
            start_out = cy - ((out_count - 1) * step_out) / 2.0
            for idx, out in enumerate(outbound):
                tgt = out["target"]
                self._kg_positions[tgt] = (cx + 220.0, start_out + idx * step_out)

        sub_nodes = [f_node] + [i["source"] for i in inbound] + [o["target"] for o in outbound]
        # Intention: a node the graph does not hold is drawn as unknown, not
        # as an "entity" in the "general" domain, which was a guess shown as
        # a reading (2026-09-20).
        visible_nodes = [node_map.get(nid, {"id": nid, "label": nid.rsplit("/", 1)[-1].rsplit(":", 1)[-1],
                                            "kind": "unknown", "domain": "unknown"})
                         for nid in sub_nodes]
        visible_ids = set(sub_nodes)

        edges_to_draw = []
        for i in inbound:
            edges_to_draw.append({"from": i["source"], "to": f_node, "relation": i.get("relation") or "unknown"})
        for o in outbound:
            edges_to_draw.append({"from": f_node, "to": o["target"], "relation": o.get("relation") or "unknown"})

        self._draw_nodes_and_edges(visible_nodes, edges_to_draw, visible_ids, to_scr)

        self.lbl_kg_canvas_status.configure(
            text=f"🎯 L3: Ego-Graph for '{f_node}' · {len(inbound)} Inbound, {len(outbound)} Outbound · Double-click neighbor to drill down"
        )

    def _draw_nodes_and_edges(self, visible_nodes: list[dict[str, Any]], edges_to_draw: list[dict[str, Any]], visible_ids: set[str], to_scr: Any) -> None:
        """Render edges, node bodies, icons, and label badges cleanly with zero overlapping hairballs."""
        w = max(self.kg_canvas.winfo_width(), 540)
        h = max(self.kg_canvas.winfo_height(), 460)

        active_focus = self._kg_hovered_node or self._kg_selected_node
        spotlight_set: set[str] = set()
        if active_focus:
            spotlight_set.add(active_focus)
            for e in edges_to_draw:
                if e.get("from") == active_focus:
                    spotlight_set.add(e.get("to"))
                elif e.get("to") == active_focus:
                    spotlight_set.add(e.get("from"))

        # 1. Draw Directed Edges
        r_node = max(11.0, 18.0 * self._kg_zoom)
        for edge in edges_to_draw:
            s = edge.get("from", "")
            t = edge.get("to", "")
            rel = edge.get("relation", "")
            if s in self._kg_positions and t in self._kg_positions:
                x1, y1 = to_scr(*self._kg_positions[s])
                x2, y2 = to_scr(*self._kg_positions[t])

                dx = x2 - x1
                dy = y2 - y1
                dist = math.hypot(dx, dy)
                if dist > 2 * r_node:
                    ux = dx / dist
                    uy = dy / dist
                    sx = x1 + ux * r_node
                    sy = y1 + uy * r_node
                    ex = x2 - ux * r_node
                    ey = y2 - uy * r_node

                    is_spotlight_edge = (active_focus is not None and (s == active_focus or t == active_focus))

                    dash = ()
                    if rel in ("alternative_to", "alternate_path"):
                        col = EDGE_ALTERNATIVE
                        dash = (4, 2)
                        w_edge = 2.2
                    elif rel == "supports":
                        col = EDGE_SUPPORTS
                        w_edge = 2.0
                    elif rel in ("depends_on", "prerequisite"):
                        col = EDGE_DEPENDS
                        w_edge = 1.8
                    elif rel == "defines":
                        col = EDGE_DEFINES
                        w_edge = 1.5
                    elif rel == "contains":
                        col = EDGE_CONTAINS
                        dash = (2, 2)
                        w_edge = 1.2
                    elif rel == "practices":
                        col = EDGE_PRACTICES
                        dash = (3, 2)
                        w_edge = 2.0
                    elif rel in ("composes", "composed_of"):
                        col = EDGE_COMPOSES
                        dash = (3, 1)
                        w_edge = 2.4
                    elif rel == "remedies":
                        col = EDGE_REMEDIES
                        dash = (4, 2)
                        w_edge = 2.2
                    elif rel == "causes":
                        col = EDGE_CAUSES
                        dash = (3, 2)
                        w_edge = 2.0
                    elif rel == "verifies":
                        col = EDGE_VERIFIES
                        dash = (4, 2)
                        w_edge = 2.2
                    elif rel == "requires":
                        col = EDGE_REQUIRES
                        w_edge = 2.0
                    elif rel == "equivalent":
                        col = EDGE_EQUIVALENT
                        dash = (3, 1)
                        w_edge = 2.0
                    elif rel == "disagrees":
                        col = EDGE_DISAGREES
                        dash = (2, 2)
                        w_edge = 2.2
                    elif rel == "inverts":
                        col = EDGE_INVERTS
                        dash = (4, 1)
                        w_edge = 2.0
                    elif rel == "governs":
                        col = EDGE_GOVERNS
                        dash = (2, 2)
                        w_edge = 1.8
                    else:
                        col = EDGE_DERIVES
                        w_edge = 1.0

                    if active_focus is not None:
                        if is_spotlight_edge:
                            col = NODE_SELECTED if (s == active_focus or t == active_focus) else col
                            w_edge = max(2.6, w_edge * 1.3)
                        else:
                            col = EDGE_DIMMED
                            w_edge = 1.0
                            dash = (1, 3)

                    arrow_size = (int(max(6, 9 * self._kg_zoom)), int(max(8, 11 * self._kg_zoom)), int(max(3, 4 * self._kg_zoom)))
                    if dash:
                        self.kg_canvas.create_line(
                            sx, sy, ex, ey, fill=col, width=w_edge, dash=dash,
                            arrow=tk.LAST, arrowshape=arrow_size
                        )
                    else:
                        self.kg_canvas.create_line(
                            sx, sy, ex, ey, fill=col, width=w_edge,
                            arrow=tk.LAST, arrowshape=arrow_size
                        )

                    # Signed temperature badge for logic edges
                    temp_val = edge.get("temp")
                    if temp_val is not None:
                        mx = (sx + ex) / 2.0
                        my = (sy + ey) / 2.0
                        temp_str = f"{temp_val:+.2f}"
                        t_col = ACCENT_GREEN if temp_val > 0.1 else (ACCENT_RED if temp_val < -0.1 else ACCENT_YELLOW)
                        self.kg_canvas.create_rectangle(
                            mx - 18, my - 7, mx + 18, my + 7,
                            fill=BG_CARD, outline=t_col, width=1
                        )
                        self.kg_canvas.create_text(
                            mx, my, text=temp_str,
                            font=("Segoe UI", 7, "bold"), fill=t_col
                        )

        # 2. Draw Nodes
        for n in visible_nodes:
            nid = n["id"]
            if nid not in self._kg_positions:
                continue
            x, y = to_scr(*self._kg_positions[nid])
            kind = n.get("kind", "concept")
            label = n.get("label", nid)

            if kind == "alternative":
                n_col = NODE_ALTERNATIVE
                icon = "⚡"
            elif kind in ("area", "project"):
                n_col = NODE_AREA
                icon = "📁"
            elif kind == "component":
                n_col = NODE_COMPONENT
                icon = "📦"
            elif kind == "finding":
                n_col = NODE_FINDING
                icon = "🔬"
            elif kind == "recipe":
                n_col = NODE_RECIPE
                icon = "📖"
            elif kind in ("composite_recipe", "composite_skill", "composite"):
                n_col = NODE_COMPOSITE
                icon = "⚙️"
            elif kind in ("point", "phrase"):
                n_col = NODE_POINT
                icon = "🌐"
            elif kind == "skill":
                n_col = NODE_SKILL
                icon = "🎯"
            elif kind == "proof":
                n_col = NODE_PROOF
                icon = "🎓"
            elif kind == "problem":
                n_col = NODE_PROBLEM
                icon = "⚠️"
            elif kind == "game":
                n_col = NODE_GAME
                icon = "🎮"
            elif kind == "logic":
                n_col = NODE_LOGIC
                icon = "⚖️"
            elif kind == "web":
                n_col = NODE_WEB
                icon = "🕸️"
            elif kind == "eval":
                n_col = NODE_EVAL
                icon = "🧠"
            else:
                n_col = NODE_CONCEPT
                icon = "💡"

            is_sel = (nid == self._kg_selected_node)
            is_foc = (nid == self._kg_focused_node)
            is_hov = (nid == self._kg_hovered_node)
            is_active = (is_hov or (self._kg_hovered_node is None and is_sel))
            is_neighbor = (active_focus is not None and nid in spotlight_set and not is_active)
            is_dimmed = (active_focus is not None and nid not in spotlight_set)

            r_cur = max(13.0, 22.0 * self._kg_zoom) if (is_foc or is_active) else r_node

            if is_dimmed:
                draw_col = NODE_DIMMED
                draw_outline = BG_DARK
                text_col = FG_SECONDARY
                icon_col = FG_SECONDARY
            else:
                draw_col = n_col
                draw_outline = NODE_SELECTED if is_active else (ACCENT_YELLOW if is_neighbor else BG_CARD)
                text_col = FG_PRIMARY
                icon_col = "#FFFFFF"

            # Outer glow / focus ring
            if is_active:
                self.kg_canvas.create_oval(
                    x - r_cur - 5, y - r_cur - 5, x + r_cur + 5, y + r_cur + 5,
                    outline=NODE_SELECTED, width=3
                )
            elif is_foc or is_neighbor:
                self.kg_canvas.create_oval(
                    x - r_cur - 4, y - r_cur - 4, x + r_cur + 4, y + r_cur + 4,
                    outline=ACCENT_YELLOW, width=2
                )

            # Node main body
            self.kg_canvas.create_oval(
                x - r_cur, y - r_cur, x + r_cur, y + r_cur,
                fill=draw_col, outline=draw_outline, width=2
            )

            # Central icon
            icon_font_size = max(7, int(9 * min(self._kg_zoom, 1.4)))
            self.kg_canvas.create_text(
                x, y, text=icon,
                font=("Segoe UI", icon_font_size, "bold"),
                fill=icon_col
            )

            # Text label badge (with anti-collision background pill)
            lbl_str = label[:22]
            font_size = max(7, int(8 * min(self._kg_zoom, 1.2)))
            pill_w = len(lbl_str) * 3.4 * (font_size / 8.0) + 6
            pill_y = y + r_cur + 10
            self.kg_canvas.create_rectangle(
                x - pill_w, pill_y - 7, x + pill_w, pill_y + 8,
                fill=BG_CARD if not is_dimmed else BG_DARK,
                outline=draw_outline if (is_active or is_neighbor) else BG_INPUT,
                width=1
            )
            self.kg_canvas.create_text(
                x, pill_y, text=lbl_str,
                font=("Segoe UI", font_size),
                fill=text_col
            )

        # 3. Floating Tooltip if a node is hovered
        if self._kg_hovered_node and self._kg_hovered_node in visible_ids:
            h_nid = self._kg_hovered_node
            h_item = next((n for n in visible_nodes if n["id"] == h_nid), None)
            if h_item and h_nid in self._kg_positions:
                hx, hy = to_scr(*self._kg_positions[h_nid])
                tt_x = min(hx + 18, w - 170)
                tt_y = max(hy - 45, 15)

                deg = sum(1 for e in edges_to_draw if e.get("from") == h_nid or e.get("to") == h_nid)
                h_lbl = h_item.get("label", h_nid)[:28]
                h_knd = str(h_item.get("kind", "entity")).upper()
                h_dom = str(h_item.get("domain", "system")).upper()

                tt_lines = [
                    h_lbl,
                    f"Kind: {h_knd}  |  Links: {deg}",
                    f"Domain: {h_dom}",
                ]
                tt_h = len(tt_lines) * 16 + 10
                tt_w = max(len(l) for l in tt_lines) * 7.2 + 16

                self.kg_canvas.create_rectangle(
                    tt_x, tt_y, tt_x + tt_w, tt_y + tt_h,
                    fill=BG_CARD, outline=ACCENT_BLUE, width=2
                )
                for idx, line in enumerate(tt_lines):
                    col_l = FG_PRIMARY if idx == 0 else (ACCENT_YELLOW if idx == 1 else FG_SECONDARY)
                    font_l = ("Segoe UI", 8, "bold" if idx == 0 else "normal")
                    self.kg_canvas.create_text(
                        tt_x + 8, tt_y + 8 + idx * 16,
                        text=line, anchor=tk.W, font=font_l, fill=col_l
                    )

    def _find_node_at(self, x: float, y: float) -> str | None:
        """Intention: return the node (or web card in the top layer) under a screen point, or None."""
        w = max(self.kg_canvas.winfo_width(), 540)
        h = max(self.kg_canvas.winfo_height(), 460)
        cx, cy = w / 2.0, h / 2.0
        hit_r = max(14.0, 24.0 * self._kg_zoom)

        # 1. Check non-web entity nodes first
        for nid, (wx, wy) in self._kg_positions.items():
            if nid.startswith("web:"):
                continue
            sx = cx + (wx - cx) * self._kg_zoom + self._kg_pan_x
            sy = cy + (wy - cy) * self._kg_zoom + self._kg_pan_y
            if (x - sx) ** 2 + (y - sy) ** 2 <= hit_r ** 2:
                return nid

        # 2. Check web card bounding boxes in L1 Macro mode
        if self._kg_layer == 1 and not self._kg_focused_node and not self._kg_search:
            for w_key, (x1, y1, x2, y2) in self._kg_web_bounds.items():
                if x1 <= x <= x2 and y1 <= y <= y2:
                    return f"web:{w_key}"

        # 3. Check web nodes by hit_r fallback
        for nid, (wx, wy) in self._kg_positions.items():
            if nid.startswith("web:"):
                sx = cx + (wx - cx) * self._kg_zoom + self._kg_pan_x
                sy = cy + (wy - cy) * self._kg_zoom + self._kg_pan_y
                if (x - sx) ** 2 + (y - sy) ** 2 <= hit_r ** 2:
                    return nid

        return None

    def _on_canvas_click(self, event: Any) -> None:
        """Intention: click on the graph — a web card opens that web; a node is selected and grabbed for dragging; else pan."""
        nid = self._find_node_at(event.x, event.y)
        if nid:
            if nid.startswith("web:"):
                w_key = nid.replace("web:", "")
                self._kg_selected_web = w_key
                self._kg_selected_node = nid
                self._set_kg_layer(2)
                self._inspect_node(nid)
                return

            self._kg_selected_node = nid
            self._kg_dragged_node = nid
            self._kg_panning = False
            w = max(self.kg_canvas.winfo_width(), 540)
            h = max(self.kg_canvas.winfo_height(), 460)
            cx, cy = w / 2.0, h / 2.0
            wx, wy = self._kg_positions[nid]
            m_wx = cx + (event.x - cx - self._kg_pan_x) / self._kg_zoom
            m_wy = cy + (event.y - cy - self._kg_pan_y) / self._kg_zoom
            self._kg_drag_offset = (m_wx - wx, m_wy - wy)
            self._inspect_node(nid)
            self._redraw_kg_canvas()
        else:
            self._kg_dragged_node = None
            self._kg_panning = True
            self._kg_pan_start = (event.x - self._kg_pan_x, event.y - self._kg_pan_y)
            self._redraw_kg_canvas()

    def _on_canvas_double_click(self, event: Any) -> None:
        """Intention: double click — on a web card open that web, on a node focus its neighbourhood."""
        nid = self._find_node_at(event.x, event.y)
        if nid:
            if nid.startswith("web:"):
                w_key = nid.replace("web:", "")
                self._kg_selected_web = w_key
                self._set_kg_layer(2)
            else:
                self._focus_subgraph(nid)

    def _on_canvas_drag(self, event: Any) -> None:
        """Intention: while the mouse is held, move the grabbed node, or pan the whole view if no node is held."""
        if self._kg_dragged_node and self._kg_dragged_node in self._kg_positions:
            w = max(self.kg_canvas.winfo_width(), 540)
            h = max(self.kg_canvas.winfo_height(), 460)
            cx, cy = w / 2.0, h / 2.0
            ox, oy = self._kg_drag_offset
            m_wx = cx + (event.x - cx - self._kg_pan_x) / self._kg_zoom
            m_wy = cy + (event.y - cy - self._kg_pan_y) / self._kg_zoom
            self._kg_positions[self._kg_dragged_node] = (m_wx - ox, m_wy - oy)
            self._redraw_kg_canvas()
        elif self._kg_panning:
            start_x, start_y = self._kg_pan_start
            self._kg_pan_x = event.x - start_x
            self._kg_pan_y = event.y - start_y
            self._redraw_kg_canvas()

    def _on_canvas_release(self, event: Any) -> None:
        """Intention: mouse released — stop dragging a node and stop panning."""
        self._kg_dragged_node = None
        self._kg_panning = False

    def _inspect_node(self, node_id: str) -> None:
        """Intention: fill the inspector panel (title, kind, definition, sureness, details, connections) for a node or web."""
        if node_id.startswith("web:"):
            from warp2.ui.theme import WEB_TITLES, WEB_DESCRIPTIONS
            w_key = node_id.replace("web:", "")
            web_growth = self._kg_data.get("web_growth", {})
            w_info = web_growth.get(w_key, {})
            title = WEB_TITLES.get(w_key, w_key.title())
            defn = WEB_DESCRIPTIONS.get(w_key, f"Knowledge web lens: {w_key}")
            self.kg_inspect_title.configure(text=title[:36])
            self.kg_inspect_id.configure(text=node_id)
            self.kg_inspect_domain.configure(text="[OVERARCHING WEB]")
            self.kg_inspect_kind.configure(text="[WEB]", fg=NODE_WEB)
            self.kg_inspect_def.configure(text=defn)
            # Intention: A WEB HAS NO MEASURED SURENESS (2026-09-20). It
            # used to read a full bar and "1000 / 1000", which was written
            # into the code and measured nothing.
            self.kg_inspect_conf_bar["value"] = 0
            self.kg_inspect_conf_lbl.configure(text="not measured")
            w_rate = w_info.get("growth_rate")
            w_new = int(w_info.get("new_today", 0) or 0)
            dt_lines = [
                f"🕸️ Web Lens: {title}",
                f"📊 Live Facts: {w_info.get('fact_count', 0):,} ({w_info.get('share_pct', 0.0)}% of all facts)",
                ("⚡ Growth: not measured" if w_rate is None
                 else f"⚡ Growth: +{w_rate}% in a day ({w_new:,} new)"),
                f"🧰 Filled by: {w_info.get('fed_by', 'not said')}",
            ]
            nodes = self._kg_data.get("nodes", [])
            matched = next((n for n in nodes if n.get("id") == node_id), None)
            details = matched.get("details", {}) if matched else {}
            allowed_types = details.get("allowed_types", [])
            if not allowed_types:
                webs_list = self._kg_data.get("webs", [])
                for wb in webs_list:
                    if wb.get("name") == w_key:
                        allowed_types = wb.get("allowed_types", [])
                        break
            if allowed_types:
                dt_lines.append(f"🕸️ Governed Types: {', '.join(allowed_types)}")

            anchors = w_info.get("anchors", [])
            if anchors:
                dt_lines.append(f"⭐ Key Anchors: {', '.join(anchors)}")
            self.kg_inspect_details.configure(text="\n".join(dt_lines))
            self.tree_kg_inspect_connections.delete(*self.tree_kg_inspect_connections.get_children())
            self.tree_kg_inspect_history.delete(*self.tree_kg_inspect_history.get_children())
            return

        nodes = self._kg_data.get("nodes", [])
        matched = next((n for n in nodes if n.get("id") == node_id), None)
        if not matched:
            # Intention: a node the graph does not hold is said to be
            # unknown, not described as an entity of the system domain with
            # a made-up definition (2026-09-20).
            matched = {
                "id": node_id,
                "label": node_id.rsplit("/", 1)[-1],
                "kind": "unknown",
                "domain": "unknown",
                "definition": "not in the graph",
                "details": {},
            }

        label = matched.get("label", node_id)
        kind = str(matched.get("kind") or "unknown").upper()
        domain = str(matched.get("domain") or "unknown").upper()
        defn = matched.get("definition") or "no definition recorded"
        details = matched.get("details", {})

        self.kg_inspect_title.configure(text=label[:36])
        self.kg_inspect_id.configure(text=node_id)
        self.kg_inspect_domain.configure(text=f"[{domain}]")

        if kind == "ALTERNATIVE":
            kind_color = NODE_ALTERNATIVE
        elif kind in ("AREA", "PROJECT"):
            kind_color = NODE_AREA
        elif kind == "COMPONENT":
            kind_color = NODE_COMPONENT
        elif kind == "FINDING":
            kind_color = NODE_FINDING
        elif kind == "RECIPE":
            kind_color = NODE_RECIPE
        elif kind in ("COMPOSITE_RECIPE", "COMPOSITE_SKILL", "COMPOSITE"):
            kind_color = NODE_COMPOSITE
        elif kind in ("POINT", "PHRASE"):
            kind_color = NODE_POINT
        elif kind == "SKILL":
            kind_color = NODE_SKILL
        elif kind == "PROOF":
            kind_color = NODE_PROOF
        elif kind == "PROBLEM":
            kind_color = NODE_PROBLEM
        elif kind == "GAME":
            kind_color = NODE_GAME
        elif kind == "LOGIC":
            kind_color = NODE_LOGIC
        elif kind == "WEB":
            kind_color = NODE_WEB
        elif kind == "EVAL":
            kind_color = NODE_EVAL
        else:
            kind_color = ACCENT_BLUE

        self.kg_inspect_kind.configure(text=f"[{kind}]", fg=kind_color)
        self.kg_inspect_def.configure(text=defn)

        # Confidence bar
        # Intention: NOTHING IS SHOWN AS 700 BECAUSE NOTHING WAS RECORDED
        # (2026-09-20). An entity with no stored sureness says so.
        conf = details.get("confidence")
        self.kg_inspect_conf_bar["value"] = 0 if conf is None else max(0, min(100, conf / 10.0))
        self.kg_inspect_conf_lbl.configure(text="not measured" if conf is None else f"{conf} / 1000")

        # Specific details string
        dt_lines = []
        if details.get("composite"):
            dt_lines.append("⚙️ Category: Higher-Order Composite")
        if details.get("composes"):
            dt_lines.append(f"🔗 Composes: {details['composes']}")
        if details.get("composed_of"):
            dt_lines.append(f"🧩 Composed of: {details['composed_of']}")
        if details.get("source_url"):
            dt_lines.append(f"🌐 Source: {details['source_url']}")
        if details.get("alternative_to"):
            dt_lines.append(f"⚡ Alternative to: {details['alternative_to']}")
        if details.get("from_file"):
            dt_lines.append(f"📄 Module: {details['from_file']}")
        if details.get("proved_by"):
            dt_lines.append(f"✓ Proved by: {details['proved_by']}")
        if details.get("served"):
            dt_lines.append(f"📊 Offered: {details.get('offered', 0)} | Served: {details.get('served', 0)}")
        if details.get("occurrences"):
            dt_lines.append(f"🏷️ Overgraph coverage: {details['occurrences']} facts")
        if details.get("intention"):
            dt_lines.append(f"🎯 Intention: {details['intention']}")
        if details.get("decided_by"):
            dt_lines.append(f"⚡ Decided by: {details['decided_by']}")
        if details.get("entrypoint"):
            dt_lines.append(f"🏁 Entrypoint: {details['entrypoint']}")
        if details.get("tested"):
            dt_lines.append(f"📊 Tested: {details['tested']} | Passes: {details.get('passes', 0)}")
        if details.get("level"):
            dt_lines.append(f"🏆 Mastery Level: {str(details['level']).upper()} (Score: {details.get('score', '0.0')})")
        if details.get("learner"):
            dt_lines.append(f"👤 Learner: {details['learner']} | Skill: {details.get('skill', '')}")
        if details.get("in_a_row"):
            dt_lines.append(f"🔥 Passes in a row: {details['in_a_row']}")
        if details.get("tier"):
            dt_lines.append(f"🏷️ Hierarchy Tier: {str(details['tier']).upper()}")
        if details.get("hits"):
            dt_lines.append(f"⚡ Incident Occurrences: {details['hits']} hits")
        if details.get("remediation"):
            dt_lines.append(f"🛠️ Targeted Remediation: {details['remediation']}")
        if details.get("severity"):
            dt_lines.append(f"🚨 Severity: {str(details['severity']).upper()}")
        if details.get("win_rate"):
            dt_lines.append(f"🏆 Win Rate: {details['win_rate']} ({details.get('wins', 0)}/{details.get('runs', 0)} runs)")
        if "last_score" in details and details["last_score"] is not None:
            dt_lines.append(f"📊 Last Score: {details['last_score']}")
        if details.get("rules"):
            dt_lines.append(f"📜 Game Rules: {len(details['rules'])} defined constraints")
        if details.get("logic_tag"):
            lt = details["logic_tag"]
            dt_lines.append(f"⚖️ Flow Tag: {lt.get('type_name')} (temp={lt.get('temp')})")
            if lt.get("rule_id"):
                dt_lines.append(f"📜 Rule ID: {lt['rule_id']}")
        if details.get("allowed_types"):
            dt_lines.append(f"🕸️ Governed Types: {', '.join(details['allowed_types'])}")
        if details.get("allowed_relations"):
            dt_lines.append(f"🔗 Governed Relations: {', '.join(details['allowed_relations'])}")
        if details.get("traversal_direction"):
            dt_lines.append(f"🧭 Traversal: {details['traversal_direction']}")
        if "overall_score" in details:
            dt_lines.append(f"🧠 Eval Score: {details['overall_score']}")
        if "status" in details:
            dt_lines.append(f"📊 Eval Status: {details['status']}")
        if "strengths" in details:
            st = details["strengths"]
            dt_lines.append(f"💪 Strengths: {', '.join(st) if isinstance(st, list) else st}")
        if "weaknesses" in details:
            wk = details["weaknesses"]
            dt_lines.append(f"⚠️ Weaknesses: {', '.join(wk) if isinstance(wk, list) else wk}")
        if details.get("confirmed_at") or details.get("found_at"):
            ts = details.get("confirmed_at") or details.get("found_at")
            dt_lines.append(f"⏱️ Timestamp: {ts}")

        self.kg_inspect_details.configure(text="\n".join(dt_lines))

        # Query connections and history
        sub = self.snapshot_gatherer.get_entity_subgraph(node_id, depth=1)

        # Populate Connections Tree
        self.tree_kg_inspect_connections.delete(*self.tree_kg_inspect_connections.get_children())
        for out in sub.get("outbound", []):
            self.tree_kg_inspect_connections.insert(
                "", tk.END, values=("->", out["relation"], out["target"]), tags=(out["target"],)
            )
        for inb in sub.get("inbound", []):
            self.tree_kg_inspect_connections.insert(
                "", tk.END, values=("<-", inb["relation"], inb["source"]), tags=(inb["source"],)
            )

        # Populate Temporal History Tree
        self.tree_kg_inspect_history.delete(*self.tree_kg_inspect_history.get_children())
        for h in sub.get("history", []):
            self.tree_kg_inspect_history.insert(
                "", tk.END, values=(h["id"], h["relation"], h["attr"], h["value"], h["valid_from"][:10])
            )

    def _on_tree_select(self, tree: ttk.Treeview, event: Any) -> None:
        """Intention: shared handler for the graph's list views — select the picked node, inspect it, redraw."""
        sel = tree.selection()
        if not sel:
            return
        item_id = sel[0]
        tags = tree.item(item_id, "tags")
        if tags and tags[0]:
            node_id = tags[0]
        else:
            node_id = item_id
        self._kg_selected_node = node_id
        self._inspect_node(node_id)
        self._redraw_kg_canvas()

    def _on_connections_select(self, event: Any) -> None:
        """Intention: when a connection is picked in the inspector, move the inspector and selection to that node."""
        sel = self.tree_kg_inspect_connections.selection()
        if not sel:
            return
        tags = self.tree_kg_inspect_connections.item(sel[0], "tags")
        if tags:
            target_id = tags[0]
            self._kg_selected_node = target_id
            self._inspect_node(target_id)
            self._redraw_kg_canvas()

    def _refresh_kg(self, snapshot: dict[str, Any]) -> None:
        """Intention: take the graph part of a new snapshot — update counts, lists and webs — then redraw the graph."""
        kg_data = snapshot.get("kg")
        if not kg_data:
            return
        self._kg_data = kg_data

        # 1. Update metric counters
        total_facts = kg_data.get("total_facts", 0)
        total_hist = kg_data.get("total_historical", total_facts)
        concepts = kg_data.get("concepts", [])
        alts = kg_data.get("alternatives", [])
        areas = kg_data.get("areas", [])
        findings = kg_data.get("findings", [])
        recipes = kg_data.get("recipes", [])
        points = kg_data.get("points", [])
        skills = kg_data.get("skills", [])
        proofs = kg_data.get("proofs", [])
        problems = kg_data.get("problems", [])
        games = kg_data.get("games", [])
        logic_tags = kg_data.get("logic_tags", [])
        webs = kg_data.get("webs", [])
        evals = kg_data.get("evals", [])

        self.lbl_kg_total_facts.configure(
            text=f"Live Facts: {total_facts:,}  (Historical Replay: {total_hist:,})"
        )
        self.lbl_kg_concept_count.configure(
            text=f"Skills: {len(skills)} | Games: {len(games)} | Logic: {len(logic_tags)} | Webs: {len(webs)} | Problems: {len(problems)} | Concepts: {len(concepts)} | Recipes: {len(recipes)}"
        )

        web_growth = kg_data.get("web_growth", {})
        growth_rate = kg_data.get("growth_rate")
        new_today = int(kg_data.get("velocity_today", 0) or 0)
        # Intention: every number here is counted (2026-09-20). The badge
        # used to read "9 WEBS ONLINE · +14.2% GROWTH · 890 PROVEN THEOREMS"
        # with the webs, the rate and the theorems all written into the
        # code. Andrew: "we need to make sure all of it is real and correct".
        grown = "growth not measured" if growth_rate is None else f"+{growth_rate}% in a day"
        if hasattr(self, "lbl_kg_growth_badge"):
            self.lbl_kg_growth_badge.configure(
                text=f"⚡ KNOWLEDGE: {len(web_growth)} webs · {grown} · "
                     f"{new_today:,} facts in the last day · {len(proofs)} proven"
            )

        # Update left directory: Overarching Webs
        if hasattr(self, "tree_kg_webs_dir") and web_growth:
            self.tree_kg_webs_dir.delete(*self.tree_kg_webs_dir.get_children())
            for w_key, w_info in web_growth.items():
                title = w_info.get("title", w_key.title())
                icon = w_info.get("icon", "🕸️")
                cnt = w_info.get("fact_count", 0)
                pct = w_info.get("share_pct", 0.0)
                rate = w_info.get("growth_rate")
                fresh = int(w_info.get("new_today", 0) or 0)
                said = "not measured" if rate is None else f"+{rate}% ({fresh:,})"
                self.tree_kg_webs_dir.insert(
                    "", tk.END, iid=f"web:{w_key}",
                    text=f"{icon} {title[:18]}",
                    values=(f"{cnt:,} ({pct}%)", said)
                )

        # Update left directory: High-Impact Anchors
        if hasattr(self, "tree_kg_anchors"):
            self.tree_kg_anchors.delete(*self.tree_kg_anchors.get_children())
            anchors_list = []
            for c in concepts[:4]:
                anchors_list.append((c.get("id"), c.get("name"), "Semantic"))
            for a in areas[:3]:
                anchors_list.append((a.get("id"), a.get("name"), "Structural"))
            for r in recipes[:3]:
                anchors_list.append((r.get("id"), r.get("name"), "Action"))
            for p in problems[:2]:
                anchors_list.append((p.get("id"), p.get("name"), "Problem"))
            for idx, (aid, aname, awb) in enumerate(anchors_list):
                if aid:
                    self.tree_kg_anchors.insert(
                        "", tk.END, iid=f"anc_{idx}_{aid}",
                        text=f"⭐ {aname[:20]}",
                        values=(awb,),
                        tags=(aid,)
                    )

        # 2. Update Relations Breakdown
        rels = kg_data.get("relations", {})
        if len(self.tree_kg_relations.get_children()) != len(rels):
            self.tree_kg_relations.delete(*self.tree_kg_relations.get_children())
            for r_name in sorted(rels.keys(), key=lambda k: rels[k], reverse=True):
                cnt = rels[r_name]
                desc = relation_description(r_name)
                self.tree_kg_relations.insert("", tk.END, values=(r_name, f"{cnt:,}", desc))

        # 3. Update Concepts & Alternatives Tree
        if len(self.tree_kg_concepts.get_children()) != len(concepts):
            self.tree_kg_concepts.delete(*self.tree_kg_concepts.get_children())
            for c in concepts:
                cid = c.get("id", "")
                cname = c.get("name", "")
                alt_to = c.get("alternative_to", "")
                kind_str = "Alternative" if alt_to else "Concept"
                conf = c.get("confidence")
                self.tree_kg_concepts.insert(
                    "", tk.END, iid=cid, values=(cname, kind_str, alt_to or "—",
                                                 "—" if conf is None else str(conf))
                )

        # 4. Update Architecture Tree
        if len(self.tree_kg_architecture.get_children()) != len(areas):
            self.tree_kg_architecture.delete(*self.tree_kg_architecture.get_children())
            for a in areas:
                aid = a.get("id", "")
                aname = a.get("name", "")
                aproj = a.get("project", "")
                deps = ", ".join(d.rsplit("/", 1)[-1] for d in a.get("dependencies", []))
                self.tree_kg_architecture.insert(
                    "", tk.END, iid=aid, values=(aname, aproj, deps or "—")
                )

        # 5. Update Research Findings Tree
        if len(self.tree_kg_findings.get_children()) != len(findings):
            self.tree_kg_findings.delete(*self.tree_kg_findings.get_children())
            for f in findings:
                fid = f.get("id", "")
                q = f.get("question") or fid
                conf = f.get("confidence")
                fat = f.get("found_at", "")[:10]
                self.tree_kg_findings.insert(
                    "", tk.END, iid=fid, values=(q[:40], "—" if conf is None else str(conf), fat)
                )

        # 6. Update Recipes Tree
        if len(self.tree_kg_recipes.get_children()) != len(recipes):
            self.tree_kg_recipes.delete(*self.tree_kg_recipes.get_children())
            for rc in recipes:
                rid = rc.get("id", "")
                rname = rc.get("name", "")
                is_comp = rc.get("composite") is True or "comp_" in rid
                disp_name = f"⚙️ {rname}" if is_comp else rname
                from_f = rc.get("from_file", "").rsplit("/", 1)[-1]
                srv = str(rc.get("served", 0))
                self.tree_kg_recipes.insert(
                    "", tk.END, iid=rid, values=(disp_name, from_f, srv)
                )

        # 7. Update Overgraph Points Tree
        if len(self.tree_kg_points.get_children()) != len(points):
            self.tree_kg_points.delete(*self.tree_kg_points.get_children())
            for p in points:
                pid = p.get("id", "")
                pname = p.get("name", "")
                pkind = p.get("kind", "point")
                occ = f"{p.get('occurrences', 0):,}"
                self.tree_kg_points.insert(
                    "", tk.END, iid=pid, values=(pname, pkind, occ)
                )

        # 7.5. Update Skills Tree
        if hasattr(self, "tree_kg_skills") and len(self.tree_kg_skills.get_children()) != len(skills):
            self.tree_kg_skills.delete(*self.tree_kg_skills.get_children())
            for sk in skills:
                sk_id = sk.get("id", "")
                sk_name = sk.get("name", "")
                is_comp = sk.get("composite") is True or "composite_" in sk_name
                disp_name = f"🧩 {sk_name}" if is_comp else sk_name
                sk_int = sk.get("intention", "")
                sk_dec = sk.get("decided_by") or "—"
                sk_tst = f"{sk.get('passes', 0)}/{sk.get('tested', 0)}"
                self.tree_kg_skills.insert(
                    "", tk.END, iid=sk_id, values=(disp_name, sk_int[:40], sk_dec, sk_tst)
                )

        # 7.8. Update Problems Tree
        problems = kg_data.get("problems", [])
        if hasattr(self, "tree_kg_problems") and len(self.tree_kg_problems.get_children()) != len(problems):
            self.tree_kg_problems.delete(*self.tree_kg_problems.get_children())
            for pr in problems:
                pr_id = pr.get("id", "")
                pr_name = pr.get("name", "")
                pr_tier = pr.get("tier", "")
                pr_hits = str(pr.get("hits", 0))
                pr_rem = pr.get("remediation", "")
                self.tree_kg_problems.insert(
                    "", tk.END, iid=pr_id, values=(pr_name, pr_tier, pr_hits, pr_rem)
                )

        # 7.9. Update Games Tree
        if hasattr(self, "tree_kg_games") and len(self.tree_kg_games.get_children()) != len(games):
            self.tree_kg_games.delete(*self.tree_kg_games.get_children())
            for gm in games:
                gid = gm.get("id", "")
                gname = gm.get("name", "")
                runs = str(gm.get("runs", 0))
                wrate = str(gm.get("win_rate", "—"))
                score = f"{gm.get('last_score', 0.0):.1f}"
                self.tree_kg_games.insert(
                    "", tk.END, iid=gid, values=(gname, runs, wrate, score)
                )

        # 7.10. Update Logic Web Tree
        if hasattr(self, "tree_kg_logic") and len(self.tree_kg_logic.get_children()) != len(logic_tags):
            self.tree_kg_logic.delete(*self.tree_kg_logic.get_children())
            for idx, lt in enumerate(logic_tags):
                src = lt.get("source", "")
                rel = lt.get("type_name", "")
                tgt = lt.get("target", "")
                temp = f"{lt.get('temp'):+.2f}" if lt.get("temp") is not None else "—"
                self.tree_kg_logic.insert(
                    "", tk.END, iid=f"logic_row_{idx}", values=(src, rel, tgt, temp), tags=(src,)
                )

        # 7.11. Update Webs Tree
        if hasattr(self, "tree_kg_webs") and len(self.tree_kg_webs.get_children()) != len(webs):
            self.tree_kg_webs.delete(*self.tree_kg_webs.get_children())
            for wb in webs:
                wid = f"web:{wb.get('name', '')}"
                wname = wb.get("name", "").title()
                types_str = ", ".join(wb.get("allowed_types", []))
                trav = wb.get("traversal_direction", "both")
                self.tree_kg_webs.insert(
                    "", tk.END, iid=wid, values=(wname, types_str, trav)
                )

        # 8. Redraw canvas if user is not actively dragging
        if self._kg_dragged_node is None:
            self._redraw_kg_canvas()

    def _build_problems_tab(self, parent: tk.Widget) -> None:
        """Construct the Problem Web & Error Taxonomy explorer tab."""
        top_bar = tk.Frame(parent, bg=BG_CARD, padx=8, pady=6)
        top_bar.pack(fill=tk.X, side=tk.TOP)

        lbl_title = tk.Label(
            top_bar, text="COMMON PROBLEM SYSTEM & ERROR TAXONOMY",
            font=("Segoe UI", 10, "bold"), fg=ACCENT_BLUE, bg=BG_CARD
        )
        lbl_title.pack(side=tk.LEFT, anchor=tk.W)

        self.lbl_pweb_incidents = tk.Label(
            top_bar, text="Total Recorded Incidents: 0",
            font=("Segoe UI", 9, "bold"), fg=ACCENT_GREEN, bg=BG_CARD
        )
        self.lbl_pweb_incidents.pack(side=tk.RIGHT, padx=4)

        # 4-Stage Remediation Pipeline Canvas HUD
        pipe_frame = tk.Frame(parent, bg=BG_CARD, padx=8, pady=2)
        pipe_frame.pack(fill=tk.X, side=tk.TOP, pady=(0, 4))

        self.canvas_pweb_pipeline = tk.Canvas(
            pipe_frame, height=28, bg=BG_DARK, highlightthickness=1, highlightbackground=BG_INPUT
        )
        self.canvas_pweb_pipeline.pack(fill=tk.X)

        # Main PanedWindow (Split into Hotspots Left, Taxonomy Tree Right)
        paned = ttk.PanedWindow(parent, orient=tk.HORIZONTAL)
        paned.pack(fill=tk.BOTH, expand=True, pady=(4, 6))

        # Left Pane: Hotspots
        left_frame = tk.Frame(paned, bg=BG_CARD, padx=6, pady=6)
        paned.add(left_frame, weight=3)

        lbl_hot = tk.Label(left_frame, text="⚡ RECURRING PROBLEM HOTSPOTS & DEFECTS",
                           font=("Segoe UI", 8, "bold"), fg=FG_SECONDARY, bg=BG_CARD, anchor=tk.W)
        lbl_hot.pack(fill=tk.X, pady=(0, 4))

        cols = ("name", "tier", "hits", "remediation")
        self.tree_pweb_hotspots = ttk.Treeview(left_frame, columns=cols, show="headings", height=10)
        self.tree_pweb_hotspots.heading("name", text="Problem Defect")
        self.tree_pweb_hotspots.heading("tier", text="Tier")
        self.tree_pweb_hotspots.heading("hits", text="Hits")
        self.tree_pweb_hotspots.heading("remediation", text="Targeted Remediation Batch")

        self.tree_pweb_hotspots.column("name", width=180, anchor=tk.W)
        self.tree_pweb_hotspots.column("tier", width=65, anchor=tk.CENTER)
        self.tree_pweb_hotspots.column("hits", width=50, anchor=tk.E)
        self.tree_pweb_hotspots.column("remediation", width=220, anchor=tk.W)

        self.tree_pweb_hotspots.tag_configure("sev_crit", foreground=SEV_CRITICAL)
        self.tree_pweb_hotspots.tag_configure("sev_maj", foreground=SEV_MAJOR)
        self.tree_pweb_hotspots.tag_configure("sev_min", foreground=SEV_MINOR)
        self.tree_pweb_hotspots.tag_configure("sev_cosm", foreground=SEV_COSMETIC)

        scr_hot = ttk.Scrollbar(left_frame, orient=tk.VERTICAL, command=self.tree_pweb_hotspots.yview)
        self.tree_pweb_hotspots.configure(yscroll=scr_hot.set)
        self.tree_pweb_hotspots.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scr_hot.pack(side=tk.RIGHT, fill=tk.Y)

        # Right Pane: Taxonomy Tree
        right_frame = tk.Frame(paned, bg=BG_CARD, padx=6, pady=6)
        paned.add(right_frame, weight=3)

        lbl_tree = tk.Label(right_frame, text="🌲 4-TIER PROBLEM TAXONOMY HIERARCHY",
                            font=("Segoe UI", 8, "bold"), fg=FG_SECONDARY, bg=BG_CARD, anchor=tk.W)
        lbl_tree.pack(fill=tk.X, pady=(0, 4))

        self.tree_pweb_tax = ttk.Treeview(right_frame, show="tree", height=10)
        scr_tax_y = ttk.Scrollbar(right_frame, orient=tk.VERTICAL, command=self.tree_pweb_tax.yview)
        self.tree_pweb_tax.configure(yscroll=scr_tax_y.set)
        self.tree_pweb_tax.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scr_tax_y.pack(side=tk.RIGHT, fill=tk.Y)

        # Bottom Frame: Live Diagnostic Inspector
        diag_frame = tk.LabelFrame(
            parent, text=" 🔍 LIVE PROBLEM SCANNER & DIAGNOSTIC INSPECTOR ",
            font=("Segoe UI", 8, "bold"), fg=ACCENT_BLUE, bg=BG_CARD, padx=8, pady=6
        )
        diag_frame.pack(fill=tk.X, side=tk.BOTTOM, pady=(4, 0))

        input_row = tk.Frame(diag_frame, bg=BG_CARD)
        input_row.pack(fill=tk.X)

        self.var_pweb_input = tk.StringVar(value="while True: x = 1")
        self.ent_pweb_input = tk.Entry(
            input_row, textvariable=self.var_pweb_input, font=("Consolas", 9),
            bg=BG_INPUT, fg=FG_PRIMARY, insertbackground=FG_PRIMARY, relief=tk.FLAT
        )
        self.ent_pweb_input.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 6))

        self.btn_pweb_check = tk.Button(
            input_row, text="Check / Diagnose", font=("Segoe UI", 8, "bold"),
            bg=BG_INPUT, fg=FG_PRIMARY, activebackground=ACCENT_BLUE, activeforeground=BG_DARK,
            padx=10, pady=2, relief=tk.FLAT, cursor="hand2", command=self._on_pweb_check_clicked
        )
        self.btn_pweb_check.pack(side=tk.RIGHT)

        self.lbl_pweb_diag_result = tk.Label(
            diag_frame, text="Ready to diagnose code or error strings.",
            font=("Consolas", 8), fg=FG_SECONDARY, bg=BG_CARD, anchor=tk.W, justify=tk.LEFT
        )
        self.lbl_pweb_diag_result.pack(fill=tk.X, pady=(4, 0))

    def _draw_pweb_pipeline_canvas(self, pweb_data: dict) -> None:
        """Render 4-stage visual remediation pipeline indicator (Detected -> Classified -> Patch -> Gate)."""
        if not hasattr(self, "canvas_pweb_pipeline"):
            return
        c = self.canvas_pweb_pipeline
        c.delete("all")
        w = max(c.winfo_width(), 600)
        h = max(c.winfo_height(), 28)

        total_incidents = int(pweb_data.get("total_incidents", 0))
        hotspots = pweb_data.get("hotspots", [])
        num_hotspots = len(hotspots)
        remediations = sum(1 for h in hotspots if h.get("remediation_batch"))

        stages = [
            ("1. DETECTED", f"{total_incidents} Faults", OUTCOME_HALT if total_incidents > 0 else OUTCOME_SUCCESS),
            ("2. CLASSIFIED", f"{num_hotspots} Hotspots", PRIORITY_P1 if num_hotspots > 0 else OUTCOME_SUCCESS),
            # Intention: stage 3 counts hotspots that have a SUGGESTED
            # batch — none has been applied — and stage 4 used to claim "0
            # Regressions", which nothing counts (2026-09-20).
            ("3. PATCH SUGGESTED", f"{remediations} suggested", ACCENT_BLUE if remediations > 0 else FG_SECONDARY),
            ("4. GATE PROOF", "regressions not counted", FG_SECONDARY),
        ]

        num_s = len(stages)
        stage_w = (w - 20) / num_s
        for i, (stitle, ssub, scol) in enumerate(stages):
            sx0 = 10 + i * stage_w
            sx1 = sx0 + stage_w - 10
            sy0 = 3
            sy1 = h - 3

            c.create_rectangle(sx0, sy0, sx1, sy1, fill=BG_CARD, outline=scol, width=1)
            c.create_oval(sx0 + 6, h // 2 - 3, sx0 + 12, h // 2 + 3, fill=scol, outline="")
            c.create_text(sx0 + 18, h // 2 - 5, text=stitle, fill=FG_PRIMARY, font=("Segoe UI", 7, "bold"), anchor=tk.W)
            c.create_text(sx0 + 18, h // 2 + 6, text=ssub, fill=scol, font=("Segoe UI", 7), anchor=tk.W)

            if i < num_s - 1:
                ax = sx1 + 5
                ay = h // 2
                c.create_line(ax - 2, ay - 3, ax + 2, ay, fill=FG_SECONDARY, width=1)
                c.create_line(ax - 2, ay + 3, ax + 2, ay, fill=FG_SECONDARY, width=1)

    def _on_pweb_check_clicked(self) -> None:
        """Run diagnosis on input code or error message and show classification path."""
        text = self.var_pweb_input.get().strip()
        if not text:
            self.lbl_pweb_diag_result.configure(text="Please enter an error message or code snippet.", fg=ACCENT_YELLOW)
            return
        try:
            from warp2.store.problem_web import ProblemWeb
            pweb = ProblemWeb()
            findings = pweb.diagnose_code(text)
            direct_class = pweb.classify(text)
            if direct_class["node_id"] != "problem:syntax:grammar:invalid_syntax_generic" and (
                len(findings) == 1 and findings[0]["node_id"] == "problem:syntax:grammar:invalid_syntax_generic"
            ):
                findings = [direct_class]

            lines = []
            for f in findings[:2]:
                lines.append(f"Category: {f['path']} | Name: {f['name']} ({f['tier']}) | Severity: {f.get('severity', 'none').upper()}")
                if f.get("remediation_batch") and f["remediation_batch"] != "none":
                    lines.append(f"Fix: {f['remediation_batch']} — {f.get('description', '')}")
            self.lbl_pweb_diag_result.configure(text="\n".join(lines), fg=ACCENT_GREEN if findings[0]["node_id"] == "clean" else ACCENT_YELLOW)
        except Exception as err:
            self.lbl_pweb_diag_result.configure(text=f"Check failed: {err}", fg=ACCENT_RED)

    def _populate_pweb_tree(self, root_or_pillars: Any) -> None:
        """Populate the Problem Web hierarchy tree."""
        self.tree_pweb_tax.delete(*self.tree_pweb_tax.get_children())
        if not root_or_pillars:
            return

        def _insert_node(parent_id: str, node: dict[str, Any]) -> None:
            """Intention: add one problem-web node and all its children to the tree, root and pillar rows open."""
            occ = node.get("occurrences", 0)
            count_str = f" [{occ}]" if occ > 0 else ""
            label = f"{node.get('name', '')} ({node.get('tier', '')}){count_str}"
            node_id = self.tree_pweb_tax.insert(parent_id, tk.END, text=label, open=(node.get("tier") in ("root", "pillar")))
            for child in node.get("children", []):
                _insert_node(node_id, child)

        if isinstance(root_or_pillars, dict):
            _insert_node("", root_or_pillars)
        elif isinstance(root_or_pillars, list):
            for p in root_or_pillars:
                _insert_node("", p)

    def _on_stop_clicked(self) -> None:
        """Emergency Stop button clicked."""
        # Intention (2026-10-09, check F3): a kill, like ALL_STOP.bat — the flag,
        # then every process this system owns (warp2/record/all_stop.py).
        from warp2.record.all_stop import halt as all_stop
        all_stop(self.state_dir, "Emergency halt triggered from GUI Cockpit")
        self._refresh()

    def _on_resume_clicked(self) -> None:
        """Lift every stop mirror and request the workspace runner."""
        from warp2.ui.runner import start
        self.stop.clear()
        try:
            start(self.root_dir, self.state_dir)
            self.status_lbl.configure(text="● runner requested", fg=ACCENT_YELLOW)
        except OSError as exc:
            self.status_lbl.configure(text=f"Could not start runner: {exc}", fg=ACCENT_RED)

    def _schedule_refresh(self) -> None:
        """Intention: the paint loop — repaint, show any paint error in the footer, and run again unless closing."""
        try:
            self._refresh()
        except Exception as exc:
            self._painted = None
            self.footer.configure(text=f"Display update failed: {type(exc).__name__}: {exc}")
        finally:
            if not self._closing:
                self.tk_root.after(PAINT_MS, self._schedule_refresh)


    # -- RAPTOR-Style Visual Flowchart System Map ---------------------------

    def _build_overview_tab(self, parent: tk.Widget) -> None:
        """Construct the authentic RAPTOR Flowchart Programming Environment & System Map."""
        from projects.warp_overview_maps.raptor_workspace import RAPTORWorkspace

        self.raptor_workspace = RAPTORWorkspace(
            parent,
            root_dir=self.root_dir,
            state_dir=self.state_dir,
            theme="classic",
            on_run_click=self._on_resume_clicked,
            on_stop_click=self._on_stop_clicked,
        )
        self.raptor_workspace.pack(fill=tk.BOTH, expand=True)

        # Aliases for backward compatibility with existing tests and telemetry callers
        self.raptor_canvas = self.raptor_workspace.canvas
        self.flowchart_renderer = self.raptor_workspace.renderer
        self._pipeline_graph = self.raptor_workspace.pipeline_graph
        self._subsystems_graph = self.raptor_workspace.subsystems_graph
        self._flowchart_mode = self.raptor_workspace._flowchart_mode
        self.lbl_insp_title = self.raptor_workspace.lbl_insp_title
        self.lbl_insp_type = self.raptor_workspace.lbl_insp_type
        self.lbl_insp_status = self.raptor_workspace.lbl_insp_status
        self.lbl_insp_desc = self.raptor_workspace.lbl_insp_desc
        self.insp_details_text = self.raptor_workspace.insp_details_text
        self.overview_text = self.raptor_workspace.overview_text
        self.lbl_flowchart_status = self.raptor_workspace.lbl_flowchart_status

    def _switch_flowchart_mode(self, mode: str) -> None:
        """Switch between Execution Pipeline, Subsystems architecture, and Code Pseudocode."""
        self._flowchart_mode = mode
        if hasattr(self, "raptor_workspace") and self.raptor_workspace:
            self.raptor_workspace.switch_mode(mode)

    def zoom_to_flowchart_node(self, node_id: str) -> None:
        """Zoom directly into an individual node on the flowchart."""
        if hasattr(self, "raptor_workspace") and self.raptor_workspace:
            self.raptor_workspace.zoom_to_node(node_id)

    def _refresh_flowchart_live_state(self, snapshot: dict) -> None:
        """Update live execution indicator and active stage in RAPTOR flowchart."""
        if hasattr(self, "raptor_workspace") and self.raptor_workspace:
            self.raptor_workspace.refresh_live_state(snapshot)

    def _refresh(self, initial: bool = False) -> None:
        # Intention: paint what the reader last brought back. Before the first
        # reading lands there is nothing true to show, and saying so is better
        # than showing zeroes that look like a machine which has done nothing.
        """Intention: paint the last snapshot the reader brought back onto every card, banner and tab; skip if unchanged."""
        snapshot = self._latest
        if snapshot is None:
            self.status_lbl.configure(text="● reading the record…", fg=ACCENT_YELLOW)
            return
        # Intention: NOTHING NEW, NOTHING REPAINTED. Every table, canvas and
        # text was cleared and refilled every second whether or not anything
        # had moved, which is most of what made the cockpit crawl.
        if snapshot is self._painted and not initial:
            return

        # Adaptive Threat Salience Engine Evaluation
        salience_level, threats, rec_tools = self.adaptive_engine.evaluate(snapshot)
        if threats:
            top_threat = threats[0]
            if not self._active_threat or self._active_threat.title != top_threat.title:
                self._threat_dismissed = False
            self._active_threat = top_threat
        else:
            self._active_threat = None
            self._threat_dismissed = False

        # Manage Adaptive Escalation Banner (Dynamic Salience)
        if (
            self.environment_profile.adaptive_escalation_enabled
            and salience_level != SalienceLevel.NOMINAL
            and not self._threat_dismissed
            and self._active_threat
        ):
            if salience_level == SalienceLevel.CRITICAL:
                banner_bg = "#450A0A"
                banner_fg = "#FCA5A5"
                badge_bg = SALIENCE_CRITICAL
                badge_text = "🚨 CRITICAL THREAT"
            elif salience_level == SalienceLevel.WARNING:
                banner_bg = "#431407"
                banner_fg = "#FED7AA"
                badge_bg = SALIENCE_WARNING
                badge_text = "⚠️ WARNING ANOMALY"
            else:  # ADVISORY
                banner_bg = "#422006"
                banner_fg = "#FEF08A"
                badge_bg = SALIENCE_ADVISORY
                badge_text = "💡 ADVISORY NOTICE"

            if hasattr(self, "frame_escalation_banner"):
                self.frame_escalation_banner.configure(bg=banner_bg, highlightbackground=badge_bg)
                self.lbl_escalation_badge.configure(text=badge_text, bg=badge_bg, fg=BG_DARK)
                self.lbl_escalation_text.configure(
                    text=f"[{self._active_threat.subsystem.upper()}] {self._active_threat.title} — {self._active_threat.description}",
                    bg=banner_bg,
                    fg=banner_fg,
                )
                self.btn_escalation_action.configure(
                    text=self._active_threat.remediation_label,
                    bg=BG_INPUT,
                    fg=FG_PRIMARY,
                )
                if self.frame_escalation_banner.winfo_manager() != "pack":
                    if hasattr(self, "notebook"):
                        self.frame_escalation_banner.pack(fill=tk.X, padx=16, pady=(0, 6), before=self.notebook)
                    else:
                        self.frame_escalation_banner.pack(fill=tk.X, padx=16, pady=(0, 6))
        else:
            if hasattr(self, "frame_escalation_banner") and self.frame_escalation_banner.winfo_manager() == "pack":
                self.frame_escalation_banner.pack_forget()

        # Update Situational Micro-Systems Shelf recommendations
        if hasattr(self, "_micro_buttons"):
            for mid, btn in self._micro_buttons.items():
                if mid in rec_tools:
                    btn.configure(bg="#0369A1", fg="#FFFFFF")
                else:
                    btn.configure(bg=BG_INPUT, fg=FG_PRIMARY)

        # 1. Update Status & Stop State
        halted = snapshot.get("halted", False)
        if halted:
            self.status_lbl.configure(
                text=f"🛑 ALL_STOP RAISED: {snapshot.get('halted_why', 'Halted')}",
                fg=ACCENT_RED
            )
            self.btn_stop.configure(bg="#991B1B", relief=tk.SUNKEN)
        else:
            running = snapshot.get("worker_running", False)
            self.status_lbl.configure(text="● WORKER RUNNING" if running else "● WORKER STOPPED",
                                      fg=ACCENT_GREEN if running else ACCENT_YELLOW)
            self.btn_stop.configure(bg=STOP_RED, relief=tk.RAISED)

        # 2. Update Metric Cards
        ledger = snapshot.get("ledger", {})
        done = ledger.get("done", 0)
        open_cnt = ledger.get("open", 0)
        sunk = ledger.get("sunk", 0)
        total = ledger.get("total", 0)
        share_done = ledger.get("share_done", 0.0)

        self.card_ledger._val_label.configure(text=f"{done} Done / {open_cnt} Open / {sunk} Sunk")  # type: ignore
        self.card_progress._val_label.configure(text=f"{share_done:.1%} Completed")  # type: ignore

        self.card_gate._val_label.configure(text=snapshot.get("gate", {}).get("status", "UNKNOWN"))
        models = snapshot.get("models", [])
        self.card_models._val_label.configure(text=f"{len(models)} Configured Models")  # type: ignore

        self.footer.configure(
            text=(f"WARP2 Sovereign System · Root: {snapshot.get('root')} · "
                  f"Last check: {snapshot.get('at')}"
                  + (f" · LAST READING FAILED: {self._trouble}" if self._trouble else ""))
        )

        # 3. Update Trajectory Table
        recent = snapshot.get("recent", [])
        self.tree_traj.delete(*self.tree_traj.get_children())
        for row in recent:
            ts = row.get("timestamp", "")
            if "T" in ts:
                ts = ts.split("T")[1][:8]
            outcome = str(row.get("outcome", "")).lower()
            if outcome in ("success", "pass", "ok", "true"):
                tag = "success"
            elif outcome in ("halt", "fail", "error", "exception"):
                tag = "halt"
            elif outcome in ("defer", "retry", "warn"):
                tag = "defer"
            else:
                tag = "info"

            self.tree_traj.insert("", tk.END, values=(
                ts,
                row.get("verb", ""),
                row.get("target", ""),
                row.get("outcome", ""),
                "—" if row.get("score") is None else str(row.get("score")),
                "—" if row.get("seconds") is None else f"{row['seconds']:.2f}s",
            ), tags=(tag,))
        self._draw_traj_sparkline(recent)

        # 4. Update Models Table
        if initial or self._painted is None or models != self._painted.get("models") or halted != self._painted.get("halted"):
            self.tree_models.delete(*self.tree_models.get_children())
            for m in models:
                role = str(m.get("role", "worker"))
                self.tree_models.insert("", tk.END, values=(
                    m.get("name", ""),
                    role_title(role),
                    m.get("provider", "local"),
                    str(m.get("context_budget") or "—"),
                    "CONFIGURED" if not halted else "PAUSED",
                ))
        self._draw_model_context_bar(models)

        # 4a. Update Lens Web Equalizer Dials
        if hasattr(self, "tree_lens"):
            lens_profs = snapshot.get("lens_profiles", [])
            self.tree_lens.delete(*self.tree_lens.get_children())
            for lp in lens_profs:
                r = lp.get("readings", {})
                self.tree_lens.insert("", tk.END, values=(
                    lp.get("model", ""),
                    lp.get("task_kind", "").upper(),
                    str(r.get("near", "")),
                    str(r.get("wide", "")),
                    lp.get("favoured", ""),
                    str(lp.get("trials", 0)),
                ))
            self._draw_lens_eq_canvas(lens_profs)

        # 4b. Update Model Competence & Diagnosis
        if hasattr(self, "tree_competence"):
            comp_list = snapshot.get("model_analysis", [])
            self.tree_competence.delete(*self.tree_competence.get_children())
            for cp in comp_list:
                flaws = ", ".join(cp.get("signature_flaws", [])) or "none observed"
                s_rate = cp.get("success_rate")
                tag = ("" if s_rate is None else
                       "high_pass" if s_rate >= 0.8 else "med_pass" if s_rate >= 0.5 else "low_pass")
                self.tree_competence.insert("", tk.END, values=(
                    cp.get("model", ""),
                    str(cp.get("total_trials", 0)),
                    "not measured" if s_rate is None else f"{s_rate:.1%}",
                    "not measured" if cp.get("syntax_rate") is None else f"{cp['syntax_rate']:.1%}",
                    "not measured" if cp.get("gate_pass_rate") is None else f"{cp['gate_pass_rate']:.1%}",
                    flaws,
                ), tags=(tag,))

        # 5. Update Queue Table
        open_items = snapshot.get("open_items", [])
        self.tree_queue.delete(*self.tree_queue.get_children())
        for it in open_items:
            rank = float(it.get("rank", 0.0))
            tag = "p0" if rank >= 0.8 else ("p1" if rank >= 0.4 else "p2")
            self.tree_queue.insert("", tk.END, values=(
                it.get("item", ""),
                it.get("kind", ""),
                it.get("target", ""),
                f"{rank:.2f}",
            ), tags=(tag,))
        self._draw_queue_backlog_bar(ledger)

        # 6. Update Projects Table
        projects = snapshot.get("projects", [])
        if initial or self._painted is None or projects != self._painted.get("projects"):
            self.tree_proj.delete(*self.tree_proj.get_children())
            for p in projects:
                name = p.get("name", "")
                self.tree_proj.insert("", tk.END, values=(
                    name,
                    project_title(name),
                    str(p.get("python_files", 0)),
                    p.get("path", ""),
                ))
        self._draw_proj_mass_bar(projects)

        # 7. Update Knowledge Graph Tab
        self._refresh_kg(snapshot)
        try:
            self.make_tab.refresh()
        except Exception as exc:
            noted("warp2/ui/observer.py:ObserverWindow._refresh", exc)
        try:
            self.webs_tab.refresh()
        except Exception as exc:
            noted("warp2/ui/observer.py:ObserverWindow._refresh", exc)

        # 7b. Bird's-eye map: the same bounded snapshot, rendered for a person.
        # Detailed KG navigation remains below; this view answers what exists,
        # what is moving, and where the current work sits.
        self._refresh_flowchart_live_state(snapshot)
        if hasattr(self, "overview_text"):
            ledger = snapshot.get("ledger", {})
            lines = ["WARP2 SYSTEM MAP", "",
                     f"Root: {snapshot.get('root', '')}",
                     f"Running: {snapshot.get('worker_running', False)} | "
                     f"Stopped: {snapshot.get('halted', False)}",
                     f"Work: {ledger.get('done', 0)} done, {ledger.get('open', 0)} open, "
                     f"{ledger.get('sunk', 0)} set down", "",
                     "Projects:"]
            for p in snapshot.get("projects", []):
                lines.append(f"  {p.get('name', '')}: {p.get('python_files', 0)} files")
            lines += ["", "Open queue:"]
            for item in snapshot.get("open_items", [])[:20]:
                lines.append(f"  [{item.get('kind', '')}] {item.get('target', '')}")
            # The full code map is built by the reader thread when the source
            # changes (`_build_code_map`); here it is only shown.
            lines += ["", self._code_map or "building the code map…"]
            self.overview_text.configure(state=tk.NORMAL)
            self.overview_text.delete("1.0", tk.END)
            self.overview_text.insert("1.0", "\n".join(lines))
            self.overview_text.configure(state=tk.DISABLED)


        # 8. Update Problem Web Tab
        if hasattr(self, "tree_pweb_hotspots"):
            pweb_data = snapshot.get("problem_web", {})
            total_incidents = pweb_data.get("total_incidents", 0)
            self.lbl_pweb_incidents.configure(text=f"Total Recorded Incidents: {total_incidents}")

            # Update Hotspots
            hotspots = pweb_data.get("hotspots", [])
            self.tree_pweb_hotspots.delete(*self.tree_pweb_hotspots.get_children())
            for h in hotspots:
                tier = str(h.get("tier", "")).lower()
                hits = int(h.get("occurrences", 0))
                if hits >= 5 or tier in ("root", "pillar"):
                    tag = "sev_crit"
                elif hits >= 2 or tier == "base":
                    tag = "sev_maj"
                else:
                    tag = "sev_min"
                self.tree_pweb_hotspots.insert("", tk.END, values=(
                    h.get("name", ""),
                    h.get("tier", ""),
                    str(hits),
                    h.get("remediation_batch", ""),
                ), tags=(tag,))

            self._draw_pweb_pipeline_canvas(pweb_data)

            # Update Taxonomy Tree (seed once or if empty)
            if initial or self._painted is None or pweb_data != self._painted.get("problem_web"):
                self._populate_pweb_tree(pweb_data.get("root") or pweb_data.get("pillars", []))

        self._painted = snapshot


    def close(self) -> None:
        """Explicit clean shutdown of the window and reader thread."""
        self._closing = True
        try:
            self.tk_root.destroy()
        except Exception:  # Intention: the window may already be destroyed when closing; nothing is left to clean.
            pass

    def mainloop(self) -> None:
        """Start GUI event loop.

        Intention: the reader is a daemon thread, so it cannot hold the process
        open — but it is told to stop anyway when the window goes, because a
        thread that finds out by being killed is a thread nobody can reason
        about.
        """
        try:
            self.tk_root.mainloop()
        finally:
            self.close()


def launch_cockpit(root_dir: Path | str = ".", state_dir: Path | str | None = None) -> None:
    """Launch the standalone observer GUI cockpit."""
    root = Path(root_dir).resolve()
    state = Path(state_dir) if state_dir else root / "state"
    app = ObserverWindow(root, state)
    app.mainloop()


if __name__ == "__main__":
    target_root = sys.argv[1] if len(sys.argv) > 1 else "."
    target_state = sys.argv[2] if len(sys.argv) > 2 else None
    launch_cockpit(target_root, target_state)
