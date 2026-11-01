from __future__ import annotations

import json
import os
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

try:
    from PySide6.QtCharts import QChart, QChartView, QLineSeries, QValueAxis
    from PySide6.QtCore import QProcess, QProcessEnvironment, QRect, Qt, QTimer
    from PySide6.QtGui import QAction, QColor, QFont, QPainter, QPen
    from PySide6.QtWidgets import (
        QApplication,
        QComboBox,
        QFormLayout,
        QGridLayout,
        QGroupBox,
        QHBoxLayout,
        QHeaderView,
        QLabel,
        QMainWindow,
        QMessageBox,
        QPlainTextEdit,
        QPushButton,
        QScrollArea,
        QSpinBox,
        QSplitter,
        QStatusBar,
        QTableWidget,
        QTableWidgetItem,
        QTabWidget,
        QVBoxLayout,
        QWidget,
    )
except ImportError as error:  # pragma: no cover
    raise SystemExit(
        "PySide6 is required for the desktop GUI. Install dependencies with "
        "`python -m pip install -e .[dev]` or `python -m pip install -r requirements-dev.txt`."
    ) from error

from adaptive_layers.analysis import (
    DEFAULT_AUTO_EPOCH_CAP,
    DEFAULT_COVERAGE_TARGET,
    DEFAULT_MAX_EPOCHS,
    DEFAULT_OBJECTIVE,
    MODEL_FAMILY_LABELS,
    OPTIMIZATION_OBJECTIVES,
    AnalysisSettings,
    coverage_table_rows_from_payload,
    detect_hardware_plan,
    ensure_analysis_profile,
    epoch_coverage_depth_from_payload,
    finalize_analysis_trial,
    load_analysis_profile,
    param_importance,
    prepare_next_analysis_trial,
    refresh_analysis_summary,
    reset_analysis_profile,
    resume_analysis_profile,
    stop_analysis_profile,
)
from adaptive_layers.data import (
    DATASETS,
    check_dataset_availability,
    get_dataset_spec,
    list_dataset_statuses,
)
from adaptive_layers.reports import load_jsonl_frame, scan_run_summaries

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SRC_ROOT = PROJECT_ROOT / "src"
ANALYSIS_FAMILY_ORDER = ("full_block", "pop_up_graph")
CHART_COLORS = {
    "train": "#147a56",
    "validation": "#c1501b",
    "primary": "#2357a5",
    "secondary": "#7b4bb7",
    "accent": "#b85a00",
    "teal": "#0f766e",
    "rose": "#b83280",
}


