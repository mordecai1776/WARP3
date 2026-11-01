# Path: APEX/Holographic Input/src/holographic_input/desktop_gui.py
#
# Used by: cli.py, run.py
# Uses:    config.py, data.py, reports.py
#
# Description:
#   PySide6 desktop GUI for the holographic input test rig. Three tabs:
#   Controls (dataset status + train launcher + process log), Runs (table of all
#   completed and running experiments with encoder-mode colour coding), and
#   Graphs (per-run accuracy/loss curves plus a holographic vs baseline overlay
#   chart for direct comparison). Mirrors the sibling adaptive-layers-attention
#   desktop_gui.py in structure and style.
#
# User intention:
#   Andrew runs training experiments from the GUI without dropping to the CLI.
#   The central design concern is the encoder comparison: holographic and baseline
#   runs are colour-coded throughout, and the Graphs tab can overlay their
#   accuracy curves on a shared axis so the capacity difference is immediately
#   visible. The GUI launches training as a subprocess so the UI stays
#   responsive and the process log streams in live.

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

import pandas as pd

try:
    from PySide6.QtCharts import QChart, QChartView, QLineSeries, QValueAxis
    from PySide6.QtCore import QProcess, QProcessEnvironment, Qt, QTimer
    from PySide6.QtGui import QAction, QColor, QFont, QPainter, QPen
    from PySide6.QtWidgets import (
        QApplication,
        QComboBox,
        QFormLayout,
        QGroupBox,
        QHBoxLayout,
        QHeaderView,
        QLabel,
        QMainWindow,
        QMessageBox,
        QPlainTextEdit,
        QProgressBar,
        QPushButton,
        QScrollArea,
        QSizePolicy,
        QSplitter,
        QStatusBar,
        QTableWidget,
        QTableWidgetItem,
        QTabWidget,
        QVBoxLayout,
        QWidget,
    )
except ImportError as _err:  # pragma: no cover
    raise SystemExit(
        "PySide6 is required. Install with: pip install PySide6"
    ) from _err

from holographic_input.data import DATASETS, check_dataset_availability, list_dataset_statuses
from holographic_input.reports import load_metrics_frame, scan_run_summaries

# ---------------------------------------------------------------------------
# Root paths — two roots are needed because data is shared at the APEX level
# while runs, configs, and src live inside the Holographic Input project.
# ---------------------------------------------------------------------------
# PROJECT_ROOT: the "Holographic Input" project folder.
#   parents[2] of src/holographic_input/desktop_gui.py
#   → configs/, runs/, src/ all live here.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
# APEX_ROOT: the parent APEX folder shared by all sub-projects.
#   parents[3] of src/holographic_input/desktop_gui.py
APEX_ROOT = Path(__file__).resolve().parents[3]

# DATA_ROOT: resolved at import time by checking candidate locations in order.
# Intention: the data may live in APEX/data/ (canonical shared location) or
# still in the sibling project's own data/ folder if not yet moved. Checking
# both means the GUI works regardless of which layout the user has on disk.
def _resolve_data_root() -> Path:
    candidates = [
        APEX_ROOT / "data",                                          # canonical shared location
        APEX_ROOT / "Adaptive layers by attention" / "data",        # sibling project (common)
        PROJECT_ROOT / "data",                                       # project-local fallback
    ]
    for candidate in candidates:
        if candidate.is_dir() and any(candidate.iterdir()):
            return candidate
    # Nothing found — return canonical so new downloads land in the right place.
    return APEX_ROOT / "data" 

DATA_ROOT = _resolve_data_root()

# ---------------------------------------------------------------------------
# Colour tokens — consistent with adaptive-layers-attention GUI
# ---------------------------------------------------------------------------
CHART_COLORS = {
    "holo_train": "#2357a5",      # blue family — holographic train
    "holo_val":   "#5b9bd5",      # lighter blue — holographic val
    "base_train": "#147a56",      # green family — baseline train
    "base_val":   "#4db38a",      # lighter green — baseline val
    "loss":       "#c1501b",      # orange — loss curves
    "accent":     "#b85a00",
}

# Encoder mode → badge background colour
ENCODER_BG = {
    "holographic": "#1a3a6b",   # dark blue
    "baseline":    "#1a4a2e",   # dark green
}
ENCODER_FG = {
    "holographic": "#aad0ff",
    "baseline":    "#a0e8c0",
}


def _encoder_label(summary: dict[str, Any]) -> str:
    # Build a compact encoder label for table display.
    # Intention: the label surfaces the key experimental variable at a glance.
    mode = summary.get("encoder_mode", "?")
    dim = summary.get("holo_dim", 0)
    if mode == "holographic" and dim:
        return f"holo-{dim}"
    return mode


def _pct(value: float) -> str:
    # Format a [0,1] accuracy float as a percentage string.
    return f"{value * 100:.2f}%"


def _fmt_int(value: Any) -> str:
    try:
        return f"{int(value):,}"
    except (TypeError, ValueError):
        return str(value)


# ---------------------------------------------------------------------------
# Reusable chart widget
# ---------------------------------------------------------------------------