class ParameterHeatmapWidget(QWidget):
    """Single-parameter KDE density bar: a smooth continuous gradient strip."""

    _BAR_H = 28
    _LABEL_H = 22
    _RANGE_H = 18
    _MIN_W = 200
    _COLD = QColor("#1a3a5c")
    _HOT = QColor("#ff6b00")
    _ZERO = QColor("#2a2a2a")
    _COVERED = QColor("#00c875")
    _TEXT_LIGHT = QColor("#e0e0e0")

    def __init__(self, param_name: str, cells: list[dict], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._param_name = param_name
        self._cells: list[dict] = []
        self._max_density = 1.0
        self._threshold_fraction = 0.0
        self.set_buckets(cells)  # kept for compat; alias below

    def set_buckets(self, cells: list[dict]) -> None:
        self._cells = cells
        densities = [float(c.get("density", c.get("count", 0))) for c in cells]
        self._max_density = max(densities, default=1.0) or 1.0
        covered = sum(1 for c in cells if c.get("covered", False))
        self._threshold_fraction = covered / max(len(cells), 1)
        self.setFixedSize(
            max(self._MIN_W, len(cells) * 10),
            self._LABEL_H + self._BAR_H + self._RANGE_H,
        )
        self.update()

    def _density_color(self, density: float) -> QColor:
        if density <= 0.0:
            return QColor(self._ZERO)
        t = min(density / self._max_density, 1.0) ** 0.5
        r = int(self._COLD.red() + t * (self._HOT.red() - self._COLD.red()))
        g = int(self._COLD.green() + t * (self._HOT.green() - self._COLD.green()))
        b = int(self._COLD.blue() + t * (self._HOT.blue() - self._COLD.blue()))
        return QColor(r, g, b)

    def paintEvent(self, _event) -> None:  # type: ignore[override]
        if not self._cells:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        w = self.width()
        painter.fillRect(self.rect(), QColor("#1e1e1e"))

        # Header
        header_rect = QRect(0, 0, w, self._LABEL_H)
        painter.fillRect(header_rect, QColor("#252525"))
        font = QFont(painter.font())
        _ps = font.pointSize()
        font.setPointSize(max(_ps - 1, 7) if _ps > 0 else 8)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor("#cccccc"))
        fm = painter.fontMetrics()
        # Show coverage % in header
        pct = f"{self._threshold_fraction * 100:.0f}%"
        label = self._param_name.replace("_", " ")
        header_text = f"{label}  [{pct}]"
        elided = fm.elidedText(header_text, Qt.TextElideMode.ElideRight, w - 8)
        painter.drawText(
            header_rect.adjusted(4, 0, -4, 0),
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
            elided,
        )

        # Smooth density bar — each cell is one pixel column stretched across the width
        n = len(self._cells)
        cell_w = w / n
        for i, cell in enumerate(self._cells):
            density = float(cell.get("density", cell.get("count", 0)))
            x = int(i * cell_w)
            x_end = int((i + 1) * cell_w)
            color = self._density_color(density)
            painter.fillRect(QRect(x, self._LABEL_H, x_end - x, self._BAR_H), color)

        # Covered-region overlay: thin green tick at top of bar for covered cells
        for i, cell in enumerate(self._cells):
            if cell.get("covered", False):
                x = int(i * cell_w)
                x_end = int((i + 1) * cell_w)
                painter.fillRect(QRect(x, self._LABEL_H, x_end - x, 3), self._COVERED)

        # Min / max labels
        font2 = QFont(painter.font())
        font2.setBold(False)
        _ps2 = font2.pointSize()
        font2.setPointSize(max(_ps2 - 1, 6) if _ps2 > 0 else 7)
        painter.setFont(font2)
        painter.setPen(QColor("#888888"))
        range_y = self._LABEL_H + self._BAR_H
        first_label = str(self._cells[0].get("label", self._cells[0].get("bucket_label", "")))
        last_label = str(self._cells[-1].get("label", self._cells[-1].get("bucket_label", "")))
        painter.drawText(
            QRect(0, range_y, w // 2, self._RANGE_H),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            first_label,
        )
        painter.drawText(
            QRect(w // 2, range_y, w - w // 2, self._RANGE_H),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
            last_label,
        )
        painter.end()


# Legacy alias
CoverageHeatmapWidget = ParameterHeatmapWidget


def _timestamp() -> str:
    return datetime.now().strftime("%H:%M:%S")


def _analysis_profile_prefix(dataset: str) -> str:
    cleaned = "".join(
        character.lower() if character.isalnum() else "-" for character in dataset.strip()
    )
    while "--" in cleaned:
        cleaned = cleaned.replace("--", "-")
    cleaned = cleaned.strip("-") or "dataset"
    return f"{cleaned}-analysis-v2"


def _single_analysis_profile_name(dataset: str) -> str:
    """Return the single persistent profile name for the given dataset."""
    return _analysis_profile_prefix(dataset)


def _next_analysis_profile_name(project_root: Path, dataset: str) -> str:
    prefix = _analysis_profile_prefix(dataset)
    profiles_root = project_root / "profiles"
    existing_numbers: list[int] = []
    if profiles_root.exists():
        pattern = re.compile(rf"^{re.escape(prefix)}-(\d+)$")
        for child in profiles_root.iterdir():
            if not child.is_dir():
                continue
            match = pattern.match(child.name)
            if match:
                existing_numbers.append(int(match.group(1)))
    next_number = max(existing_numbers, default=0) + 1
    return f"{prefix}-{next_number:03d}"


def _as_float(value: Any) -> float:
    if value in (None, "", "-"):
        return float("nan")
    try:
        return float(value)
    except (TypeError, ValueError):
        return float("nan")


class MetricsChartView(QChartView):
    def __init__(
        self, title: str, y_title: str, x_title: str, parent: QWidget | None = None
    ) -> None:
        super().__init__(QChart(), parent)
        self._title = title
        self._y_title = y_title
        self._x_title = x_title
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setMinimumHeight(320)
        self.setMinimumWidth(320)
        self.setRubberBand(QChartView.RubberBand.RectangleRubberBand)
        chart = self.chart()
        chart.setTitle(title)
        chart.legend().setVisible(True)
        chart.legend().setAlignment(Qt.AlignmentFlag.AlignBottom)
        chart.setBackgroundVisible(True)
        chart.setBackgroundBrush(QColor("#ffffff"))
        chart.setPlotAreaBackgroundVisible(True)
        chart.setPlotAreaBackgroundBrush(QColor("#f8fafc"))

    def set_series(
        self,
        frame: pd.DataFrame,
        x_column: str,
        series_specs: list[tuple[str, str, str]],
    ) -> None:
        chart = self.chart()
        chart.removeAllSeries()
        for axis in chart.axes():
            chart.removeAxis(axis)
        chart.setTitle(self._title)

        if frame.empty or x_column not in frame.columns:
            return

        available_specs = [spec for spec in series_specs if spec[0] in frame.columns]
        if not available_specs:
            return

        x_values = frame[x_column].astype(float).tolist()
        valid_x_values = [value for value in x_values if pd.notna(value)]
        if not valid_x_values:
            return

        y_min: float | None = None
        y_max: float | None = None
        series_objects: list[QLineSeries] = []

        for column, label, color in available_specs:
            values = frame[column].astype(float).tolist()
            series = QLineSeries()
            series.setName(label)
            series.setPointsVisible(True)
            pen = QPen(QColor(color))
            pen.setWidth(2)
            series.setPen(pen)
            for x_value, y_value in zip(x_values, values, strict=True):
                if pd.notna(x_value) and pd.notna(y_value):
                    series.append(float(x_value), float(y_value))
                    y_min = y_value if y_min is None else min(y_min, y_value)
                    y_max = y_value if y_max is None else max(y_max, y_value)
            if series.count() > 0:
                chart.addSeries(series)
                series_objects.append(series)

        if not series_objects:
            return

        axis_x = QValueAxis()
        axis_x.setTitleText(self._x_title)
        has_fractional_x = any(abs(value - round(value)) > 1e-6 for value in valid_x_values)
        axis_x.setLabelFormat("%.2f" if has_fractional_x else "%.0f")
        min_x = min(valid_x_values)
        max_x = max(valid_x_values)
        if min_x == max_x:
            max_x = min_x + 1.0
        axis_x.setRange(float(min_x), float(max_x))

        axis_y = QValueAxis()
        axis_y.setTitleText(self._y_title)
        if y_min is None or y_max is None:
            y_min, y_max = 0.0, 1.0
        elif y_min == y_max:
            padding = 1.0 if y_max == 0 else abs(y_max) * 0.1
            y_min -= padding
            y_max += padding
        else:
            padding = (y_max - y_min) * 0.1
            y_min -= padding
            y_max += padding
        axis_y.setRange(float(y_min), float(y_max))

        chart.addAxis(axis_x, Qt.AlignmentFlag.AlignBottom)
        chart.addAxis(axis_y, Qt.AlignmentFlag.AlignLeft)
        for series in series_objects:
            series.attachAxis(axis_x)
            series.attachAxis(axis_y)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.active_processes: list[QProcess] = []
        self.run_summaries: list[dict[str, object]] = []
        self.analysis_profile_name: str | None = None
        self.analysis_profile_trials: list[dict[str, Any]] = []
        self.analysis_active_trials: dict[str, dict[str, Any]] = {}  # family → trial
        self.analysis_active_labels: dict[str, str] = {}  # family → process label
        self.analysis_active_profile_names: dict[str, str] = {}  # family → profile name
        self._last_epoch_display: str = "-"  # sticky: persists until profile is idle
        self.pending_resume = False
        self._closing = False
        # Multi-dataset queue: remaining datasets to process in current run
        self._dataset_queue: list[str] = []
        # Cached list of available datasets — refreshed lazily every 30 s
        self._available_datasets_cache: list[str] = []
        self._available_datasets_last_check: float = 0.0
        self._quick_train_label: str | None = None

        self.setWindowTitle("Adaptive Layers Analysis")
        self.resize(1560, 980)
        self.setStatusBar(QStatusBar(self))
        self._apply_styles()
        self._build_ui()
        self._build_menu()
        self._refresh_dataset_statuses()
        self._refresh_runs()
        self._refresh_analysis_view()
        self.tabs.setCurrentIndex(1)

        self.tabs.setCurrentIndex(0)

        self.refresh_timer = QTimer(self)
        self.refresh_timer.setInterval(1000)
        self.refresh_timer.timeout.connect(self._poll)
        self.refresh_timer.start()

    def _apply_styles(self) -> None:
        self.setStyleSheet(
            """
            QMainWindow {
                background: #edf2f7;
            }
            QWidget {
                color: #1f2937;
                font-size: 13px;
            }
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
            QTabWidget::pane {
                border: none;
                background: transparent;
            }
            QTabBar::tab {
                background: #dbe5f0;
                color: #334155;
                padding: 10px 18px;
                border-radius: 10px;
                margin-right: 8px;
                min-width: 120px;
            }
            QTabBar::tab:selected {
                background: #2357a5;
                color: white;
            }
            QPushButton {
                background: #2357a5;
                color: white;
                border: none;
                border-radius: 10px;
                padding: 8px 14px;
                min-height: 18px;
            }
            QPushButton:hover {
                background: #1d4a8d;
            }
            QPushButton:disabled {
                background: #9fb5d8;
                color: #ecf1f8;
            }
            QLineEdit, QPlainTextEdit, QComboBox, QSpinBox, QTableWidget {
                background: #fbfdff;
                border: 1px solid #ccd5e2;
                border-radius: 10px;
                padding: 6px;
            }
            QPlainTextEdit {
                padding: 10px;
            }
            QHeaderView::section {
                background: #eff4fa;
                border: none;
                padding: 8px;
                font-weight: 600;
            }
            QLabel[class="muted"] {
                color: #526174;
            }
            """
        )

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        outer_layout = QVBoxLayout(central)
        outer_layout.setContentsMargins(18, 18, 18, 18)
        outer_layout.setSpacing(12)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_controls_tab(), "Controls")
        self.tabs.addTab(self._build_graphs_tab(), "Graphs")
        outer_layout.addWidget(self.tabs)

    def _build_menu(self) -> None:
        file_menu = self.menuBar().addMenu("File")
        refresh_action = QAction("Refresh", self)
        refresh_action.triggered.connect(self._poll)
        file_menu.addAction(refresh_action)

        exit_action = QAction("Exit", self)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

    def _build_controls_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(12)
        layout.addWidget(self._build_dataset_group())
        layout.addWidget(self._build_analysis_group())
        layout.addWidget(self._build_log_group(), 1)
        return tab

    def _build_dataset_group(self) -> QWidget:
        group = QGroupBox("Dataset")
        layout = QVBoxLayout(group)

        action_row = QHBoxLayout()
        action_row.addWidget(
            QLabel("All available datasets are used automatically. Download any that are missing.")
        )
        action_row.addStretch(1)
        download_button = QPushButton("Download All")
        download_button.clicked.connect(self._download_dataset)
        refresh_button = QPushButton("Refresh")
        refresh_button.clicked.connect(self._refresh_dataset_statuses)
        action_row.addWidget(download_button)
        action_row.addWidget(refresh_button)
        layout.addLayout(action_row)

        self.dataset_selected_status = QLabel(
            "Select datasets to check whether the local files are ready."
        )
        self.dataset_selected_status.setProperty("class", "muted")
        self.dataset_selected_status.setWordWrap(True)
        layout.addWidget(self.dataset_selected_status)

        self.dataset_status_table = QTableWidget(0, 7)
        self.dataset_status_table.setHorizontalHeaderLabels(
            ["Dataset", "Ready", "Train", "Test", "Classes", "Image", "Message"]
        )
        self.dataset_status_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self.dataset_status_table.verticalHeader().setVisible(False)
        self.dataset_status_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.dataset_status_table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self.dataset_status_table.setAlternatingRowColors(True)
        self.dataset_status_table.setMinimumHeight(180)
        layout.addWidget(self.dataset_status_table)
        return group

    def _build_analysis_group(self) -> QWidget:
        group = QGroupBox("Analysis")
        layout = QVBoxLayout(group)

        top_row = QHBoxLayout()
        self.profile_label = QLabel("-")
        self.profile_label.setWordWrap(True)
        self.profile_label.setText(_single_analysis_profile_name("all"))
        self.hardware_label = QLabel("-")
        self.hardware_label.setWordWrap(True)
        self.max_iterations_spin = QSpinBox()
        self.max_iterations_spin.setRange(1, 1_000_000)
        self.max_iterations_spin.setValue(DEFAULT_COVERAGE_TARGET)
        self.max_iterations_spin.setToolTip(
            "Coverage density target: how thoroughly every region of each parameter's "
            "continuous axis must be explored before the profile is considered complete. "
            "Higher = denser coverage, more trials required."
        )
        self.max_iterations_spin.valueChanged.connect(lambda _value: self._refresh_analysis_view())
        self.max_epochs_spin = QSpinBox()
        self.max_epochs_spin.setRange(4, 1_000_000)
        self.max_epochs_spin.setValue(DEFAULT_MAX_EPOCHS)
        self.max_epochs_spin.setToolTip(
            "Maximum epochs any single trial may train for. "
            "The sampler fills short runs first and only reaches this ceiling "
            "once lower epoch counts are well covered."
        )
        self.max_epochs_spin.valueChanged.connect(lambda _value: self._refresh_analysis_view())
        top_row.addWidget(QLabel("Profile"))
        top_row.addWidget(self.profile_label, 1)
        top_row.addWidget(QLabel("Coverage Density Target"))
        top_row.addWidget(self.max_iterations_spin)
        top_row.addWidget(QLabel("Max Epochs/Trial"))
        top_row.addWidget(self.max_epochs_spin)
        self.objective_combo = QComboBox()
        for key, label in OPTIMIZATION_OBJECTIVES.items():
            self.objective_combo.addItem(label, key)
        default_idx = list(OPTIMIZATION_OBJECTIVES).index(DEFAULT_OBJECTIVE)
        self.objective_combo.setCurrentIndex(default_idx)
        self.objective_combo.setToolTip(
            "Choose what dimension to optimise for when ranking results and computing "
            "parameter importance.  The exploration coverage is always full-space "
            "regardless of this setting."
        )
        self.objective_combo.currentIndexChanged.connect(lambda _: self._refresh_analysis_view())
        top_row.addWidget(QLabel("Optimise For"))
        top_row.addWidget(self.objective_combo)
        layout.addLayout(top_row)

        hardware_row = QHBoxLayout()
        hardware_row.addWidget(QLabel("Training Hardware"))
        hardware_row.addWidget(self.hardware_label, 1)
        layout.addLayout(hardware_row)

        status_row = QHBoxLayout()
        self.analysis_status_label = QLabel("idle")
        self.analysis_completed_label = QLabel("0")
        self.analysis_target_label = QLabel("0")
        self.analysis_next_model_label = QLabel("-")
        self.analysis_active_epochs_label = QLabel("-")
        self.analysis_coverage_full_label = QLabel("-")
        self.analysis_coverage_popup_label = QLabel("-")
        self.analysis_best_full_label = QLabel("-")
        self.analysis_best_popup_label = QLabel("-")
        for label_text, value_label in [
            ("Status", self.analysis_status_label),
            ("Completed", self.analysis_completed_label),
            ("Coverage", self.analysis_target_label),
            ("Next Model", self.analysis_next_model_label),
            ("This Trial Epochs", self.analysis_active_epochs_label),
            ("Coverage Full Block", self.analysis_coverage_full_label),
            ("Coverage Pop Up Graph", self.analysis_coverage_popup_label),
            ("Best Full Block", self.analysis_best_full_label),
            ("Best Pop Up Graph", self.analysis_best_popup_label),
        ]:
            card = QGroupBox(label_text)
            card_layout = QVBoxLayout(card)
            value_label.setWordWrap(True)
            card_layout.addWidget(value_label)
            status_row.addWidget(card, 1)
        layout.addLayout(status_row)

        button_row = QHBoxLayout()
        self.start_button = QPushButton("Start Or Resume Analysis")
        self.start_button.clicked.connect(self._start_or_resume_analysis)
        self.stop_button = QPushButton("Stop Analysis")
        self.stop_button.clicked.connect(self._stop_analysis)
        self.reset_button = QPushButton("Reset Profile")
        self.reset_button.clicked.connect(self._reset_analysis_profile)
        reset_all_button = QPushButton("Reset All Profiles & Runs")
        reset_all_button.clicked.connect(self._reset_all_profiles_and_runs)
        refresh_button = QPushButton("Refresh Analysis")
        refresh_button.clicked.connect(self._refresh_analysis_view)
        button_row.addWidget(self.start_button)
        button_row.addWidget(self.stop_button)
        button_row.addWidget(self.reset_button)
        button_row.addWidget(reset_all_button)
        button_row.addWidget(refresh_button)
        button_row.addStretch(1)
        layout.addLayout(button_row)

        self.queue_status_label = QLabel("")
        self.queue_status_label.setWordWrap(True)
        self.queue_status_label.setProperty("class", "muted")
        layout.addWidget(self.queue_status_label)
        return group

    def _build_log_group(self) -> QWidget:
        group = QGroupBox("Process Log")
        layout = QVBoxLayout(group)
        button_row = QHBoxLayout()
        clear_button = QPushButton("Clear Log")
        clear_button.clicked.connect(lambda: self.log_output.clear())
        button_row.addWidget(clear_button)
        button_row.addStretch(1)
        layout.addLayout(button_row)

        self.log_output = QPlainTextEdit()
        self.log_output.setReadOnly(True)
        self.log_output.setPlaceholderText("Process output appears here.")
        layout.addWidget(self.log_output, 1)
        return group

    def _build_graphs_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(12)

        selector_group = QGroupBox("Graph View")
        selector_layout = QHBoxLayout(selector_group)
        self.graph_family_combo = QComboBox()
        for family in ANALYSIS_FAMILY_ORDER:
            self.graph_family_combo.addItem(MODEL_FAMILY_LABELS[family], family)
        self.graph_family_combo.currentIndexChanged.connect(self._on_graph_family_changed)
        self.graph_training_combo = QComboBox()
        self.graph_training_combo.currentIndexChanged.connect(
            lambda _index: self._refresh_graph_panel()
        )
        refresh_button = QPushButton("Refresh Graphs")
        refresh_button.clicked.connect(self._refresh_analysis_view)
        selector_layout.addWidget(QLabel("Training Kind"))
        selector_layout.addWidget(self.graph_family_combo)
        selector_layout.addWidget(QLabel("Scratch Training"))
        selector_layout.addWidget(self.graph_training_combo, 1)
        selector_layout.addWidget(refresh_button)
        layout.addWidget(selector_group)

        summary_row = QHBoxLayout()
        summary_row.setSpacing(12)
        profile_group = QGroupBox("Profile Summary")
        profile_form = QFormLayout(profile_group)
        self.graph_profile_labels = {
            "status": QLabel("-"),
            "started": QLabel("0"),
            "completed": QLabel("0"),
            "best_score": QLabel("-"),
            "latest_training": QLabel("-"),
        }
        profile_form.addRow("Status", self.graph_profile_labels["status"])
        profile_form.addRow("Scratch Trainings Started", self.graph_profile_labels["started"])
        profile_form.addRow("Completed", self.graph_profile_labels["completed"])
        profile_form.addRow("Best Score", self.graph_profile_labels["best_score"])
        profile_form.addRow("Latest Training #", self.graph_profile_labels["latest_training"])
        summary_row.addWidget(profile_group, 1)

        training_group = QGroupBox("Selected Training Summary")
        training_form = QFormLayout(training_group)
        self.graph_training_labels = {
            "training_number": QLabel("-"),
            "status": QLabel("-"),
            "experiment_name": QLabel("-"),
            "best_val_accuracy": QLabel("-"),
            "test_accuracy": QLabel("-"),
            "run_seconds": QLabel("-"),
            "parameter_count": QLabel("-"),
            "active_parameter_count": QLabel("-"),
            "forward_flops_per_sample": QLabel("-"),
            "active_nodes": QLabel("-"),
            "active_groups": QLabel("-"),
            "active_levels": QLabel("-"),
            "grow_events": QLabel("-"),
            "drop_events": QLabel("-"),
            "split_events": QLabel("-"),
            "merge_events": QLabel("-"),
            "epochs": QLabel("-"),
        }
        training_form.addRow("Training #", self.graph_training_labels["training_number"])
        training_form.addRow("Status", self.graph_training_labels["status"])
        training_form.addRow("Experiment", self.graph_training_labels["experiment_name"])
        training_form.addRow("Best Val Acc", self.graph_training_labels["best_val_accuracy"])
        training_form.addRow("Test Acc", self.graph_training_labels["test_accuracy"])
        training_form.addRow("Seconds", self.graph_training_labels["run_seconds"])
        training_form.addRow("Parameters", self.graph_training_labels["parameter_count"])
        training_form.addRow(
            "Active Parameters", self.graph_training_labels["active_parameter_count"]
        )
        training_form.addRow(
            "Forward FLOPs", self.graph_training_labels["forward_flops_per_sample"]
        )
        training_form.addRow("Active Nodes", self.graph_training_labels["active_nodes"])
        training_form.addRow("Active Groups", self.graph_training_labels["active_groups"])
        training_form.addRow("Active Levels", self.graph_training_labels["active_levels"])
        training_form.addRow("Epochs", self.graph_training_labels["epochs"])
        training_form.addRow("Grow Events (add+push)", self.graph_training_labels["grow_events"])
        training_form.addRow("Drop Events (prune+pull)", self.graph_training_labels["drop_events"])
        training_form.addRow("Split Events", self.graph_training_labels["split_events"])
        training_form.addRow("Merge Events", self.graph_training_labels["merge_events"])
        summary_row.addWidget(training_group, 1)
        layout.addLayout(summary_row)

        self.whole_score_chart = MetricsChartView(
            "Whole Analysis Score", "Score", "All Scratch Trainings"
        )
        self.whole_accuracy_chart = MetricsChartView(
            "Whole Analysis Accuracy", "Accuracy", "All Scratch Trainings"
        )
        self.whole_budget_chart = MetricsChartView(
            "Whole Analysis Training Amount", "Value", "All Scratch Trainings"
        )
        self.whole_optimization_chart = MetricsChartView(
            "Whole Analysis Learning Rate", "Value", "All Scratch Trainings"
        )
        self.whole_time_chart = MetricsChartView(
            "Whole Analysis Timing", "Seconds", "All Scratch Trainings"
        )
        self.whole_capacity_chart = MetricsChartView(
            "Whole Analysis Capacity", "Count", "All Scratch Trainings"
        )
        self.whole_structure_chart = MetricsChartView(
            "Whole Analysis Structure", "Count", "All Scratch Trainings"
        )
        self.whole_compute_chart = MetricsChartView(
            "Whole Analysis Compute", "FLOPs", "All Scratch Trainings"
        )
        self.whole_events_chart = MetricsChartView(
            "Whole Analysis Controller", "Count", "All Scratch Trainings"
        )

        self.profile_score_chart = MetricsChartView(
            "Profile Score", "Validation Score", "Scratch Training #"
        )
        self.profile_uncertainty_chart = MetricsChartView(
            "Profile Accuracy", "Accuracy", "Scratch Training #"
        )
        self.training_amount_chart = MetricsChartView(
            "Profile Training Amount", "Value", "Scratch Training #"
        )
        self.loss_chart = MetricsChartView("Loss", "Loss", "Epoch Progress")
        self.accuracy_chart = MetricsChartView("Accuracy", "Accuracy", "Epoch Progress")
        self.depth_chart = MetricsChartView("Depth Activity — Nodes per Level", "Node Count", "Epoch")
        self.pressure_lvl_chart = MetricsChartView(
            "Signal Pressure per Level", "Mean |Pressure|", "Epoch"
        )
        self.edit_chart = MetricsChartView("Edit Actions per Epoch", "Count", "Epoch")
        self.capacity_chart = MetricsChartView("Active Capacity", "Count", "Epoch")
        self.balance_chart = MetricsChartView(
            "Grow / Prune Balance", "Fraction of Groups", "Epoch"
        )
        self.lr_chart = MetricsChartView("Learning Rate", "LR", "Epoch Progress")

        self.graph_sections = QTabWidget()

        overview_tab = QWidget()
        overview_layout = QVBoxLayout(overview_tab)
        overview_layout.setSpacing(12)
        overview_highlights = QGridLayout()
        overview_highlights.setHorizontalSpacing(12)
        overview_highlights.setVerticalSpacing(12)
        overview_highlights.addWidget(self.whole_score_chart, 0, 0)
        overview_highlights.addWidget(self.whole_accuracy_chart, 0, 1)
        overview_highlights.addWidget(self.whole_time_chart, 1, 0)
        overview_highlights.addWidget(self.whole_capacity_chart, 1, 1)
        overview_layout.addLayout(overview_highlights)
        overview_secondary = QGridLayout()
        overview_secondary.setHorizontalSpacing(12)
        overview_secondary.setVerticalSpacing(12)
        overview_secondary.addWidget(self.whole_budget_chart, 0, 0)
        overview_secondary.addWidget(self.whole_optimization_chart, 0, 1)
        overview_secondary.addWidget(self.whole_structure_chart, 1, 0)
        overview_secondary.addWidget(self.whole_compute_chart, 1, 1)
        overview_secondary.addWidget(self.whole_events_chart, 2, 0, 1, 2)
        overview_layout.addLayout(overview_secondary)
        overview_scroll = QScrollArea()
        overview_scroll.setWidget(overview_tab)
        overview_scroll.setWidgetResizable(True)
        overview_scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        self.graph_sections.addTab(overview_scroll, "Overview")

        family_tab = QWidget()
        family_layout = QVBoxLayout(family_tab)
        family_layout.setSpacing(12)
        family_highlights = QGridLayout()
        family_highlights.setHorizontalSpacing(12)
        family_highlights.setVerticalSpacing(12)
        family_highlights.addWidget(self.profile_score_chart, 0, 0)
        family_highlights.addWidget(self.profile_uncertainty_chart, 0, 1)
        family_highlights.addWidget(self.training_amount_chart, 1, 0, 1, 2)
        family_layout.addLayout(family_highlights)

        # Parameter importance table — shows Spearman ρ of each hyperparameter vs objective.
        importance_group = QGroupBox("Parameter Importance")
        importance_layout = QVBoxLayout(importance_group)
        importance_hint = QLabel(
            "Spearman rank correlation (ρ) between each hyperparameter and the selected "
            "objective score across completed trials.  |ρ| > 0.3 is highlighted."
        )
        importance_hint.setWordWrap(True)
        importance_hint.setStyleSheet("color: #888888; font-size: 10px;")
        importance_layout.addWidget(importance_hint)
        self.importance_table = QTableWidget(0, 3)
        self.importance_table.setHorizontalHeaderLabels(["Parameter", "ρ (correlation)", "n"])
        self.importance_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self.importance_table.verticalHeader().setVisible(False)
        self.importance_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.importance_table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self.importance_table.setAlternatingRowColors(True)
        self.importance_table.setMinimumHeight(180)
        self.importance_table.setMaximumHeight(300)
        importance_layout.addWidget(self.importance_table)
        family_layout.addWidget(importance_group)

        coverage_group = QGroupBox("Coverage")
        coverage_layout = QVBoxLayout(coverage_group)
        self.coverage_summary_label = QLabel(
            "Coverage details update with the selected training kind."
        )
        self.coverage_summary_label.setWordWrap(True)
        coverage_layout.addWidget(self.coverage_summary_label)
        # Container widget that holds one ParameterHeatmapWidget per parameter
        self._coverage_cards_container = QWidget()
        self._coverage_cards_layout = QGridLayout(self._coverage_cards_container)
        self._coverage_cards_layout.setSpacing(8)
        self._coverage_cards_layout.setContentsMargins(0, 0, 0, 0)
        self._coverage_param_widgets: dict[str, ParameterHeatmapWidget] = {}
        heatmap_scroll = QScrollArea()
        heatmap_scroll.setWidget(self._coverage_cards_container)
        heatmap_scroll.setWidgetResizable(True)
        heatmap_scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        heatmap_scroll.setMinimumHeight(320)
        coverage_layout.addWidget(heatmap_scroll)
        family_layout.addWidget(coverage_group, 1)
        family_scroll = QScrollArea()
        family_scroll.setWidget(family_tab)
        family_scroll.setWidgetResizable(True)
        family_scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        self.graph_sections.addTab(family_scroll, "Family Trends")

        selected_tab = QWidget()
        selected_layout = QVBoxLayout(selected_tab)
        selected_layout.setSpacing(12)
        selected_grid = QGridLayout()
        selected_grid.setHorizontalSpacing(12)
        selected_grid.setVerticalSpacing(12)
        selected_grid.addWidget(self.loss_chart, 0, 0)
        selected_grid.addWidget(self.accuracy_chart, 0, 1)
        selected_grid.addWidget(self.depth_chart, 1, 0)
        selected_grid.addWidget(self.pressure_lvl_chart, 1, 1)
        selected_grid.addWidget(self.edit_chart, 2, 0)
        selected_grid.addWidget(self.capacity_chart, 2, 1)
        selected_grid.addWidget(self.balance_chart, 3, 0)
        selected_grid.addWidget(self.lr_chart, 3, 1)
        selected_layout.addLayout(selected_grid, 2)

        events_group = QGroupBox("Events")
        events_layout = QVBoxLayout(events_group)
        self.graph_events_text = QPlainTextEdit()
        self.graph_events_text.setReadOnly(True)
        self.graph_events_text.setMinimumHeight(220)
        events_layout.addWidget(self.graph_events_text)

        report_group = QGroupBox("Report")
        report_layout = QVBoxLayout(report_group)
        self.graph_report_text = QPlainTextEdit()
        self.graph_report_text.setReadOnly(True)
        self.graph_report_text.setMinimumHeight(220)
        report_layout.addWidget(self.graph_report_text)

        text_splitter = QSplitter(Qt.Orientation.Horizontal)
        text_splitter.addWidget(events_group)
        text_splitter.addWidget(report_group)
        text_splitter.setChildrenCollapsible(False)
        text_splitter.setSizes([1, 1])
        selected_layout.addWidget(text_splitter, 1)
        selected_scroll = QScrollArea()
        selected_scroll.setWidget(selected_tab)
        selected_scroll.setWidgetResizable(True)
        selected_scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        self.graph_sections.addTab(selected_scroll, "Selected Training")

        layout.addWidget(self.graph_sections, 1)
        return tab

    def _append_log(self, message: str) -> None:
        if self._closing:
            return
        try:
            self.log_output.appendPlainText(f"[{_timestamp()}] {message}")
            self.statusBar().showMessage(message, 5000)
        except RuntimeError:
            return

    def _poll(self) -> None:
        self._refresh_runs()
        self._refresh_analysis_view()
        self._analysis_step()

    def _on_dataset_mode_changed(self, _index: int) -> None:
        """No-op: dataset is always explored as a search dimension."""

    def _selected_dataset_mode(self) -> str:
        """Dataset is always 'all' — explored automatically as a search dimension."""
        return "all"

    def _available_datasets(self, *, force: bool = False) -> list[str]:
        """Return all datasets whose local files are present.

        Results are cached for 30 seconds to avoid hammering the filesystem
        (especially on OneDrive) on every poll tick.
        """
        import time

        now = time.monotonic()
        if force or (now - self._available_datasets_last_check) > 30.0:
            root = str(PROJECT_ROOT / "data")
            self._available_datasets_cache = sorted(
                name for name in DATASETS if check_dataset_availability(name, root).available
            )
            self._available_datasets_last_check = now
        return self._available_datasets_cache

    def _selected_datasets(self) -> list[str]:
        """All datasets — selection is automatic (all available ones)."""
        return self._available_datasets()

    def _active_dataset(self) -> str:
        """Current dataset: front of the queue, or first available, or cifar10."""
        if self._dataset_queue:
            return self._dataset_queue[0]
        available = self._available_datasets()
        return available[0] if available else "cifar10"

    def _analysis_settings(self) -> AnalysisSettings:
        # Dataset is always explored as a search dimension — no user choice needed.
        profile_name = _single_analysis_profile_name("all")
        target_hits = max(1, int(self.max_iterations_spin.value()))
        max_epochs = max(4, int(self.max_epochs_spin.value()))
        objective = (
            self.objective_combo.currentData()
            if hasattr(self, "objective_combo")
            else DEFAULT_OBJECTIVE
        )
        hardware = detect_hardware_plan(DEFAULT_AUTO_EPOCH_CAP)
        return AnalysisSettings(
            name=profile_name,
            dataset="all",
            data_root=str(PROJECT_ROOT / "data"),
            runs_root=str(PROJECT_ROOT / "runs"),
            max_batch_size=hardware.batch_size,
            auto_epoch_cap=hardware.training_cap,
            max_epochs=max_epochs,
            coverage_target=target_hits,
            objective=objective,
        )

    def _sync_analysis_context(self) -> None:
        settings = self._analysis_settings()
        self.profile_label.setText(_single_analysis_profile_name(self._selected_dataset_mode()))
        hardware = detect_hardware_plan(settings.auto_epoch_cap)
        self.hardware_label.setText(
            f"{hardware.label} | using {hardware.device} | batch size {hardware.batch_size} | "
            f"workers {hardware.num_workers} | coverage target: {settings.coverage_target}×"
        )
        selected = self._available_datasets()
        if self._dataset_queue:
            remaining = ", ".join(self._dataset_queue)
            self.queue_status_label.setText(
                f"Queue: [{remaining}] — {len(self._dataset_queue)} dataset(s) remaining."
            )
        elif selected:
            self.queue_status_label.setText(
                f"Available: {', '.join(selected)} — press Start to begin."
            )
        else:
            self.queue_status_label.setText("No datasets downloaded yet. Download at least one.")

    def _on_dataset_changed(self, _value: object = None) -> None:
        self._refresh_selected_dataset_status()
        if self._active_analysis_process() is None and not self.analysis_active_trials:
            self.analysis_profile_name = _single_analysis_profile_name(self._active_dataset())
            self.pending_resume = False
        self._refresh_analysis_view()

    def _refresh_selected_dataset_status(self) -> None:
        available = self._available_datasets(force=True)
        if not available:
            self.dataset_selected_status.setText("No datasets downloaded yet.")
            return
        root = str(PROJECT_ROOT / "data")
        lines = []
        for dataset in available:
            status = check_dataset_availability(dataset, root)
            spec = get_dataset_spec(dataset)
            readiness = "ready" if status.available else "missing"
            lines.append(f"{spec.name} ({spec.num_classes} cls): {readiness}")
        self.dataset_selected_status.setText("  |  ".join(lines))

    def _refresh_dataset_statuses(self) -> None:
        root = str(PROJECT_ROOT / "data")
        statuses = list_dataset_statuses(root)
        self.dataset_status_table.setRowCount(len(statuses))
        for row, status in enumerate(statuses):
            spec = get_dataset_spec(status.name)
            values = [
                status.name,
                "Yes" if status.available else "No",
                "Yes" if status.train_available else "No",
                "Yes" if status.test_available else "No",
                str(spec.num_classes),
                f"{spec.image_size}x{spec.image_size}",
                status.message,
            ]
            for column, value in enumerate(values):
                self.dataset_status_table.setItem(row, column, QTableWidgetItem(value))
        self.dataset_status_table.resizeRowsToContents()
        self._refresh_selected_dataset_status()
        self._sync_analysis_context()

    def _refresh_runs(self) -> None:
        self.run_summaries = scan_run_summaries(PROJECT_ROOT / "runs")

    def _find_run_summary(self, experiment_name: str) -> dict[str, object] | None:
        if not experiment_name:
            return None
        for summary in self.run_summaries:
            if str(summary.get("experiment_name")) == experiment_name:
                return summary
        return None

    def _active_analysis_process(self) -> QProcess | None:
        for process in self.active_processes:
            label = str(process.property("process_label") or "")
            if label.startswith("analysis:"):
                return process
        return None

    def _resume_profile_now(self, settings: AnalysisSettings) -> None:
        resume_analysis_profile(PROJECT_ROOT, settings)
        self.pending_resume = False
        self.analysis_profile_name = settings.name
        self._append_log(
            f"Analysis profile '{settings.name}' is active "
            f"(coverage target {settings.coverage_target}, max batch {settings.max_batch_size})."
        )
        self.tabs.setCurrentIndex(1)
        self._refresh_analysis_view()
        self._analysis_step()

    def _start_process(self, label: str, arguments: list[str]) -> None:
        if self._closing:
            return
        process = QProcess(self)
        process.setProperty("process_label", label)
        environment = QProcessEnvironment.systemEnvironment()
        existing = environment.value("PYTHONPATH", "")
        python_path = str(SRC_ROOT) if not existing else str(SRC_ROOT) + os.pathsep + existing
        environment.insert("PYTHONPATH", python_path)
        process.setProcessEnvironment(environment)
        process.setProgram(sys.executable)
        process.setArguments(arguments)
        process.setWorkingDirectory(str(PROJECT_ROOT))
        process.readyReadStandardOutput.connect(
            lambda process=process, label=label: self._read_process_output(process, label, False)
        )
        process.readyReadStandardError.connect(
            lambda process=process, label=label: self._read_process_output(process, label, True)
        )
        process.finished.connect(
            lambda exit_code, exit_status, process=process, label=label: self._process_finished(
                process,
                label,
                exit_code,
                exit_status,
            )
        )

        self.active_processes.append(process)
        command_preview = " ".join([sys.executable, *arguments])
        self._append_log(f"Starting {label}: {command_preview}")
        process.start()

    def _read_process_output(self, process: QProcess, label: str, is_error: bool) -> None:
        if self._closing:
            return
        buffer = process.readAllStandardError() if is_error else process.readAllStandardOutput()
        text = bytes(buffer).decode("utf-8", errors="replace").strip()
        if not text:
            return
        prefix = "stderr" if is_error else "stdout"
        for line in text.splitlines():
            self._append_log(f"{label} {prefix}: {line}")

    def _process_finished(
        self,
        process: QProcess,
        label: str,
        exit_code: int,
        exit_status: QProcess.ExitStatus,
    ) -> None:
        if process in self.active_processes:
            self.active_processes.remove(process)
        process.deleteLater()
        if self._closing:
            return

        profile_stopped_by_user = False
        active_profile_name = self.analysis_profile_name

        # Resolve which family (if any) this finished process belonged to.
        finished_family: str | None = None
        for family, fam_label in list(self.analysis_active_labels.items()):
            if fam_label == label:
                finished_family = family
                active_profile_name = (
                    self.analysis_active_profile_names.get(family) or self.analysis_profile_name
                )
                break

        if label.startswith("analysis:") and active_profile_name:
            profile_bundle = load_analysis_profile(PROJECT_ROOT, active_profile_name)
            profile = profile_bundle.get("profile", {})
            profile_stopped_by_user = (
                profile.get("status") == "stopped"
                and profile.get("stop_reason") == "stopped_by_user"
            )

        status_text = "successfully" if exit_code == 0 else f"with exit code {exit_code}"
        self._append_log(f"{label} finished {status_text}.")

        if label.startswith("download:"):
            self._refresh_dataset_statuses()

        if finished_family is not None and active_profile_name:
            active_trial = self.analysis_active_trials.get(finished_family)
            if active_trial is not None:
                run_summary = None
                run_dir = None
                if exit_code == 0 and exit_status == QProcess.ExitStatus.NormalExit:
                    self._refresh_runs()
                    located = self._find_run_summary(str(active_trial.get("experiment_name", "")))
                    if located is not None:
                        run_summary = dict(located)
                        run_dir = str(located.get("run_dir", ""))
                finalize_analysis_trial(
                    PROJECT_ROOT,
                    active_profile_name,
                    int(active_trial["trial_id"]),
                    run_summary=run_summary,
                    run_dir=run_dir,
                    status="completed"
                    if run_summary is not None
                    else ("interrupted" if profile_stopped_by_user else "failed"),
                    failure_reason=""
                    if run_summary is not None
                    else (
                        "stopped_by_user"
                        if profile_stopped_by_user
                        else f"process_exit_{exit_code}"
                    ),
                )
                self.analysis_active_trials.pop(finished_family, None)
                self.analysis_active_labels.pop(finished_family, None)
                self.analysis_active_profile_names.pop(finished_family, None)

        self._refresh_runs()
        self._refresh_analysis_view()

        if (
            label.startswith("analysis:")
            and self.pending_resume
            and not self._closing
            and self._active_analysis_process() is None
            and not self.analysis_active_trials
        ):
            self._append_log("Resume queue is starting the next scratch training.")
            self._resume_profile_now(self._analysis_settings())
            return

        if not profile_stopped_by_user and (
            exit_code != 0 or exit_status != QProcess.ExitStatus.NormalExit
        ):
            self._append_log(f"Trial failed (exit code {exit_code}) — continuing to next trial.")

        # If this was an analysis process and the profile is still running, launch next trial.
        if label.startswith("analysis:") and not profile_stopped_by_user and not self._closing:
            self._analysis_step()

    def _download_dataset(self) -> None:
        root = str(PROJECT_ROOT / "data")
        for dataset in sorted(DATASETS.keys()):
            self._start_process(
                f"download:{dataset}",
                [
                    "-m",
                    "adaptive_layers.cli",
                    "download-dataset",
                    "--dataset",
                    dataset,
                    "--root",
                    root,
                ],
            )

    def _start_or_resume_analysis(self) -> None:
        active_process = self._active_analysis_process()
        if active_process is not None or self.analysis_active_trials:
            self.pending_resume = True
            self.tabs.setCurrentIndex(1)
            self._append_log(
                "Resume queued. The next training will start after the current one finishes."
            )
            self._refresh_analysis_view()
            return

        # Build queue from ALL available (downloaded) datasets
        ready = self._available_datasets()
        if not ready:
            self.tabs.setCurrentIndex(0)
            QMessageBox.warning(
                self,
                "No Datasets Downloaded",
                "No datasets are downloaded yet.\nUse 'Download All' on the Dataset tab first.",
            )
            return

        if not self._dataset_queue:
            self._dataset_queue = list(ready)
            self._append_log(f"Starting analysis queue: {', '.join(self._dataset_queue)}")

        settings = self._analysis_settings()
        ensure_analysis_profile(PROJECT_ROOT, settings)
        self.analysis_profile_name = settings.name
        self._append_log(
            f"Profile '{settings.name}' - coverage target {settings.coverage_target}, "
            f"dataset '{settings.dataset}'."
        )
        self._resume_profile_now(settings)

    def _reset_all_profiles_and_runs(self) -> None:
        if self._active_analysis_process() is not None or self.analysis_active_trials:
            QMessageBox.warning(
                self,
                "Cannot Reset",
                "Stop all running analysis before resetting.",
            )
            return
        answer = QMessageBox.question(
            self,
            "Reset Everything",
            "Delete pop/adaptive profile history and non-full training run folders?\n\n"
            "Completed full-block baselines will be kept.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        profiles_root = PROJECT_ROOT / "profiles"
        runs_root = PROJECT_ROOT / "runs"

        def _force_remove(func, path, _exc_info):
            # Called by shutil.rmtree when a file/dir can't be removed.
            # Clear the read-only bit (common on OneDrive) and retry.
            try:
                os.chmod(path, 0o777)
                func(path)
            except OSError:
                pass

        if profiles_root.exists():
            for profile_dir in profiles_root.iterdir():
                if profile_dir.is_dir():
                    reset_analysis_profile(
                        PROJECT_ROOT,
                        profile_dir.name,
                        preserve_model_families={"full_block"},
                    )
        else:
            profiles_root.mkdir(exist_ok=True)
        if runs_root.exists():
            for run_dir in runs_root.iterdir():
                if run_dir.is_dir() and "full_block" not in run_dir.name:
                    shutil.rmtree(run_dir, onerror=_force_remove)
        else:
            runs_root.mkdir(exist_ok=True)
        self._dataset_queue = []
        self.analysis_profile_trials = []
        self.run_summaries = []
        self._append_log(
            "Pop/adaptive profile history and run data deleted. Full-block baselines kept."
        )
        self._refresh_runs()
        self._refresh_analysis_view()

    def _reset_analysis_profile(self) -> None:
        if self._active_analysis_process() is not None or self.analysis_active_trials:
            QMessageBox.warning(
                self,
                "Cannot Reset",
                "Stop the running analysis before resetting the profile.",
            )
            return
        if not self.analysis_profile_name:
            self._sync_analysis_context()
        profile_name = self.analysis_profile_name
        if not profile_name:
            return
        answer = QMessageBox.question(
            self,
            "Reset Profile",
            f"Delete pop/adaptive trial history for profile '{profile_name}'?\n\n"
            "Completed full-block baselines will be kept.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        reset_analysis_profile(
            PROJECT_ROOT,
            profile_name,
            preserve_model_families={"full_block"},
        )
        self._append_log(
            f"Profile '{profile_name}' reset - pop/adaptive history cleared; full baselines kept."
        )
        self._refresh_analysis_view()

    def _stop_analysis(self) -> None:
        if not self.analysis_profile_name:
            return
        self.pending_resume = False
        stop_analysis_profile(PROJECT_ROOT, self.analysis_profile_name, "stopped_by_user")
        for process in list(self.active_processes):
            label = str(process.property("process_label") or "")
            if label.startswith("analysis:"):
                process.terminate()
        self._append_log(f"Analysis profile '{self.analysis_profile_name}' stopped.")
        self._refresh_analysis_view()

    def _analysis_step(self) -> None:
        # Allow up to one active trial per model family (2 families → up to 2 concurrent trials).
        if not self.analysis_profile_name:
            self._sync_analysis_context()
        if not self.analysis_profile_name:
            return
        profile_bundle = load_analysis_profile(PROJECT_ROOT, self.analysis_profile_name)
        profile = profile_bundle.get("profile", {})

        # If the current profile is done (or not running), advance the dataset queue
        if not profile or profile.get("status") != "running":
            if (
                self._dataset_queue
                and len(self._dataset_queue) > 1
                and not self.analysis_active_trials
            ):
                finished = self._dataset_queue.pop(0)
                self._append_log(
                    f"Dataset '{finished}' profile complete. "
                    f"Advancing to '{self._dataset_queue[0]}'."
                )
                settings = self._analysis_settings()  # now points to next in queue
                ensure_analysis_profile(PROJECT_ROOT, settings)
                self._resume_profile_now(settings)
                return
            return

        # Determine which families don't have an active trial already.
        active_families = set(self.analysis_active_trials.keys())
        for family in ANALYSIS_FAMILY_ORDER:
            if family in active_families:
                continue  # already running for this family
            trial = prepare_next_analysis_trial(PROJECT_ROOT, self.analysis_profile_name)
            if trial is None:
                # Profile hit its trial cap — advance queue if no active trials remain.
                if not self.analysis_active_trials:
                    if self._dataset_queue and len(self._dataset_queue) > 1:
                        finished = self._dataset_queue.pop(0)
                        self._append_log(
                            f"Profile for '{finished}' reached trial cap. "
                            f"Moving on to '{self._dataset_queue[0]}'."
                        )
                        settings = self._analysis_settings()
                        ensure_analysis_profile(PROJECT_ROOT, settings)
                        self._resume_profile_now(settings)
                return  # no more trials available right now (coverage done or cap hit)

            trial_family = str(trial.get("model_family", ANALYSIS_FAMILY_ORDER[0]))
            if trial_family in self.analysis_active_trials:
                # The next trial is for a family that's already running; skip for now.
                continue

            label = f"analysis:{self.analysis_profile_name}:{trial['trial_code']}"
            self.analysis_active_trials[trial_family] = trial
            self.analysis_active_profile_names[trial_family] = self.analysis_profile_name
            self.analysis_active_labels[trial_family] = label
            self._select_graph_focus(
                family=trial_family,
                trial_id=int(trial.get("trial_id", 0)),
            )
            self.tabs.setCurrentIndex(1)
            self._start_process(
                label,
                ["-m", "adaptive_layers.cli", "train", "--config", str(trial["config_path"])],
            )
            self._refresh_analysis_view()
            break  # started one; call again to potentially start the other family too
        else:
            return  # loop exhausted — all families have active trials or nothing to start
        # Recursively attempt to fill the remaining family slot (depth ≤ 2).
        self._analysis_step()

    def _load_profile_bundle(self) -> tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]]]:
        if not self.analysis_profile_name:
            return {}, {}, []
        profile_bundle = load_analysis_profile(PROJECT_ROOT, self.analysis_profile_name)
        profile = profile_bundle.get("profile", {})
        summary = dict(profile_bundle.get("summary", {}))
        if not summary and profile:
            summary = refresh_analysis_summary(PROJECT_ROOT, self.analysis_profile_name)
        trials = list(profile_bundle.get("trials", []))
        return profile, summary, trials

    def _refresh_analysis_view(self) -> None:
        self._sync_analysis_context()
        profile, summary, trials = self._load_profile_bundle()
        self.analysis_profile_trials = trials

        status_text = str(summary.get("status", profile.get("status", "idle")))
        active_analysis_process = self._active_analysis_process()
        has_active_training = active_analysis_process is not None or bool(
            self.analysis_active_trials
        )
        has_trials = bool(trials)
        summary_done = bool(summary.get("done", False)) or status_text == "completed"

        if self.pending_resume and has_active_training and status_text == "stopped":
            ui_state = "resume_queued"
        elif has_active_training and status_text == "stopped":
            ui_state = "stopping_current_training"
        elif has_active_training:
            ui_state = "running"
        elif summary_done:
            ui_state = "completed"
        elif has_trials:
            ui_state = "resumable"
        else:
            ui_state = "ready"

        status_labels = {
            "ready": "Ready",
            "resumable": "Stopped",
            "running": "Running",
            "completed": "Completed",
            "stopping_current_training": "Stopping Current Training",
            "resume_queued": "Resume Queued",
        }
        self.analysis_status_label.setText(status_labels.get(ui_state, status_text))
        completed_trials = int(summary.get("completed_trials", 0))
        coverage_fraction = float(summary.get("coverage_fraction", 0.0))
        # Accept both new 'coverage_target' and legacy 'target_bucket_hits' from old profiles.
        target_hits = int(
            summary.get(
                "coverage_target",
                summary.get("target_bucket_hits", self.max_iterations_spin.value()),
            )
        )
        self.analysis_completed_label.setText(f"{completed_trials}")
        self.analysis_target_label.setText(f"{coverage_fraction * 100:.1f}% @ {target_hits}x")
        self.analysis_next_model_label.setText(
            MODEL_FAMILY_LABELS.get(
                str(summary.get("next_model_family", "-")),
                str(summary.get("next_model_family", "-")),
            )
        )
        # Prefer the in-memory active-trials dict (most up-to-date), then fall
        # back to "running" records in JSON (covers the ~1 s dispatch gap).
        # When neither source has data we keep the last known value so the label
        # never flickers to "-" between one trial finishing and the next starting.
        # Only reset to "-" when the profile is genuinely idle or stopped.
        active_trial_sources = list(self.analysis_active_trials.values())
        if not active_trial_sources:
            active_trial_sources = [t for t in trials if t.get("status") == "running"]
        if active_trial_sources:
            epoch_strs = [
                str(int(t.get("params", {}).get("epochs") or 0) or "-")
                for t in active_trial_sources
            ]
            self._last_epoch_display = " / ".join(epoch_strs)
        elif status_text in ("idle", "stopped", "completed"):
            self._last_epoch_display = "-"
        # else: transitioning between trials — keep the last known value
        self.analysis_active_epochs_label.setText(self._last_epoch_display)
        coverage = summary.get("coverage", {})
        self.analysis_coverage_full_label.setText(
            f"{100.0 * float(coverage.get('full_block', 0.0)):.1f}%"
        )
        self.analysis_coverage_popup_label.setText(
            f"{100.0 * float(coverage.get('pop_up_graph', 0.0)):.1f}%"
        )
        self.analysis_best_full_label.setText(
            "-"
            if summary.get("best_score", {}).get("full_block") is None
            else f"{float(summary['best_score']['full_block']):.4f}"
        )
        self.analysis_best_popup_label.setText(
            "-"
            if summary.get("best_score", {}).get("pop_up_graph") is None
            else f"{float(summary['best_score']['pop_up_graph']):.4f}"
        )

        controls_locked = has_active_training
        self.max_iterations_spin.setEnabled(not controls_locked)
        self.max_epochs_spin.setEnabled(not controls_locked)

        if ui_state == "running":
            self.start_button.setText("Analysis Running")
            self.start_button.setEnabled(False)
        elif ui_state == "resume_queued":
            self.start_button.setText("Resume Queued")
            self.start_button.setEnabled(False)
        elif ui_state == "stopping_current_training":
            self.start_button.setText("Queue Resume")
            self.start_button.setEnabled(True)
        elif ui_state == "resumable":
            self.start_button.setText("Resume Analysis")
            self.start_button.setEnabled(True)
        elif ui_state == "completed":
            self.start_button.setText("Start New Analysis")
            self.start_button.setEnabled(True)
        else:
            self.start_button.setText("Start New Analysis")
            self.start_button.setEnabled(True)

        if ui_state == "resume_queued":
            self.stop_button.setText("Cancel Queued Resume")
            self.stop_button.setEnabled(True)
        elif ui_state in {"running", "stopping_current_training"}:
            self.stop_button.setText("Stop Analysis")
            self.stop_button.setEnabled(True)
        else:
            self.stop_button.setText("Stop Analysis")
            self.stop_button.setEnabled(False)

        # For graph panel focus, use the first (or only) active trial.
        first_active_trial = next(iter(self.analysis_active_trials.values()), None)
        preferred_family = (
            str(first_active_trial.get("model_family", ""))
            if first_active_trial is not None
            else None
        )
        preferred_trial_id = (
            int(first_active_trial.get("trial_id", 0)) if first_active_trial is not None else None
        )
        self._refresh_graph_panel(
            profile=profile,
            summary=summary,
            preferred_family=preferred_family,
            preferred_trial_id=preferred_trial_id,
        )

    def _selected_graph_family(self) -> str:
        value = self.graph_family_combo.currentData()
        return str(value or ANALYSIS_FAMILY_ORDER[0])

    def _selected_graph_trial_id(self) -> int | None:
        value = self.graph_training_combo.currentData()
        return int(value) if value is not None else None

    def _select_graph_focus(self, family: str, trial_id: int | None) -> None:
        family_index = self.graph_family_combo.findData(family)
        if family_index >= 0:
            self.graph_family_combo.blockSignals(True)
            self.graph_family_combo.setCurrentIndex(family_index)
            self.graph_family_combo.blockSignals(False)
        self._populate_graph_training_selector(family, preferred_trial_id=trial_id)

    def _populate_graph_training_selector(
        self, family: str, preferred_trial_id: int | None = None
    ) -> None:
        family_trials = [
            trial for trial in self.analysis_profile_trials if trial.get("model_family") == family
        ]
        current_trial_id = self._selected_graph_trial_id()
        target_trial_id = preferred_trial_id if preferred_trial_id is not None else current_trial_id
        self.graph_training_combo.blockSignals(True)
        self.graph_training_combo.clear()
        for trial in family_trials:
            label = (
                f"Training #{trial.get('family_trial_number', '-')} | "
                f"{trial.get('status', '')} | "
                f"{trial.get('experiment_name', '')}"
            )
            self.graph_training_combo.addItem(label, int(trial.get("trial_id", 0)))
        if family_trials:
            target_index = len(family_trials) - 1
            if target_trial_id is not None:
                for index in range(self.graph_training_combo.count()):
                    if self.graph_training_combo.itemData(index) == target_trial_id:
                        target_index = index
                        break
            self.graph_training_combo.setCurrentIndex(target_index)
        self.graph_training_combo.blockSignals(False)

    def _on_graph_family_changed(self) -> None:
        self._populate_graph_training_selector(self._selected_graph_family())
        profile, summary, _trials = self._load_profile_bundle()
        self._refresh_graph_panel(profile=profile, summary=summary)

    def _analysis_trial_artifacts(self, trial: dict[str, Any]) -> dict[str, Any] | None:
        run_dir_raw = str(trial.get("run_dir", "")).strip()
        if not run_dir_raw:
            located = self._find_run_summary(str(trial.get("experiment_name", "")))
            if located is not None:
                run_dir_raw = str(located.get("run_dir", "")).strip()
        if not run_dir_raw:
            return None

        run_dir = Path(run_dir_raw)
        if not run_dir.exists():
            return None

        summary_path = run_dir / "summary.json"
        metrics_path = run_dir / "metrics.jsonl"
        progress_path = run_dir / "progress.jsonl"
        events_path = run_dir / "events.jsonl"
        report_path = run_dir / "report.md"
        metrics = load_jsonl_frame(metrics_path)
        progress = load_jsonl_frame(progress_path)
        summary = (
            json.loads(summary_path.read_text(encoding="utf-8-sig"))
            if summary_path.exists()
            else {}
        )

        if not summary:
            located = self._find_run_summary(str(trial.get("experiment_name", "")))
            summary = dict(located) if located is not None else {}

        summary.setdefault("status", str(trial.get("status", "configured")))
        summary.setdefault("run_seconds", trial.get("run_seconds", 0.0))
        summary.setdefault("experiment_name", str(trial.get("experiment_name", "")))
        summary.setdefault("family_trial_number", int(trial.get("family_trial_number", 0)))
        summary.setdefault("run_name", run_dir.name)

        return {
            "summary": summary,
            "metrics": metrics,
            "progress": progress,
            "events_text": (
                events_path.read_text(encoding="utf-8-sig") if events_path.exists() else ""
            ),
            "report_text": report_path.read_text(encoding="utf-8")
            if report_path.exists()
            else "Training report will appear here after the scratch training completes.",
        }

    def _trial_snapshot(self, trial: dict[str, Any]) -> dict[str, Any]:
        payload: dict[str, Any] = {}
        located = self._find_run_summary(str(trial.get("experiment_name", "")))
        if located is not None:
            payload.update(dict(located))
        if isinstance(trial.get("summary"), dict):
            payload.update(dict(trial["summary"]))
        payload.setdefault("score", trial.get("score"))
        payload.setdefault("best_val_accuracy", trial.get("best_val_accuracy"))
        payload.setdefault("test_accuracy", trial.get("test_accuracy"))
        payload.setdefault("run_seconds", trial.get("run_seconds"))
        payload.setdefault("parameter_count", trial.get("parameter_count"))
        payload.setdefault("active_parameter_count", trial.get("active_parameter_count"))
        payload.setdefault("forward_flops_per_sample", trial.get("forward_flops_per_sample"))
        payload.setdefault("grow_events", trial.get("grow_events"))
        payload.setdefault("drop_events", trial.get("drop_events"))
        payload.setdefault("split_events", trial.get("split_events"))
        payload.setdefault("merge_events", trial.get("merge_events"))
        payload.setdefault("active_nodes", trial.get("active_nodes"))
        payload.setdefault("active_groups", trial.get("active_groups"))
        payload.setdefault("active_levels", trial.get("active_levels"))
        payload.setdefault("epochs", trial.get("params", {}).get("epochs"))
        payload.setdefault("learning_rate", trial.get("params", {}).get("learning_rate"))
        payload.setdefault(
            "batch_size", trial.get("batch_size", trial.get("params", {}).get("batch_size"))
        )
        payload.setdefault("experiment_name", trial.get("experiment_name", ""))
        payload.setdefault("family_trial_number", trial.get("family_trial_number", 0))
        payload.setdefault("status", trial.get("status", "configured"))
        return payload

    def _build_whole_analysis_frame(self, trials: list[dict[str, Any]]) -> pd.DataFrame:
        rows: list[dict[str, float]] = []
        best_so_far = {family: float("nan") for family in ANALYSIS_FAMILY_ORDER}
        overall_best = float("nan")

        for global_index, trial in enumerate(
            sorted(trials, key=lambda row: int(row.get("trial_id", 0))), start=1
        ):
            family = str(trial.get("model_family", ""))
            if family not in ANALYSIS_FAMILY_ORDER:
                continue

            snapshot = self._trial_snapshot(trial)
            row: dict[str, float] = {"global_training": float(global_index)}
            for family_name in ANALYSIS_FAMILY_ORDER:
                for metric_name in (
                    "score",
                    "best_val_accuracy",
                    "test_accuracy",
                    "epochs",
                    "learning_rate",
                    "batch_size",
                    "run_seconds",
                    "parameter_count",
                    "active_parameter_count",
                    "active_nodes",
                    "active_groups",
                    "active_levels",
                    "forward_flops_per_sample",
                    "grow_events",
                    "drop_events",
                    "split_events",
                    "merge_events",
                    "best_score_so_far",
                ):
                    row[f"{family_name}_{metric_name}"] = float("nan")

            score_value = _as_float(snapshot.get("score"))
            if pd.notna(score_value):
                previous_best = best_so_far[family]
                best_so_far[family] = (
                    score_value if pd.isna(previous_best) else max(previous_best, score_value)
                )
                overall_best = (
                    score_value if pd.isna(overall_best) else max(overall_best, score_value)
                )

            row[f"{family}_score"] = score_value
            row[f"{family}_best_val_accuracy"] = _as_float(snapshot.get("best_val_accuracy"))
            row[f"{family}_test_accuracy"] = _as_float(snapshot.get("test_accuracy"))
            row[f"{family}_epochs"] = _as_float(snapshot.get("epochs"))
            row[f"{family}_learning_rate"] = _as_float(snapshot.get("learning_rate"))
            row[f"{family}_batch_size"] = _as_float(snapshot.get("batch_size"))
            row[f"{family}_run_seconds"] = _as_float(snapshot.get("run_seconds"))
            row[f"{family}_parameter_count"] = _as_float(snapshot.get("parameter_count"))
            row[f"{family}_active_parameter_count"] = _as_float(
                snapshot.get("active_parameter_count")
            )
            row[f"{family}_active_nodes"] = _as_float(snapshot.get("active_nodes"))
            row[f"{family}_active_groups"] = _as_float(snapshot.get("active_groups"))
            row[f"{family}_active_levels"] = _as_float(snapshot.get("active_levels"))
            row[f"{family}_forward_flops_per_sample"] = _as_float(
                snapshot.get("forward_flops_per_sample")
            )
            row[f"{family}_grow_events"] = _as_float(snapshot.get("grow_events"))
            row[f"{family}_drop_events"] = _as_float(snapshot.get("drop_events"))
            row[f"{family}_split_events"] = _as_float(snapshot.get("split_events"))
            row[f"{family}_merge_events"] = _as_float(snapshot.get("merge_events"))
            seconds = _as_float(snapshot.get("run_seconds"))
            score = score_value
            row[f"{family}_score_per_hour"] = (
                (score * 3600.0 / seconds)
                if pd.notna(score) and pd.notna(seconds) and seconds > 0
                else float("nan")
            )
            active_params = _as_float(snapshot.get("active_parameter_count"))
            row[f"{family}_score_per_million_active_params"] = (
                (score / (active_params / 1_000_000.0))
                if pd.notna(score) and pd.notna(active_params) and active_params > 0
                else float("nan")
            )
            row[f"{family}_best_score_so_far"] = best_so_far[family]
            row["overall_best_score_so_far"] = overall_best
            rows.append(row)

        return pd.DataFrame(rows)

    def _build_live_training_frame(
        self, metrics: pd.DataFrame, progress: pd.DataFrame
    ) -> pd.DataFrame:
        rows: list[dict[str, float]] = []
        if not metrics.empty:
            for row in metrics.to_dict(orient="records"):
                rows.append(
                    {
                        "x": float(row.get("epoch", 0.0)),
                        "train_loss": float(row.get("train_loss", float("nan"))),
                        "train_accuracy": float(row.get("train_accuracy", float("nan"))),
                        "val_loss": float(row.get("val_loss", float("nan"))),
                        "val_accuracy": float(row.get("val_accuracy", float("nan"))),
                        "learning_rate": float(row.get("learning_rate", float("nan"))),
                        "epoch_seconds": float(row.get("epoch_seconds", float("nan"))),
                    }
                )
        if not progress.empty:
            for row in progress.to_dict(orient="records"):
                payload: dict[str, float] = {
                    "x": float(row.get("epoch_progress", row.get("epoch", 0.0))),
                }
                phase = str(row.get("phase", ""))
                if phase == "train":
                    payload["train_loss"] = float(row.get("loss", float("nan")))
                    payload["train_accuracy"] = float(row.get("accuracy", float("nan")))
                    payload["learning_rate"] = float(row.get("learning_rate", float("nan")))
                elif phase == "validation":
                    payload["val_loss"] = float(row.get("loss", float("nan")))
                    payload["val_accuracy"] = float(row.get("accuracy", float("nan")))
                rows.append(payload)
        if not rows:
            return pd.DataFrame()
        frame = pd.DataFrame(rows)
        return frame.sort_values("x", kind="stable").reset_index(drop=True)

    def _clear_graphs(self) -> None:
        empty = pd.DataFrame()
        for label in self.graph_profile_labels.values():
            label.setText("-")
        for label in self.graph_training_labels.values():
            label.setText("-")
        self.whole_score_chart.set_series(empty, "global_training", [])
        self.whole_accuracy_chart.set_series(empty, "global_training", [])
        self.whole_budget_chart.set_series(empty, "global_training", [])
        self.whole_optimization_chart.set_series(empty, "global_training", [])
        self.whole_time_chart.set_series(empty, "global_training", [])
        self.whole_capacity_chart.set_series(empty, "global_training", [])
        self.whole_structure_chart.set_series(empty, "global_training", [])
        self.whole_compute_chart.set_series(empty, "global_training", [])
        self.whole_events_chart.set_series(empty, "global_training", [])
        self.profile_score_chart.set_series(empty, "training_number", [])
        self.profile_uncertainty_chart.set_series(empty, "training_number", [])
        self.training_amount_chart.set_series(empty, "training_number", [])
        self.loss_chart.set_series(empty, "x", [])
        self.accuracy_chart.set_series(empty, "x", [])
        self.depth_chart.set_series(empty, "epoch", [])
        self.pressure_lvl_chart.set_series(empty, "epoch", [])
        self.edit_chart.set_series(empty, "epoch", [])
        self.capacity_chart.set_series(empty, "epoch", [])
        self.balance_chart.set_series(empty, "epoch", [])
        self.lr_chart.set_series(empty, "x", [])
        self.graph_events_text.clear()
        self.graph_report_text.clear()
        self.coverage_summary_label.setText(
            "Coverage details update with the selected training kind."
        )
        # Clear all parameter cards
        for widget in self._coverage_param_widgets.values():
            widget.setParent(None)  # type: ignore[call-overload]
        self._coverage_param_widgets.clear()

    def _update_coverage_table(self, profile: dict[str, Any], family: str) -> None:
        settings_payload = dict(profile.get("settings", {}))
        rows = coverage_table_rows_from_payload(
            settings_payload,
            self.analysis_profile_trials,
            family,
        )
        if not rows:
            self.coverage_summary_label.setText("No coverage data yet.")
            for widget in self._coverage_param_widgets.values():
                widget.setParent(None)  # type: ignore[call-overload]
            self._coverage_param_widgets.clear()
            return

        covered_cells = sum(1 for row in rows if bool(row.get("covered", False)))
        total_cells = len(rows)
        # Count distinct parameters and how many are fully covered
        params_in_rows = list(dict.fromkeys(str(r["parameter"]) for r in rows))
        n_params = len(params_in_rows)
        # A parameter is "covered" when all its cells are above threshold
        cells_by_param: dict[str, list[dict]] = {}
        for row in rows:
            cells_by_param.setdefault(str(row["parameter"]), []).append(row)
        fully_covered = sum(
            1 for p, cells in cells_by_param.items() if all(c.get("covered") for c in cells)
        )
        epoch_depth = epoch_coverage_depth_from_payload(
            settings_payload,
            self.analysis_profile_trials,
            family,
        )
        self.coverage_summary_label.setText(
            f"{MODEL_FAMILY_LABELS.get(family, family)}: "
            f"{fully_covered}/{n_params} axes fully covered "
            f"({covered_cells}/{total_cells} probe points "
            f"{100.0 * covered_cells / max(total_cells, 1):.1f}%) — "
            + (
                f"epoch depth: {epoch_depth:,}"
                if rows
                else "epoch depth: none"
            )
        )

        # Group rows by parameter
        params_order: list[str] = []
        cells_by_param: dict[str, list[dict]] = {}
        for row in rows:
            p = str(row["parameter"])
            if p not in cells_by_param:
                params_order.append(p)
                cells_by_param[p] = []
            cells_by_param[p].append(row)

        # Rebuild only changed cards; add new ones; remove stale ones
        stale = set(self._coverage_param_widgets) - set(params_order)
        for p in stale:
            self._coverage_param_widgets.pop(p).setParent(None)  # type: ignore[call-overload]

        cols = 3
        for idx, param in enumerate(params_order):
            cells = cells_by_param[param]
            if param in self._coverage_param_widgets:
                self._coverage_param_widgets[param].set_buckets(cells)
            else:
                card = ParameterHeatmapWidget(param, cells)
                self._coverage_param_widgets[param] = card
                row_i, col_i = divmod(idx, cols)
                self._coverage_cards_layout.addWidget(card, row_i, col_i)

        # Re-place all cards so order is always correct
        for idx, param in enumerate(params_order):
            row_i, col_i = divmod(idx, cols)
            self._coverage_cards_layout.addWidget(self._coverage_param_widgets[param], row_i, col_i)

    def _update_importance_table(self, family: str) -> None:
        if not hasattr(self, "importance_table"):
            return
        objective = (
            self.objective_combo.currentData()
            if hasattr(self, "objective_combo")
            else DEFAULT_OBJECTIVE
        )
        rows = param_importance(self.analysis_profile_trials, family, objective)
        self.importance_table.setRowCount(len(rows))
        for row_i, entry in enumerate(rows):
            rho = entry["rho"]
            direction = "▲ higher→better" if rho > 0 else "▼ lower→better"
            color = (
                QColor("#2ecc71")
                if rho > 0.3
                else QColor("#e74c3c")
                if rho < -0.3
                else QColor("#888888")
            )
            param_item = QTableWidgetItem(entry["parameter"].replace("_", " "))
            rho_item = QTableWidgetItem(f"{rho:+.3f}  {direction}")
            rho_item.setForeground(color)
            n_item = QTableWidgetItem(str(entry["n"]))
            for col_i, item in enumerate((param_item, rho_item, n_item)):
                self.importance_table.setItem(row_i, col_i, item)
        if not rows:
            self.importance_table.setRowCount(1)
            self.importance_table.setItem(
                0, 0, QTableWidgetItem("Need ≥3 completed trials to compute importance.")
            )
            self.importance_table.setSpan(0, 0, 1, 3)

    def _refresh_graph_panel(
        self,
        profile: dict[str, Any] | None = None,
        summary: dict[str, Any] | None = None,
        preferred_family: str | None = None,
        preferred_trial_id: int | None = None,
    ) -> None:
        if not hasattr(self, "graph_family_combo"):
            return

        family = preferred_family or self._selected_graph_family()
        self._select_graph_focus(family, preferred_trial_id)
        family = self._selected_graph_family()
        self._update_coverage_table(profile or {}, family)
        self._update_importance_table(family)
        family_trials = [
            trial for trial in self.analysis_profile_trials if trial.get("model_family") == family
        ]
        current_summary = summary or {}

        self.graph_profile_labels["status"].setText(str(current_summary.get("status", "idle")))
        self.graph_profile_labels["started"].setText(str(len(family_trials)))
        self.graph_profile_labels["completed"].setText(
            str(sum(1 for trial in family_trials if trial.get("status") == "completed"))
        )
        best_score = current_summary.get("best_score", {}).get(family)
        self.graph_profile_labels["best_score"].setText(
            "-" if best_score is None else f"{float(best_score):.4f}"
        )
        latest_training = (
            family_trials[-1].get("family_trial_number", len(family_trials))
            if family_trials
            else "-"
        )
        self.graph_profile_labels["latest_training"].setText(str(latest_training))

        whole_frame = self._build_whole_analysis_frame(self.analysis_profile_trials)
        self.whole_score_chart.set_series(
            whole_frame,
            "global_training",
            [
                ("full_block_score", "Full Block Score", CHART_COLORS["primary"]),
                ("pop_up_graph_score", "Pop Up Graph Score", CHART_COLORS["validation"]),
                (
                    "full_block_best_score_so_far",
                    "Full Block Best So Far",
                    CHART_COLORS["secondary"],
                ),
                (
                    "pop_up_graph_best_score_so_far",
                    "Pop Up Graph Best So Far",
                    CHART_COLORS["accent"],
                ),
                ("overall_best_score_so_far", "Overall Best So Far", CHART_COLORS["teal"]),
            ],
        )
        self.whole_accuracy_chart.set_series(
            whole_frame,
            "global_training",
            [
                (
                    "full_block_best_val_accuracy",
                    "Full Block Val Accuracy",
                    CHART_COLORS["primary"],
                ),
                (
                    "pop_up_graph_best_val_accuracy",
                    "Pop Up Graph Val Accuracy",
                    CHART_COLORS["validation"],
                ),
                ("full_block_test_accuracy", "Full Block Test Accuracy", CHART_COLORS["secondary"]),
                (
                    "pop_up_graph_test_accuracy",
                    "Pop Up Graph Test Accuracy",
                    CHART_COLORS["accent"],
                ),
            ],
        )
        self.whole_budget_chart.set_series(
            whole_frame,
            "global_training",
            [
                ("full_block_epochs", "Full Block Epochs", CHART_COLORS["primary"]),
                ("pop_up_graph_epochs", "Pop Up Graph Epochs", CHART_COLORS["validation"]),
                ("full_block_batch_size", "Full Block Batch Size", CHART_COLORS["secondary"]),
                ("pop_up_graph_batch_size", "Pop Up Graph Batch Size", CHART_COLORS["accent"]),
            ],
        )
        self.whole_optimization_chart.set_series(
            whole_frame,
            "global_training",
            [
                ("full_block_learning_rate", "Full Block Learning Rate", CHART_COLORS["primary"]),
                (
                    "pop_up_graph_learning_rate",
                    "Pop Up Graph Learning Rate",
                    CHART_COLORS["validation"],
                ),
            ],
        )
        self.whole_time_chart.set_series(
            whole_frame,
            "global_training",
            [
                ("full_block_run_seconds", "Full Block Seconds", CHART_COLORS["primary"]),
                ("pop_up_graph_run_seconds", "Pop Up Graph Seconds", CHART_COLORS["validation"]),
            ],
        )
        self.whole_capacity_chart.set_series(
            whole_frame,
            "global_training",
            [
                ("full_block_parameter_count", "Full Block Parameters", CHART_COLORS["primary"]),
                (
                    "pop_up_graph_parameter_count",
                    "Pop Up Graph Parameters",
                    CHART_COLORS["validation"],
                ),
                (
                    "full_block_active_parameter_count",
                    "Full Block Active Parameters",
                    CHART_COLORS["secondary"],
                ),
                (
                    "pop_up_graph_active_parameter_count",
                    "Pop Up Graph Active Parameters",
                    CHART_COLORS["accent"],
                ),
            ],
        )
        self.whole_structure_chart.set_series(
            whole_frame,
            "global_training",
            [
                ("full_block_active_nodes", "Full Block Nodes", CHART_COLORS["primary"]),
                ("pop_up_graph_active_nodes", "Pop Up Graph Nodes", CHART_COLORS["validation"]),
                ("full_block_active_groups", "Full Block Groups", CHART_COLORS["secondary"]),
                ("pop_up_graph_active_groups", "Pop Up Graph Groups", CHART_COLORS["accent"]),
                ("full_block_active_levels", "Full Block Levels", CHART_COLORS["teal"]),
                ("pop_up_graph_active_levels", "Pop Up Graph Levels", CHART_COLORS["rose"]),
            ],
        )
        self.whole_compute_chart.set_series(
            whole_frame,
            "global_training",
            [
                (
                    "full_block_forward_flops_per_sample",
                    "Full Block Forward FLOPs",
                    CHART_COLORS["primary"],
                ),
                (
                    "pop_up_graph_forward_flops_per_sample",
                    "Pop Up Graph Forward FLOPs",
                    CHART_COLORS["validation"],
                ),
                (
                    "full_block_score_per_million_active_params",
                    "Full Block Score/M Active Params",
                    CHART_COLORS["secondary"],
                ),
                (
                    "pop_up_graph_score_per_million_active_params",
                    "Pop Up Graph Score/M Active Params",
                    CHART_COLORS["accent"],
                ),
            ],
        )
        self.whole_events_chart.set_series(
            whole_frame,
            "global_training",
            [
                ("pop_up_graph_grow_events", "Pop Up Graph Grow (add+push)", CHART_COLORS["train"]),
                (
                    "pop_up_graph_drop_events",
                    "Pop Up Graph Drop (prune+pull)",
                    CHART_COLORS["validation"],
                ),
                ("pop_up_graph_split_events", "Pop Up Graph Split", CHART_COLORS["teal"]),
                ("pop_up_graph_merge_events", "Pop Up Graph Merge", CHART_COLORS["accent"]),
                ("full_block_score_per_hour", "Full Block Score/Hour", CHART_COLORS["primary"]),
                ("pop_up_graph_score_per_hour", "Pop Up Graph Score/Hour", CHART_COLORS["rose"]),
            ],
        )

        profile_rows = []
        best_score_so_far = float("nan")
        for row_index, trial in enumerate(family_trials, start=1):
            score_value = _as_float(trial.get("score"))
            if pd.notna(score_value):
                best_score_so_far = (
                    score_value
                    if pd.isna(best_score_so_far)
                    else max(best_score_so_far, score_value)
                )
            profile_rows.append(
                {
                    "training_number": int(trial.get("family_trial_number", row_index)),
                    "score": score_value
                    if trial.get("status") in {"completed", "running", "interrupted", "failed"}
                    else float("nan"),
                    "best_score_so_far": best_score_so_far,
                    "best_val_accuracy": _as_float(trial.get("best_val_accuracy")),
                    "test_accuracy": _as_float(trial.get("test_accuracy")),
                    "epochs": _as_float(trial.get("params", {}).get("epochs")),
                    "batch_size": _as_float(trial.get("batch_size")),
                    "active_parameter_count": _as_float(trial.get("active_parameter_count")),
                    "forward_flops_per_sample": _as_float(trial.get("forward_flops_per_sample")),
                    "score_per_million_active_params": (
                        score_value / (_as_float(trial.get("active_parameter_count")) / 1_000_000.0)
                        if pd.notna(score_value)
                        and pd.notna(_as_float(trial.get("active_parameter_count")))
                        and _as_float(trial.get("active_parameter_count")) > 0
                        else float("nan")
                    ),
                }
            )
        profile_frame = pd.DataFrame(profile_rows)
        self.profile_score_chart.set_series(
            profile_frame,
            "training_number",
            [
                ("score", "Actual Score", CHART_COLORS["primary"]),
                ("best_score_so_far", "Best So Far", CHART_COLORS["secondary"]),
            ],
        )
        self.profile_uncertainty_chart.set_series(
            profile_frame,
            "training_number",
            [
                ("best_val_accuracy", "Best Val Accuracy", CHART_COLORS["validation"]),
                ("test_accuracy", "Test Accuracy", CHART_COLORS["accent"]),
            ],
        )
        self.training_amount_chart.set_series(
            profile_frame,
            "training_number",
            [
                ("epochs", "Epochs", CHART_COLORS["accent"]),
                ("batch_size", "Batch Size", CHART_COLORS["teal"]),
            ],
        )
        self.profile_score_chart.set_series(
            profile_frame,
            "training_number",
            [
                ("score", "Actual Score", CHART_COLORS["primary"]),
                ("best_score_so_far", "Best So Far", CHART_COLORS["secondary"]),
                (
                    "score_per_million_active_params",
                    "Score / M Active Params",
                    CHART_COLORS["teal"],
                ),
            ],
        )

        trial_id = self._selected_graph_trial_id()
        selected_trial = next(
            (trial for trial in family_trials if int(trial.get("trial_id", 0)) == int(trial_id)),
            family_trials[-1] if family_trials else None,
        )
        if selected_trial is None:
            for label in self.graph_training_labels.values():
                label.setText("-")
            self.loss_chart.set_series(pd.DataFrame(), "x", [])
            self.accuracy_chart.set_series(pd.DataFrame(), "x", [])
            self.lr_chart.set_series(pd.DataFrame(), "x", [])
            self.depth_chart.set_series(pd.DataFrame(), "epoch", [])
            self.pressure_lvl_chart.set_series(pd.DataFrame(), "epoch", [])
            self.edit_chart.set_series(pd.DataFrame(), "epoch", [])
            self.capacity_chart.set_series(pd.DataFrame(), "epoch", [])
            self.balance_chart.set_series(pd.DataFrame(), "epoch", [])
            self.graph_events_text.setPlainText("No training selected yet.")
            self.graph_report_text.setPlainText("No training selected yet.")
            return

        artifacts = self._analysis_trial_artifacts(selected_trial)
        metrics = artifacts["metrics"] if artifacts is not None else pd.DataFrame()
        progress = artifacts["progress"] if artifacts is not None else pd.DataFrame()
        run_summary = (
            artifacts["summary"] if artifacts is not None else self._trial_snapshot(selected_trial)
        )

        self.graph_training_labels["training_number"].setText(
            str(selected_trial.get("family_trial_number", "-"))
        )
        self.graph_training_labels["status"].setText(str(selected_trial.get("status", "-")))
        self.graph_training_labels["experiment_name"].setText(
            str(selected_trial.get("experiment_name", "-"))
        )
        for key in ("best_val_accuracy", "test_accuracy"):
            value = run_summary.get(key, selected_trial.get(key, "-"))
            numeric_value = _as_float(value)
            if pd.notna(numeric_value):
                self.graph_training_labels[key].setText(f"{numeric_value:.4f}")
            else:
                self.graph_training_labels[key].setText(str(value))
        run_seconds = run_summary.get("run_seconds", selected_trial.get("run_seconds", "-"))
        numeric_seconds = _as_float(run_seconds)
        if pd.notna(numeric_seconds):
            self.graph_training_labels["run_seconds"].setText(f"{numeric_seconds:.1f}")
        else:
            self.graph_training_labels["run_seconds"].setText(str(run_seconds))
        for key in ("parameter_count", "active_parameter_count"):
            value = run_summary.get(key, "-")
            numeric_value = _as_float(value)
            if pd.notna(numeric_value):
                self.graph_training_labels[key].setText(f"{int(numeric_value):,}")
            else:
                self.graph_training_labels[key].setText(str(value))
        scalar_keys = (
            "epochs",
            "forward_flops_per_sample",
            "active_nodes",
            "active_groups",
            "active_levels",
            "grow_events",
            "drop_events",
            "split_events",
            "merge_events",
        )
        # Params-sourced keys: always available from the trial record even during live runs.
        _param_fallback_keys = {"epochs"}
        for key in scalar_keys:
            value = run_summary.get(key)
            if value is None and key in _param_fallback_keys:
                value = selected_trial.get("params", {}).get(key)
            if value is None:
                value = "-"
            numeric_value = _as_float(value)
            if pd.notna(numeric_value):
                self.graph_training_labels[key].setText(f"{int(numeric_value):,}")
            else:
                self.graph_training_labels[key].setText(str(value))

        live_frame = self._build_live_training_frame(metrics, progress)
        self.loss_chart.set_series(
            live_frame,
            "x",
            [
                ("train_loss", "Train", CHART_COLORS["train"]),
                ("val_loss", "Validation", CHART_COLORS["validation"]),
            ],
        )
        self.accuracy_chart.set_series(
            live_frame,
            "x",
            [
                ("train_accuracy", "Train", CHART_COLORS["train"]),
                ("val_accuracy", "Validation", CHART_COLORS["validation"]),
            ],
        )
        self.lr_chart.set_series(
            live_frame,
            "x",
            [("learning_rate", "Learning Rate", CHART_COLORS["primary"])],
        )

        # Expand per-level dict columns into flat columns for charting.
        _level_palette = [
            CHART_COLORS["teal"],
            CHART_COLORS["primary"],
            CHART_COLORS["rose"],
            CHART_COLORS["accent"],
            CHART_COLORS["secondary"],
            "#6b7280",
            "#854d0e",
            "#1e40af",
        ]
        metrics_enriched = metrics.copy() if not metrics.empty else metrics
        if not metrics_enriched.empty:
            for _prefix, _col in (("nodes", "nodes_by_level"), ("pressure", "pressure_by_level")):
                if _col in metrics_enriched.columns:
                    for _lv in range(8):
                        _k = str(_lv)
                        metrics_enriched[f"{_prefix}_L{_lv}"] = metrics_enriched[_col].apply(
                            lambda d, k=_k: float(d[k]) if isinstance(d, dict) and k in d else float("nan")
                        )

        _node_series = [
            (f"nodes_L{i}", f"L{i}", _level_palette[i])
            for i in range(8)
            if not metrics_enriched.empty and f"nodes_L{i}" in metrics_enriched.columns
            and metrics_enriched[f"nodes_L{i}"].notna().any()
        ]
        self.depth_chart.set_series(
            metrics_enriched,
            "epoch",
            _node_series if _node_series else [("active_nodes", "Active Nodes", CHART_COLORS["teal"])],
        )

        _pressure_series = [
            (f"pressure_L{i}", f"L{i}", _level_palette[i])
            for i in range(8)
            if not metrics_enriched.empty and f"pressure_L{i}" in metrics_enriched.columns
            and metrics_enriched[f"pressure_L{i}"].notna().any()
        ]
        self.pressure_lvl_chart.set_series(
            metrics_enriched,
            "epoch",
            _pressure_series if _pressure_series else [
                ("max_net_pressure_epoch", "Max |Pressure|", CHART_COLORS["rose"]),
                ("mean_net_pressure_epoch", "Mean |Pressure|", CHART_COLORS["primary"]),
            ],
        )

        self.edit_chart.set_series(
            metrics,
            "epoch",
            [
                ("add_events_epoch", "Add Node", CHART_COLORS["train"]),
                ("push_events_epoch", "Push (deeper)", CHART_COLORS["primary"]),
                ("prune_events_epoch", "Prune Node", CHART_COLORS["validation"]),
                ("pull_events_epoch", "Pull (shallower)", CHART_COLORS["secondary"]),
                ("split_events_epoch", "Split Group", CHART_COLORS["teal"]),
                ("merge_events_epoch", "Merge Group", CHART_COLORS["accent"]),
            ],
        )
        self.capacity_chart.set_series(
            metrics,
            "epoch",
            [
                ("parameter_count", "Total Parameters", CHART_COLORS["primary"]),
                ("active_parameter_count", "Active Parameters", CHART_COLORS["secondary"]),
            ],
        )
        self.balance_chart.set_series(
            metrics,
            "epoch",
            [
                ("grow_fraction", "Grow Fraction", CHART_COLORS["train"]),
                ("prune_fraction", "Prune Fraction", CHART_COLORS["validation"]),
            ],
        )
        self.graph_events_text.setPlainText(
            artifacts["events_text"]
            if artifacts is not None
            else "Training events will appear here while the training runs."
        )
        self.graph_report_text.setPlainText(
            artifacts["report_text"]
            if artifacts is not None
            else "Training report will appear here after completion."
        )

    def closeEvent(self, event: Any) -> None:  # pragma: no cover
        self._closing = True
        if hasattr(self, "refresh_timer"):
            self.refresh_timer.stop()
        if self.analysis_profile_name:
            stop_analysis_profile(PROJECT_ROOT, self.analysis_profile_name, "closed")
        for process in list(self.active_processes):
            try:
                process.readyReadStandardOutput.disconnect()
            except (RuntimeError, TypeError):
                pass
            try:
                process.readyReadStandardError.disconnect()
            except (RuntimeError, TypeError):
                pass
            try:
                process.finished.disconnect()
            except (RuntimeError, TypeError):
                pass
            if process.state() != QProcess.ProcessState.NotRunning:
                process.terminate()
                if not process.waitForFinished(2000):
                    process.kill()
                    process.waitForFinished(2000)
            process.deleteLater()
        self.active_processes.clear()
        super().closeEvent(event)


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Adaptive Layers Analysis")
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