class MetricsChartView(QChartView):
    """Line-chart view with a QValueAxis pair. Call set_series() to populate.

    Intention: reused in the Graphs tab for accuracy and loss curves. The chart
    stores no data itself — it redraws from a DataFrame on each refresh so it
    stays in sync with live training runs.
    """

    def __init__(
        self,
        title: str,
        y_title: str,
        x_title: str = "Epoch",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(QChart(), parent)
        self._title = title
        self._y_title = y_title
        self._x_title = x_title
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setMinimumHeight(300)
        self.setRubberBand(QChartView.RubberBand.RectangleRubberBand)
        chart = self.chart()
        chart.setTitle(title)
        chart.legend().setVisible(True)
        chart.legend().setAlignment(Qt.AlignmentFlag.AlignBottom)
        chart.setBackgroundBrush(QColor("#ffffff"))
        chart.setPlotAreaBackgroundVisible(True)
        chart.setPlotAreaBackgroundBrush(QColor("#f8fafc"))

    def set_series(
        self,
        frame: pd.DataFrame,
        x_col: str,
        specs: list[tuple[str, str, str]],
    ) -> None:
        """Redraw chart from DataFrame.

        Args:
            frame: metrics DataFrame (one row per epoch).
            x_col: column to use as the x axis (typically "epoch").
            specs: list of (column_name, display_label, hex_color) triples.

        Intention: specs allow the caller to select exactly which columns to
        show and how to colour them, so the same chart class handles single-run
        and comparison (multi-run) views without branching.
        """
        chart = self.chart()
        chart.removeAllSeries()
        for axis in chart.axes():
            chart.removeAxis(axis)
        chart.setTitle(self._title)

        if frame.empty or x_col not in frame.columns:
            return

        available = [(col, lbl, clr) for col, lbl, clr in specs if col in frame.columns]
        if not available:
            return

        x_vals = frame[x_col].astype(float).tolist()
        y_min: float | None = None
        y_max: float | None = None
        series_list: list[QLineSeries] = []

        for col, lbl, clr in available:
            y_vals = frame[col].astype(float).tolist()
            series = QLineSeries()
            series.setName(lbl)
            series.setPointsVisible(len(x_vals) <= 60)
            pen = QPen(QColor(clr))
            pen.setWidth(2)
            series.setPen(pen)
            for x, y in zip(x_vals, y_vals):
                if pd.notna(x) and pd.notna(y):
                    series.append(float(x), float(y))
                    y_min = y if y_min is None else min(y_min, y)
                    y_max = y if y_max is None else max(y_max, y)
            if series.count() > 0:
                chart.addSeries(series)
                series_list.append(series)

        if not series_list:
            return

        valid_x = [v for v in x_vals if pd.notna(v)]
        ax_x = QValueAxis()
        ax_x.setTitleText(self._x_title)
        ax_x.setLabelFormat("%.0f")
        ax_x.setRange(float(min(valid_x)), float(max(valid_x)) if min(valid_x) != max(valid_x) else float(min(valid_x)) + 1.0)

        ax_y = QValueAxis()
        ax_y.setTitleText(self._y_title)
        if y_min is None or y_max is None:
            y_min, y_max = 0.0, 1.0
        elif y_min == y_max:
            pad = max(abs(y_max) * 0.1, 0.01)
            y_min -= pad
            y_max += pad
        else:
            pad = (y_max - y_min) * 0.1
            y_min -= pad
            y_max += pad
        ax_y.setRange(float(y_min), float(y_max))

        chart.addAxis(ax_x, Qt.AlignmentFlag.AlignBottom)
        chart.addAxis(ax_y, Qt.AlignmentFlag.AlignLeft)
        for s in series_list:
            s.attachAxis(ax_x)
            s.attachAxis(ax_y)


# ---------------------------------------------------------------------------
# Main window
# ---------------------------------------------------------------------------

class MainWindow(QMainWindow):
    """Three-tab GUI: Controls | Runs | Graphs.

    Intention: the window is the command centre for running holographic encoder
    experiments. The Controls tab launches training; the Runs tab shows what
    has been run; the Graphs tab makes the holographic vs baseline difference
    visible as overlaid accuracy curves so Andrew can immediately see whether
    the encoder hypothesis is being confirmed.
    """

    def __init__(self) -> None:
        super().__init__()
        # Active subprocess — one training run at a time.
        self._process: QProcess | None = None
        # Config file paths found in configs/ on startup.
        self._config_paths: list[Path] = []
        # Cached run summaries — refreshed by timer and on demand.
        self._run_summaries: list[dict[str, Any]] = []
        # Currently selected run for the Graphs tab (run_name string).
        self._selected_run_a: str | None = None   # primary (often holographic)
        self._selected_run_b: str | None = None   # comparison (often baseline)
        # Total epoch count for the active paired run (2 × per-run epochs).
        # Intention: drives the progress bar range — baseline runs first for
        # _epochs_per_run epochs, then holographic runs for the same count.
        self._total_epochs: int = 0
        self._epochs_per_run: int = 0
        # Run dirs that existed BEFORE the current launch — used to identify the
        # new baseline and holographic dirs created during this session.
        self._runs_before_launch: set[str] = set()
        # Ordered list of new run dirs for the current session (filled by _poll).
        self._current_run_dirs: list[Path] = []
        # Live metrics rows accumulated during the current training run.
        # Each entry is a dict with at least {epoch, val_accuracy, train_loss}.
        self._live_rows: list[dict[str, Any]] = []

        self.setWindowTitle("Holographic Input — Encoder Test Rig")
        self.resize(1400, 900)
        self.setStatusBar(QStatusBar(self))
        self._apply_styles()
        self._build_ui()
        self._build_menu()
        self._refresh_config_list()
        self._refresh_dataset_statuses()
        self._refresh_runs()

        # 1-second poll: stream live process output and refresh run table.
        self._poll_timer = QTimer(self)
        self._poll_timer.setInterval(1000)
        self._poll_timer.timeout.connect(self._poll)
        self._poll_timer.start()

    # ------------------------------------------------------------------
    # Stylesheet — mirrors adaptive-layers palette
    # ------------------------------------------------------------------

    def _apply_styles(self) -> None:
        # Intention: consistent dark-accent style across both projects so the
        # visual language is the same when switching between windows.
        self.setStyleSheet(
            """
            QMainWindow { background: #edf2f7; }
            QWidget { color: #1f2937; font-size: 13px; }
            QGroupBox {
                background: #ffffff;
                border: 1px solid #d7dfeb;
                border-radius: 14px;
                margin-top: 16px;
                padding: 14px;
                font-weight: 600;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 14px;
                padding: 0 6px;
                color: #243348;
            }
            QTabWidget::pane { border: none; background: transparent; }
            QTabBar::tab {
                background: #dbe5f0;
                color: #334155;
                padding: 10px 18px;
                border-radius: 10px;
                margin-right: 8px;
                min-width: 120px;
            }
            QTabBar::tab:selected { background: #2357a5; color: white; }
            QPushButton {
                background: #2357a5;
                color: white;
                border: none;
                border-radius: 10px;
                padding: 8px 14px;
                min-height: 18px;
            }
            QPushButton:hover { background: #1d4a8d; }
            QPushButton:disabled { background: #9fb5d8; color: #ecf1f8; }
            QPushButton[danger="true"] { background: #b91c1c; }
            QPushButton[danger="true"]:hover { background: #991b1b; }
            QComboBox, QLineEdit, QSpinBox {
                background: #fbfdff;
                border: 1px solid #ccd5e2;
                border-radius: 10px;
                padding: 6px;
            }
            QPlainTextEdit {
                background: #1a1f2e;
                color: #d4e0f0;
                font-family: monospace;
                font-size: 12px;
                border: 1px solid #ccd5e2;
                border-radius: 10px;
                padding: 10px;
            }
            QTableWidget {
                background: #fbfdff;
                border: 1px solid #ccd5e2;
                border-radius: 10px;
                gridline-color: #e2e8f0;
            }
            QHeaderView::section {
                background: #eff4fa;
                border: none;
                padding: 8px;
                font-weight: 600;
            }
            QLabel[class="muted"] { color: #526174; }
            QLabel[class="badge-holo"] {
                background: #1a3a6b;
                color: #aad0ff;
                border-radius: 6px;
                padding: 2px 8px;
            }
            QLabel[class="badge-base"] {
                background: #1a4a2e;
                color: #a0e8c0;
                border-radius: 6px;
                padding: 2px 8px;
            }
            """
        )

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        outer = QVBoxLayout(central)
        outer.setContentsMargins(18, 18, 18, 18)
        outer.setSpacing(12)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_controls_tab(), "Controls")
        self.tabs.addTab(self._build_runs_tab(), "Runs")
        self.tabs.addTab(self._build_graphs_tab(), "Graphs")
        outer.addWidget(self.tabs)

    def _build_menu(self) -> None:
        file_menu = self.menuBar().addMenu("File")
        refresh_action = QAction("Refresh All", self)
        refresh_action.triggered.connect(self._refresh_all)
        file_menu.addAction(refresh_action)
        file_menu.addSeparator()
        exit_action = QAction("Exit", self)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

    # ---- Controls tab ------------------------------------------------

    def _build_controls_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(12)
        layout.addWidget(self._build_dataset_group())
        layout.addWidget(self._build_train_group())
        layout.addWidget(self._build_log_group(), 1)
        return tab

    def _build_dataset_group(self) -> QGroupBox:
        group = QGroupBox("Datasets")
        layout = QVBoxLayout(group)

        btn_row = QHBoxLayout()
        btn_row.addWidget(QLabel("Download datasets before running experiments."))
        btn_row.addStretch(1)
        dl_btn = QPushButton("Download Selected")
        dl_btn.clicked.connect(self._download_dataset)
        refresh_btn = QPushButton("Refresh")
        refresh_btn.clicked.connect(self._refresh_dataset_statuses)
        btn_row.addWidget(dl_btn)
        btn_row.addWidget(refresh_btn)
        layout.addLayout(btn_row)

        # Dataset picker — used by the download button.
        ds_row = QHBoxLayout()
        ds_row.addWidget(QLabel("Dataset"))
        self.dataset_combo = QComboBox()
        for name in sorted(DATASETS.keys()):
            self.dataset_combo.addItem(name)
        ds_row.addWidget(self.dataset_combo)
        ds_row.addStretch(1)
        layout.addLayout(ds_row)

        # Status table: one row per known dataset.
        self.dataset_table = QTableWidget(0, 6)
        self.dataset_table.setHorizontalHeaderLabels(
            ["Dataset", "Ready", "Train", "Test", "Classes", "Image size"]
        )
        self.dataset_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.dataset_table.verticalHeader().setVisible(False)
        self.dataset_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.dataset_table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self.dataset_table.setAlternatingRowColors(True)
        self.dataset_table.setMaximumHeight(180)
        layout.addWidget(self.dataset_table)
        return group

    def _build_train_group(self) -> QGroupBox:
        group = QGroupBox("Train")
        layout = QVBoxLayout(group)

        # Config selector + launch/stop row.
        row = QHBoxLayout()
        row.addWidget(QLabel("Config"))
        self.config_combo = QComboBox()
        self.config_combo.setMinimumWidth(320)
        self.config_combo.currentIndexChanged.connect(self._on_config_selected)
        row.addWidget(self.config_combo, 1)

        self.encoder_badge = QLabel("—")
        self.encoder_badge.setMinimumWidth(120)
        self.encoder_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        row.addWidget(self.encoder_badge)

        self.launch_btn = QPushButton("Launch Training")
        self.launch_btn.clicked.connect(self._launch_training)
        self.stop_btn = QPushButton("Stop")
        self.stop_btn.setProperty("danger", "true")
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self._stop_training)
        row.addWidget(self.launch_btn)
        row.addWidget(self.stop_btn)
        layout.addLayout(row)

        # Live status cards.
        cards_row = QHBoxLayout()
        self._status_labels: dict[str, QLabel] = {}
        for key, title in [
            ("status", "Status"),
            ("encoder", "Encoder"),
            ("epoch", "Epoch"),
            ("val_acc", "Val Accuracy"),
            ("train_loss", "Train Loss"),
        ]:
            card = QGroupBox(title)
            card_layout = QVBoxLayout(card)
            lbl = QLabel("—")
            lbl.setWordWrap(True)
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            card_layout.addWidget(lbl)
            self._status_labels[key] = lbl
            cards_row.addWidget(card, 1)
        layout.addLayout(cards_row)

        # Epoch progress bar — range set to total_epochs on launch.
        # Intention: gives Andrew a continuous gradient sense of how far through
        # the run we are, not just a raw epoch number.
        self.epoch_progress = QProgressBar()
        self.epoch_progress.setRange(0, 100)
        self.epoch_progress.setValue(0)
        self.epoch_progress.setFormat("Epoch %v / %m")
        self.epoch_progress.setTextVisible(True)
        self.epoch_progress.setMinimumHeight(26)
        self.epoch_progress.setStyleSheet(
            """
            QProgressBar {
                border: 1px solid #ccd5e2;
                border-radius: 10px;
                background: #dbe5f0;
                text-align: center;
                color: #1f2937;
                font-weight: 600;
            }
            QProgressBar::chunk {
                border-radius: 10px;
                background: qlineargradient(
                    x1:0, y1:0, x2:1, y2:0,
                    stop:0 #2357a5, stop:1 #5b9bd5
                );
            }
            """
        )
        layout.addWidget(self.epoch_progress)

        # Live charts — val accuracy and train loss update every second during
        # training. Intention: smooth real-time feedback without leaving the
        # Controls tab. The charts grow from left to right as epochs complete.
        live_row = QHBoxLayout()
        self.live_acc_chart = MetricsChartView(
            title="Live — Val Accuracy",
            y_title="Accuracy",
            x_title="Epoch",
        )
        self.live_acc_chart.setMinimumHeight(200)
        self.live_loss_chart = MetricsChartView(
            title="Live — Train Loss",
            y_title="Loss",
            x_title="Epoch",
        )
        self.live_loss_chart.setMinimumHeight(200)
        live_row.addWidget(self.live_acc_chart, 1)
        live_row.addWidget(self.live_loss_chart, 1)
        layout.addLayout(live_row)
        return group

    def _build_log_group(self) -> QGroupBox:
        group = QGroupBox("Process Log")
        layout = QVBoxLayout(group)
        btn_row = QHBoxLayout()
        clear_btn = QPushButton("Clear")
        clear_btn.clicked.connect(lambda: self.log_output.clear())
        btn_row.addWidget(clear_btn)
        btn_row.addStretch(1)
        layout.addLayout(btn_row)
        self.log_output = QPlainTextEdit()
        self.log_output.setReadOnly(True)
        self.log_output.setPlaceholderText("Training output appears here.")
        layout.addWidget(self.log_output, 1)
        return group

    # ---- Runs tab ----------------------------------------------------

    def _build_runs_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(12)

        # Comparison summary strip.
        self.comparison_group = QGroupBox("Encoder Comparison Summary")
        cmp_layout = QFormLayout(self.comparison_group)
        self._cmp_labels: dict[str, QLabel] = {}
        for key, title in [
            ("best_holo", "Best Holographic Val Acc"),
            ("best_base", "Best Baseline Val Acc"),
            ("delta", "Δ (Holo − Base)"),
            ("holo_runs", "Holographic Runs"),
            ("base_runs", "Baseline Runs"),
        ]:
            lbl = QLabel("—")
            cmp_layout.addRow(title, lbl)
            self._cmp_labels[key] = lbl
        layout.addWidget(self.comparison_group)

        # Runs table.
        runs_group = QGroupBox("All Runs")
        runs_layout = QVBoxLayout(runs_group)
        btn_row = QHBoxLayout()
        refresh_btn = QPushButton("Refresh")
        refresh_btn.clicked.connect(self._refresh_runs)
        self.runs_filter_combo = QComboBox()
        self.runs_filter_combo.addItems(["All encoders", "holographic", "baseline"])
        self.runs_filter_combo.currentIndexChanged.connect(self._refresh_runs_table_display)
        btn_row.addWidget(QLabel("Filter"))
        btn_row.addWidget(self.runs_filter_combo)
        btn_row.addStretch(1)
        btn_row.addWidget(refresh_btn)
        wipe_btn = QPushButton("Wipe All Runs")
        wipe_btn.setProperty("danger", "true")
        wipe_btn.clicked.connect(self._wipe_runs)
        btn_row.addWidget(wipe_btn)
        runs_layout.addLayout(btn_row)

        self.runs_table = QTableWidget(0, 9)
        self.runs_table.setHorizontalHeaderLabels([
            "Run", "Encoder", "Dataset", "Best Val Acc", "Test Acc",
            "Best Epoch", "Params", "Active Nodes", "Status",
        ])
        self.runs_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.runs_table.verticalHeader().setVisible(False)
        self.runs_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.runs_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.runs_table.setAlternatingRowColors(True)
        self.runs_table.itemSelectionChanged.connect(self._on_run_selected_from_table)
        runs_layout.addWidget(self.runs_table, 1)
        layout.addWidget(runs_group, 1)
        return tab

    # ---- Graphs tab --------------------------------------------------

    def _build_graphs_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(12)

        # Run selectors for A/B comparison.
        selector_group = QGroupBox("Run Selection")
        sel_layout = QHBoxLayout(selector_group)

        sel_layout.addWidget(QLabel("Run A (primary)"))
        self.run_a_combo = QComboBox()
        self.run_a_combo.setMinimumWidth(280)
        self.run_a_combo.currentIndexChanged.connect(self._refresh_graphs)
        sel_layout.addWidget(self.run_a_combo, 1)

        sel_layout.addWidget(QLabel("Run B (compare)"))
        self.run_b_combo = QComboBox()
        self.run_b_combo.setMinimumWidth(280)
        self.run_b_combo.addItem("(none)", None)
        self.run_b_combo.currentIndexChanged.connect(self._refresh_graphs)
        sel_layout.addWidget(self.run_b_combo, 1)

        refresh_btn = QPushButton("Refresh")
        refresh_btn.clicked.connect(self._refresh_runs)
        sel_layout.addWidget(refresh_btn)
        layout.addWidget(selector_group)

        # Run summary cards for selected runs.
        self._graph_summary_labels: dict[str, QLabel] = {}
        summary_group = QGroupBox("Selected Run Summary")
        summary_form = QFormLayout(summary_group)
        for key, title in [
            ("run_name", "Run"),
            ("encoder", "Encoder"),
            ("dataset", "Dataset"),
            ("best_val", "Best Val Accuracy"),
            ("test_acc", "Test Accuracy"),
            ("params", "Parameters"),
            ("run_b", "Compare Run B"),
        ]:
            lbl = QLabel("—")
            summary_form.addRow(title, lbl)
            self._graph_summary_labels[key] = lbl
        layout.addWidget(summary_group)

        # Charts — accuracy and loss side by side.
        charts_splitter = QSplitter(Qt.Orientation.Horizontal)

        self.acc_chart = MetricsChartView(
            title="Validation Accuracy",
            y_title="Accuracy",
            x_title="Epoch",
        )
        charts_splitter.addWidget(self.acc_chart)

        self.loss_chart = MetricsChartView(
            title="Training Loss",
            y_title="Loss",
            x_title="Epoch",
        )
        charts_splitter.addWidget(self.loss_chart)

        layout.addWidget(charts_splitter, 1)
        return tab

    # ------------------------------------------------------------------
    # Data refresh helpers
    # ------------------------------------------------------------------

    def _refresh_all(self) -> None:
        # Refresh every panel in one shot — bound to File → Refresh All.
        self._refresh_config_list()
        self._refresh_dataset_statuses()
        self._refresh_runs()

    def _refresh_config_list(self) -> None:
        # Scan configs/ for TOML files and populate the config combo.
        # Intention: new config files appear automatically without restarting.
        configs_dir = PROJECT_ROOT / "configs"
        self._config_paths = sorted(configs_dir.glob("*.toml")) if configs_dir.exists() else []
        prev = self.config_combo.currentText()
        self.config_combo.blockSignals(True)
        self.config_combo.clear()
        for p in self._config_paths:
            self.config_combo.addItem(p.name, p)
        # Restore previous selection if it still exists.
        idx = self.config_combo.findText(prev)
        if idx >= 0:
            self.config_combo.setCurrentIndex(idx)
        self.config_combo.blockSignals(False)
        self._on_config_selected()

    def _on_config_selected(self) -> None:
        # Update the encoder badge when the config combo changes.
        # Reads the TOML file to check holographic.enabled without importing it
        # as a full config object, keeping the GUI responsive.
        path: Path | None = self.config_combo.currentData()
        if path is None or not path.exists():
            self.encoder_badge.setText("—")
            self.encoder_badge.setProperty("class", "")
            self.encoder_badge.setStyleSheet("")
            return
        try:
            text = path.read_text(encoding="utf-8")
            # Parse per-run epoch count. Paired experiment runs both modes so
            # the total is 2 × epochs — set both for progress bar tracking.
            m = re.search(r"^\s*epochs\s*=\s*(\d+)", text, re.MULTILINE)
            self._epochs_per_run = int(m.group(1)) if m else 0
            self._total_epochs = self._epochs_per_run * 2
        except OSError:
            self._epochs_per_run = 0
            self._total_epochs = 0
        # Pre-range the progress bar to the full paired-run total.
        if self._total_epochs > 0:
            self.epoch_progress.setRange(0, self._total_epochs)
            self.epoch_progress.setFormat(f"Epoch %v / {self._total_epochs} (both modes)")
        # Badge always shows "paired" — train command runs both regardless.
        self.encoder_badge.setText("baseline + holographic")
        self.encoder_badge.setStyleSheet(
            "background:#2c2060; color:#c8b4ff; border-radius:6px; padding:2px 8px;"
        )

    def _refresh_dataset_statuses(self) -> None:
        # Query the data module for every known dataset and update the table.
        # DatasetStatus fields: name, root, train_available, test_available,
        # available, message. DatasetSpec (via DATASETS dict) provides num_classes
        # and image_size. There is no .spec attribute on DatasetStatus.
        statuses = list_dataset_statuses(root=DATA_ROOT)
        self.dataset_table.setRowCount(0)
        for status in statuses:
            row = self.dataset_table.rowCount()
            self.dataset_table.insertRow(row)

            # Look up the spec for this dataset from the shared DATASETS dict.
            spec = DATASETS.get(status.name)

            def _tick(flag: bool) -> QTableWidgetItem:
                item = QTableWidgetItem("✓" if flag else "✗")
                item.setForeground(QColor("#16a34a") if flag else QColor("#dc2626"))
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                return item

            self.dataset_table.setItem(row, 0, QTableWidgetItem(status.name))
            self.dataset_table.setItem(row, 1, _tick(status.available))
            self.dataset_table.setItem(row, 2, _tick(status.train_available))
            self.dataset_table.setItem(row, 3, _tick(status.test_available))
            self.dataset_table.setItem(
                row, 4, QTableWidgetItem(str(spec.num_classes) if spec else "?")
            )
            self.dataset_table.setItem(
                row, 5,
                QTableWidgetItem(f"{spec.image_size}×{spec.image_size}" if spec else "?"),
            )

    def _refresh_runs(self) -> None:
        # Scan the runs/ directory and rebuild the runs table and graph selectors.
        runs_root = PROJECT_ROOT / "runs"
        self._run_summaries = scan_run_summaries(runs_root)
        self._refresh_runs_table_display()
        self._refresh_run_combos()
        self._refresh_comparison_summary()
        # If the graphs tab is visible, also refresh the charts.
        if self.tabs.currentIndex() == 2:
            self._refresh_graphs()

    def _refresh_runs_table_display(self) -> None:
        # Repopulate the runs table, respecting the active encoder filter.
        filter_text = self.runs_filter_combo.currentText()
        summaries = self._run_summaries
        if filter_text in ("holographic", "baseline"):
            summaries = [s for s in summaries if s.get("encoder_mode", "") == filter_text]

        self.runs_table.setRowCount(0)
        for s in summaries:
            row = self.runs_table.rowCount()
            self.runs_table.insertRow(row)

            encoder_mode = s.get("encoder_mode", "?")
            enc_label = _encoder_label(s)

            name_item = QTableWidgetItem(s.get("run_name", ""))
            enc_item = QTableWidgetItem(enc_label)
            # Colour-code the encoder cell: blue for holographic, green for baseline.
            if encoder_mode == "holographic":
                enc_item.setBackground(QColor("#1a3a6b"))
                enc_item.setForeground(QColor("#aad0ff"))
            else:
                enc_item.setBackground(QColor("#1a4a2e"))
                enc_item.setForeground(QColor("#a0e8c0"))
            enc_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            best_val = s.get("best_val_accuracy", 0.0)
            test_acc = s.get("test_accuracy", 0.0)

            self.runs_table.setItem(row, 0, name_item)
            self.runs_table.setItem(row, 1, enc_item)
            self.runs_table.setItem(row, 2, QTableWidgetItem(s.get("dataset", "?")))
            self.runs_table.setItem(row, 3, QTableWidgetItem(_pct(best_val)))
            self.runs_table.setItem(row, 4, QTableWidgetItem(_pct(test_acc)))
            self.runs_table.setItem(row, 5, QTableWidgetItem(str(s.get("best_epoch", "?"))))
            self.runs_table.setItem(row, 6, QTableWidgetItem(_fmt_int(s.get("parameter_count", 0))))
            self.runs_table.setItem(row, 7, QTableWidgetItem(str(s.get("active_nodes", "?"))))
            status = s.get("status", "?")
            status_item = QTableWidgetItem(status)
            if status == "running":
                status_item.setForeground(QColor("#d97706"))
            elif status == "completed":
                status_item.setForeground(QColor("#16a34a"))
            self.runs_table.setItem(row, 8, status_item)

    def _refresh_comparison_summary(self) -> None:
        # Compute best holographic vs best baseline and update the summary strip.
        holo_runs = [s for s in self._run_summaries if s.get("encoder_mode") == "holographic"]
        base_runs = [s for s in self._run_summaries if s.get("encoder_mode") == "baseline"]
        best_holo = max((s.get("best_val_accuracy", 0.0) for s in holo_runs), default=None)
        best_base = max((s.get("best_val_accuracy", 0.0) for s in base_runs), default=None)

        self._cmp_labels["holo_runs"].setText(str(len(holo_runs)))
        self._cmp_labels["base_runs"].setText(str(len(base_runs)))
        self._cmp_labels["best_holo"].setText(_pct(best_holo) if best_holo is not None else "—")
        self._cmp_labels["best_base"].setText(_pct(best_base) if best_base is not None else "—")

        if best_holo is not None and best_base is not None:
            delta = best_holo - best_base
            sign = "+" if delta >= 0 else ""
            lbl = self._cmp_labels["delta"]
            lbl.setText(f"{sign}{delta * 100:.2f} pp")
            lbl.setStyleSheet(
                "color: #16a34a; font-weight: 700;"
                if delta >= 0
                else "color: #dc2626; font-weight: 700;"
            )
        else:
            self._cmp_labels["delta"].setText("—")
            self._cmp_labels["delta"].setStyleSheet("")

    def _wipe_runs(self) -> None:
        # Delete every run directory under runs/ after confirmation.
        # Intention: after changing the pipeline (e.g. smooth redesign) old runs are
        # incomparable with new ones. One button clears the slate so the Runs table
        # and Graphs tab start fresh without manual folder deletion.
        if self._process is not None and self._process.state() != QProcess.ProcessState.NotRunning:
            QMessageBox.warning(self, "Training Active", "Stop the running training before wiping runs.")
            return
        runs_root = PROJECT_ROOT / "runs"
        if not runs_root.exists() or not any(runs_root.iterdir()):
            QMessageBox.information(self, "Nothing to Wipe", "The runs folder is already empty.")
            return
        run_dirs = [p for p in runs_root.iterdir() if p.is_dir()]
        reply = QMessageBox.question(
            self,
            "Wipe All Runs",
            f"Permanently delete {len(run_dirs)} run(s) from\n{runs_root}?\n\nThis cannot be undone.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        import shutil
        errors: list[str] = []
        for run_dir in run_dirs:
            try:
                shutil.rmtree(run_dir)
            except OSError as exc:
                errors.append(f"{run_dir.name}: {exc}")
        if errors:
            QMessageBox.warning(self, "Partial Wipe", "Some runs could not be deleted:\n" + "\n".join(errors))
        else:
            self._log(f"[wipe] Deleted {len(run_dirs)} run(s) from {runs_root}")
        self._refresh_runs()

    def _refresh_run_combos(self) -> None:
        # Populate the run A / run B selectors in the Graphs tab.
        # Intention: run A defaults to the most recent holographic run,
        # run B defaults to the most recent baseline, so the comparison is
        # pre-loaded on first open.
        def _populate(combo: QComboBox, default_mode: str, include_none: bool) -> None:
            prev = combo.currentData()
            combo.blockSignals(True)
            combo.clear()
            if include_none:
                combo.addItem("(none)", None)
            for s in self._run_summaries:
                label = f"{s['run_name']}  [{_encoder_label(s)}]"
                combo.addItem(label, s["run_name"])
            # Restore previous selection; otherwise default to preferred encoder mode.
            if prev is not None:
                idx = combo.findData(prev)
                if idx >= 0:
                    combo.setCurrentIndex(idx)
                    combo.blockSignals(False)
                    return
            for i in range(combo.count()):
                run_name = combo.itemData(i)
                if run_name is None:
                    continue
                match = next((s for s in self._run_summaries if s["run_name"] == run_name), None)
                if match and match.get("encoder_mode") == default_mode:
                    combo.setCurrentIndex(i)
                    break
            combo.blockSignals(False)

        _populate(self.run_a_combo, default_mode="holographic", include_none=False)
        _populate(self.run_b_combo, default_mode="baseline", include_none=True)

    # ------------------------------------------------------------------
    # Graph rendering
    # ------------------------------------------------------------------

    def _refresh_graphs(self) -> None:
        # Load metrics for the two selected runs and update both charts.
        run_a_name: str | None = self.run_a_combo.currentData()
        run_b_name: str | None = self.run_b_combo.currentData()

        summary_a = next(
            (s for s in self._run_summaries if s["run_name"] == run_a_name), None
        )

        # Update the summary panel.
        if summary_a:
            self._graph_summary_labels["run_name"].setText(summary_a.get("run_name", "—"))
            self._graph_summary_labels["encoder"].setText(_encoder_label(summary_a))
            self._graph_summary_labels["dataset"].setText(summary_a.get("dataset", "—"))
            self._graph_summary_labels["best_val"].setText(
                _pct(summary_a.get("best_val_accuracy", 0.0))
            )
            self._graph_summary_labels["test_acc"].setText(
                _pct(summary_a.get("test_accuracy", 0.0))
            )
            self._graph_summary_labels["params"].setText(
                _fmt_int(summary_a.get("parameter_count", 0))
            )
        else:
            for lbl in self._graph_summary_labels.values():
                lbl.setText("—")

        self._graph_summary_labels["run_b"].setText(run_b_name or "(none)")

        # Load metrics DataFrames for both runs.
        frame_a = self._load_run_metrics(run_a_name)
        frame_b = self._load_run_metrics(run_b_name)

        # Merge for multi-run charts: prefix columns with run name.
        # Intention: both runs share the same epoch axis so their curves line up.
        mode_a = summary_a.get("encoder_mode", "?") if summary_a else "?"
        mode_b_summary = next(
            (s for s in self._run_summaries if s["run_name"] == run_b_name), None
        )
        mode_b = mode_b_summary.get("encoder_mode", "?") if mode_b_summary else "?"

        # Build accuracy chart specs.
        acc_specs: list[tuple[str, str, str]] = []
        loss_specs: list[tuple[str, str, str]] = []
        combined = pd.DataFrame()

        if not frame_a.empty:
            combined = frame_a.rename(columns={
                "val_accuracy": "a_val_acc",
                "train_loss": "a_train_loss",
                "val_loss": "a_val_loss",
            })
            color_a_acc = (
                CHART_COLORS["holo_val"] if mode_a == "holographic" else CHART_COLORS["base_val"]
            )
            color_a_loss = CHART_COLORS["holo_train"] if mode_a == "holographic" else CHART_COLORS["base_train"]
            label_a = _encoder_label(summary_a) if summary_a else "Run A"
            acc_specs.append(("a_val_acc", f"{label_a} val acc", color_a_acc))
            loss_specs.append(("a_train_loss", f"{label_a} train loss", color_a_loss))
            if "a_val_loss" in combined.columns:
                loss_specs.append(("a_val_loss", f"{label_a} val loss", CHART_COLORS["loss"]))

        if not frame_b.empty and run_b_name:
            frame_b_renamed = frame_b.rename(columns={
                "val_accuracy": "b_val_acc",
                "train_loss": "b_train_loss",
                "val_loss": "b_val_loss",
            })
            if combined.empty:
                combined = frame_b_renamed
            else:
                # Outer join on epoch so unequal-length runs display correctly.
                combined = combined.merge(
                    frame_b_renamed[
                        [c for c in ["epoch", "b_val_acc", "b_train_loss", "b_val_loss"]
                         if c in frame_b_renamed.columns]
                    ],
                    on="epoch",
                    how="outer",
                ).sort_values("epoch").reset_index(drop=True)
            color_b_acc = (
                CHART_COLORS["holo_val"] if mode_b == "holographic" else CHART_COLORS["base_val"]
            )
            color_b_loss = CHART_COLORS["holo_train"] if mode_b == "holographic" else CHART_COLORS["base_train"]
            label_b_summary = mode_b_summary
            label_b = _encoder_label(label_b_summary) if label_b_summary else "Run B"
            acc_specs.append(("b_val_acc", f"{label_b} val acc", color_b_acc))
            loss_specs.append(("b_train_loss", f"{label_b} train loss", color_b_loss))

        self.acc_chart.set_series(combined, x_col="epoch", specs=acc_specs)
        self.loss_chart.set_series(combined, x_col="epoch", specs=loss_specs)

    def _load_run_metrics(self, run_name: str | None) -> pd.DataFrame:
        # Load the metrics.jsonl for the named run, returning an empty DataFrame
        # on any error. Intention: callers never need to guard against missing files.
        if not run_name:
            return pd.DataFrame()
        runs_root = PROJECT_ROOT / "runs"
        metrics_path = runs_root / run_name / "metrics.jsonl"
        return load_metrics_frame(metrics_path)

    # ------------------------------------------------------------------
    # Training subprocess management
    # ------------------------------------------------------------------

    def _launch_training(self) -> None:
        # Start a training run in a subprocess using the selected config.
        # Intention: QProcess keeps the UI responsive — stdout is streamed
        # to the log panel via the readyReadStandardOutput signal.
        if self._process is not None and self._process.state() != QProcess.ProcessState.NotRunning:
            QMessageBox.warning(self, "Already Running", "A training run is already in progress.")
            return

        config_path: Path | None = self.config_combo.currentData()
        if config_path is None:
            QMessageBox.warning(self, "No Config", "Select a config file before launching.")
            return

        self._process = QProcess(self)
        self._process.setWorkingDirectory(str(PROJECT_ROOT))
        env = QProcessEnvironment.systemEnvironment()
        # Inject both src/ directories into PYTHONPATH so the subprocess can
        # import holographic_input and adaptive_layers without installation.
        # Intention: the GUI may be launched via run.py (which patches sys.path
        # in-process) but QProcess spawns a fresh interpreter that starts clean.
        sibling_src = str(APEX_ROOT / "Adaptive layers by attention" / "src")
        holo_src = str(PROJECT_ROOT / "src")
        existing = env.value("PYTHONPATH", "")
        import os as _os
        extra = holo_src + _os.pathsep + sibling_src
        env.insert("PYTHONPATH", extra if not existing else extra + _os.pathsep + existing)
        # Disable Python's stdout write buffer so every print() flushes immediately.
        # Intention: without this, the OS buffers stdout in full-page blocks (~8 KB)
        # and the GUI log stays blank for many epochs before the buffer drains.
        env.insert("PYTHONUNBUFFERED", "1")
        self._process.setProcessEnvironment(env)
        self._process.readyReadStandardOutput.connect(self._on_process_stdout)
        self._process.readyReadStandardError.connect(self._on_process_stderr)
        self._process.finished.connect(self._on_process_finished)

        # Use the same Python that launched the GUI to ensure the venv is active.
        python = sys.executable
        args = ["-m", "holographic_input.cli", "train", "--config", str(config_path)]
        self._process.start(python, args)

        self.launch_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self._status_labels["status"].setText("running")
        self._status_labels["status"].setStyleSheet("color: #d97706; font-weight: 700;")
        # Snapshot run dirs that exist right now so _poll can identify the
        # two new dirs (baseline + holographic) that appear during this session.
        runs_root = PROJECT_ROOT / "runs"
        self._runs_before_launch = (
            {p.name for p in runs_root.iterdir() if p.is_dir()}
            if runs_root.exists()
            else set()
        )
        self._current_run_dirs = []
        # Reset live chart data and progress bar for the new paired run.
        self._live_rows = []
        self.epoch_progress.setValue(0)
        if self._total_epochs > 0:
            self.epoch_progress.setRange(0, self._total_epochs)
            self.epoch_progress.setFormat(f"Epoch %v / {self._total_epochs} (both modes)")
        self.live_acc_chart.set_series(pd.DataFrame(), x_col="epoch", specs=[])
        self.live_loss_chart.set_series(pd.DataFrame(), x_col="epoch", specs=[])
        self._log(f"[launcher] Started: {python} {' '.join(args)}")

    def _stop_training(self) -> None:
        # Send SIGTERM to the training subprocess.
        if self._process is not None:
            self._process.terminate()
            self._log("[launcher] Stop requested — sent SIGTERM.")

    def _on_process_stdout(self) -> None:
        if self._process is None:
            return
        raw = bytes(self._process.readAllStandardOutput()).decode("utf-8", errors="replace")
        for line in raw.splitlines():
            if line.strip():
                self._log(line)

    def _on_process_stderr(self) -> None:
        if self._process is None:
            return
        raw = bytes(self._process.readAllStandardError()).decode("utf-8", errors="replace")
        for line in raw.splitlines():
            if line.strip():
                self._log(f"[stderr] {line}")

    def _on_process_finished(self, exit_code: int, _exit_status: Any) -> None:
        self._log(f"[launcher] Process finished with exit code {exit_code}.")
        self.launch_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self._status_labels["status"].setText("idle")
        self._status_labels["status"].setStyleSheet("")
        # Snap progress bar to 100% on clean finish; reset on error.
        # Intention: smooth gradient up to the end, then a clear done state.
        if exit_code == 0 and self._total_epochs > 0:
            self.epoch_progress.setValue(self._total_epochs)
        else:
            self.epoch_progress.setValue(0)
        self._process = None
        # Refresh runs table now that a new run may have completed.
        self._refresh_runs()

    def _log(self, text: str) -> None:
        self.log_output.appendPlainText(text)
        # Auto-scroll to bottom.
        sb = self.log_output.verticalScrollBar()
        sb.setValue(sb.maximum())

    # ------------------------------------------------------------------
    # Dataset download
    # ------------------------------------------------------------------

    def _download_dataset(self) -> None:
        name = self.dataset_combo.currentText()
        if not name:
            return
        self._log(f"[dataset] Downloading {name} …")
        python = sys.executable
        args = [
            "-m", "holographic_input.cli",
            "download-dataset",
            "--dataset", name,
            "--root", str(DATA_ROOT),
        ]
        proc = QProcess(self)
        proc.setWorkingDirectory(str(PROJECT_ROOT))
        env = QProcessEnvironment.systemEnvironment()
        sibling_src = str(APEX_ROOT / "Adaptive layers by attention" / "src")
        holo_src = str(PROJECT_ROOT / "src")
        existing = env.value("PYTHONPATH", "")
        import os as _os
        extra = holo_src + _os.pathsep + sibling_src
        env.insert("PYTHONPATH", extra if not existing else extra + _os.pathsep + existing)
        env.insert("PYTHONUNBUFFERED", "1")
        proc.setProcessEnvironment(env)
        proc.readyReadStandardOutput.connect(
            lambda: self._log(
                bytes(proc.readAllStandardOutput()).decode("utf-8", errors="replace").strip()
            )
        )
        proc.readyReadStandardError.connect(
            lambda: self._log(
                "[stderr] " + bytes(proc.readAllStandardError()).decode("utf-8", errors="replace").strip()
            )
        )
        proc.finished.connect(lambda _c, _s: self._refresh_dataset_statuses())
        proc.start(python, args)

    # ------------------------------------------------------------------
    # Live metrics polling
    # ------------------------------------------------------------------

    def _poll(self) -> None:
        # Called every second by the timer during a training run.
        # Intention: paired experiment produces two run dirs (baseline then
        # holographic). This method tracks both, summing their completed epochs
        # for the progress bar and plotting both accuracy/loss curves live so
        # Andrew can see the comparison as it builds up in real time.
        if self._process is None or self._process.state() == QProcess.ProcessState.NotRunning:
            return

        runs_root = PROJECT_ROOT / "runs"
        if not runs_root.exists():
            return

        # Discover new run dirs created since launch — up to 2 (baseline + holo).
        # Sort by creation/modification time so baseline (first) is index 0.
        current_new = sorted(
            (
                p for p in runs_root.iterdir()
                if p.is_dir() and p.name not in self._runs_before_launch
            ),
            key=lambda p: p.stat().st_mtime,
        )
        self._current_run_dirs = current_new

        if not self._current_run_dirs:
            return

        # ---- Load metrics for each active run dir -------------------------
        def _read_rows(run_dir: Path) -> list[dict]:
            mp = run_dir / "metrics.jsonl"
            if not mp.exists():
                return []
            try:
                return [json.loads(ln) for ln in mp.read_text(encoding="utf-8-sig").splitlines() if ln.strip()]
            except (OSError, json.JSONDecodeError):
                return []

        def _mode_from_dir(run_dir: Path) -> str:
            # Read encoder_mode from the first metrics row (fastest) or config.
            mp = run_dir / "metrics.jsonl"
            if mp.exists():
                try:
                    first_line = mp.read_text(encoding="utf-8-sig").splitlines()[0]
                    row = json.loads(first_line)
                    return row.get("encoder_mode", "?")
                except (OSError, json.JSONDecodeError, IndexError):
                    pass
            cfg = run_dir / "config.toml"
            if cfg.exists():
                try:
                    txt = cfg.read_text(encoding="utf-8")
                    return "holographic" if "enabled = true" in txt else "baseline"
                except OSError:
                    pass
            return "?"

        all_rows_by_mode: dict[str, list[dict]] = {}
        for run_dir in self._current_run_dirs:
            mode = _mode_from_dir(run_dir)
            rows = _read_rows(run_dir)
            if rows:
                all_rows_by_mode[mode] = rows

        if not all_rows_by_mode:
            return

        # ---- Progress bar: sum of completed epochs across both phases -----
        total_done = sum(len(r) for r in all_rows_by_mode.values())
        if self._total_epochs > 0:
            self.epoch_progress.setRange(0, self._total_epochs)
        elif self.epoch_progress.maximum() == 100:
            self.epoch_progress.setRange(0, 0)
        self.epoch_progress.setValue(total_done)

        # ---- Status cards: show the currently active phase ----------------
        # The active phase is whichever is still writing (last dir in time order).
        active_mode = list(all_rows_by_mode.keys())[-1]
        active_rows = all_rows_by_mode[active_mode]
        last = active_rows[-1]
        epoch = last.get("epoch", "?")
        val_acc = last.get("val_accuracy", None)
        train_loss = last.get("train_loss", None)

        self._status_labels["epoch"].setText(str(epoch))
        self._status_labels["val_acc"].setText(_pct(val_acc) if val_acc is not None else "—")
        self._status_labels["train_loss"].setText(
            f"{train_loss:.4f}" if train_loss is not None else "—"
        )
        self._status_labels["encoder"].setText(active_mode)
        self._status_labels["encoder"].setStyleSheet(
            "color: #aad0ff; font-weight: 700;"
            if active_mode == "holographic"
            else "color: #a0e8c0; font-weight: 700;"
        )

        # ---- Live charts: one series per mode ----------------------------
        # Intention: both curves grow simultaneously once the holographic phase
        # starts. During the baseline phase only the baseline series is visible.
        acc_specs: list[tuple[str, str, str]] = []
        loss_specs: list[tuple[str, str, str]] = []
        combined = pd.DataFrame()

        mode_colors = {
            "baseline":    (CHART_COLORS["base_val"],   CHART_COLORS["base_train"]),
            "holographic": (CHART_COLORS["holo_val"],   CHART_COLORS["holo_train"]),
        }

        for mode, rows in all_rows_by_mode.items():
            frame = pd.DataFrame(rows)
            acc_col = f"{mode}_val_acc"
            loss_col = f"{mode}_train_loss"
            frame = frame.rename(columns={"val_accuracy": acc_col, "train_loss": loss_col})
            keep = [c for c in ["epoch", acc_col, loss_col] if c in frame.columns]
            frame = frame[keep]
            if combined.empty:
                combined = frame
            else:
                combined = combined.merge(frame, on="epoch", how="outer").sort_values("epoch").reset_index(drop=True)
            acc_color, loss_color = mode_colors.get(mode, ("#888888", "#555555"))
            label = mode.capitalize()
            if acc_col in frame.columns:
                acc_specs.append((acc_col, f"{label} val acc", acc_color))
            if loss_col in frame.columns:
                loss_specs.append((loss_col, f"{label} train loss", loss_color))

        if not combined.empty:
            if acc_specs:
                self.live_acc_chart.set_series(combined, x_col="epoch", specs=acc_specs)
            if loss_specs:
                self.live_loss_chart.set_series(combined, x_col="epoch", specs=loss_specs)

    # ------------------------------------------------------------------
    # Run table -> graph tab linkage
    # ------------------------------------------------------------------

    def _on_run_selected_from_table(self) -> None:
        selected = self.runs_table.selectedItems()
        if not selected:
            return
        row = self.runs_table.currentRow()
        run_name = self.runs_table.item(row, 0)
        if run_name is None:
            return
        name = run_name.text()
        idx = self.run_a_combo.findData(name)
        if idx >= 0:
            self.run_a_combo.setCurrentIndex(idx)
        self.tabs.setCurrentIndex(2)

    # ------------------------------------------------------------------
    # Window close - terminate any running subprocess cleanly
    # ------------------------------------------------------------------

    def closeEvent(self, event):  # type: ignore[override]
        if self._process is not None and self._process.state() != QProcess.ProcessState.NotRunning:
            reply = QMessageBox.question(
                self,
                "Training in Progress",
                "A training run is active. Stop it and exit?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if reply == QMessageBox.StandardButton.No:
                event.ignore()
                return
            self._process.terminate()
            self._process.waitForFinished(3000)
        event.accept()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    """Launch the Holographic Input GUI."""
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("Holographic Input")
    app.setApplicationDisplayName("Holographic Input - Encoder Test Rig")
    app.setAttribute(Qt.ApplicationAttribute.AA_UseHighDpiPixmaps, True)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
