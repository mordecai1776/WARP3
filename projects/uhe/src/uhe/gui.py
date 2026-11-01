# Path: APEX/UHE/src/uhe/gui.py
#
# Used by: run.py
# Uses:    run.py --headless (training subprocess), samples/ folder watcher
#
# Description:
#   PySide6 live training viewer. Watches the run directory for reconstruction
#   images and metrics records written by the trainer after each epoch.
#
#   Supports the always-on sweep system. Live View follows the active tori run,
#   Sweep Gallery shows every tori count, and the meta status label reports
#   overseer / tori-count controller changes as they happen.
#
# User intention:
#   ADAPTIVE: mode detection is automatic, and new tori counts appear in the
#     gallery/reset menu as soon as the controller creates them.
#   CLEAN: no cross-contamination between holo and tori state; each model
#     has its own viewer, chart, and history grid.
#   SMOOTH: both models' metrics are charted in real time so the user can
#     watch the learning curves diverge or converge across epochs.

from __future__ import annotations

import json
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Optional

try:
    import tomllib
except ImportError:
    try:
        import tomli as tomllib  # type: ignore
    except ImportError:
        tomllib = None  # type: ignore

try:
    import tomli_w
except ImportError:
    tomli_w = None  # type: ignore

from PySide6.QtCore import (
    QFileSystemWatcher, QProcess, QProcessEnvironment, QSize, QTimer, Signal, Slot,
    Qt,
)
from PySide6.QtGui import (
    QColor, QDoubleValidator, QFont, QIntValidator,
    QPainter, QPen, QPixmap,
)
from PySide6.QtWidgets import (
    QApplication, QDialog, QFileDialog, QGroupBox, QHBoxLayout,
    QLabel, QLineEdit, QListWidget, QMainWindow, QMessageBox,
    QPlainTextEdit, QPushButton, QScrollArea,
    QSizePolicy, QSplitter, QStatusBar, QTabWidget, QVBoxLayout, QWidget,
    QComboBox,
)

# ── PySide6 enum aliases (fully-qualified, 6.x compatible) ────────────────
_ALIGN_CENTER       = Qt.AlignmentFlag.AlignCenter
_POINTING_HAND      = Qt.CursorShape.PointingHandCursor
_KEEP_ASPECT        = Qt.AspectRatioMode.KeepAspectRatio
_SMOOTH_TRANSFORM   = Qt.TransformationMode.SmoothTransformation
_HORIZONTAL         = Qt.Orientation.Horizontal
_SCROLLBAR_OFF      = Qt.ScrollBarPolicy.ScrollBarAlwaysOff
_DOT_LINE           = Qt.PenStyle.DotLine
_ANTIALIAS          = QPainter.RenderHint.Antialiasing

# ── Paths ──────────────────────────────────────────────────────────────────
_HERE           = Path(__file__).parent.parent.parent   # APEX/UHE/
_DEFAULT_CONFIG = _HERE / "configs" / "default.toml"
_RUN_PY         = _HERE / "run.py"

# ── Constants ──────────────────────────────────────────────────────────────
_THUMB_W, _THUMB_H = 168, 84
_CHART_H  = 170
_POLL_MS  = 1_000
_MAX_LOG  = 2_000
_TERMINAL_RESERVE_H = 420

_DARK     = "#1e1e2e"
_PANEL    = "#11111b"
_CARD     = "#2a2a3e"
_BORDER   = "#313244"
_TEXT     = "#cdd6f4"
_SUB      = "#a6adc8"
_GREEN    = "#a6e3a1"
_BLUE     = "#89b4fa"
_YELLOW   = "#f9e2af"
_RED      = "#f38ba8"


def _wrap_layout(layout: QHBoxLayout) -> QWidget:
    widget = QWidget()
    widget.setLayout(layout)
    return widget


_STYLE = f"""
QMainWindow, QWidget {{
    background:{_DARK}; color:{_TEXT};
    font-family:"Segoe UI","Inter",sans-serif; font-size:13px;
}}
QGroupBox {{
    color:{_SUB}; border:1px solid {_BORDER}; border-radius:6px;
    margin-top:8px; padding-top:8px; font-size:11px;
}}
QGroupBox::title {{ subcontrol-origin:margin; left:10px; padding:0 4px; }}
QPlainTextEdit {{
    background:{_PANEL}; color:{_SUB};
    font-family:"Cascadia Code","Consolas",monospace; font-size:11px;
    border:1px solid {_BORDER}; border-radius:4px;
}}
QPushButton {{
    background:{_CARD}; color:{_TEXT}; border:1px solid {_BORDER};
    border-radius:6px; padding:6px 16px; min-width:90px;
}}
QPushButton:hover {{ background:#313244; }}
QPushButton:disabled {{ color:#585b70; border-color:#181825; }}
QPushButton#start   {{ background:#1e3a2f; border-color:{_GREEN}; color:{_GREEN}; }}
QPushButton#start:hover {{ background:#2a4a3f; }}
QPushButton#retrain {{ background:#2e2a1e; border-color:{_YELLOW}; color:{_YELLOW}; }}
QPushButton#retrain:hover {{ background:#3e3a2e; }}
QPushButton#stop    {{ background:#3a1e1e; border-color:{_RED}; color:{_RED}; }}
QPushButton#stop:hover {{ background:#4a2e2e; }}
QLineEdit {{
    background:{_PANEL}; color:{_TEXT}; border:1px solid {_BORDER};
    border-radius:4px; padding:4px 8px;
}}
QComboBox {{
    background:{_PANEL}; color:{_TEXT}; border:1px solid {_BORDER};
    border-radius:4px; padding:4px 8px;
}}
QComboBox::drop-down {{ border:none; width:18px; }}
QLabel#section {{
    color:{_YELLOW}; font-size:10px; font-weight:600;
    padding:8px 0 2px 0;
}}
QListWidget {{
    background:{_PANEL}; color:{_TEXT}; border:1px solid {_BORDER}; border-radius:4px;
}}
QListWidget::item:selected {{ background:#313244; }}
QScrollArea {{ border:none; }}
QSplitter::handle {{ background:{_BORDER}; width:1px; }}
QStatusBar {{ color:{_SUB}; font-size:11px; border-top:1px solid {_BORDER}; }}
"""


# ── Zoom dialog ────────────────────────────────────────────────────────────

class ZoomDialog(QDialog):
    """Full-size image viewer opened when the user clicks any reconstruction image.

    Displays the image at its native pixel dimensions inside a scroll area so
    nothing is cropped. The dialog sizes itself to 85% of the available screen,
    capped at the image's native size.

    Intention: SMOOTH — the transition from thumbnail to full view is instant;
    no external app is launched and focus stays inside the GUI.
    """

    def __init__(self, path: Path, parent=None):
        super().__init__(parent)
        self.setWindowTitle(path.name)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setStyleSheet(f"background:{_DARK}; color:{_TEXT};")

        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(6)

        pm = QPixmap(str(path))

        img_lbl = QLabel()
        img_lbl.setPixmap(pm)
        img_lbl.setAlignment(_ALIGN_CENTER)
        img_lbl.setStyleSheet("background:transparent;")

        scroll = QScrollArea()
        scroll.setWidget(img_lbl)
        scroll.setWidgetResizable(False)
        scroll.setStyleSheet(f"border:1px solid {_BORDER}; border-radius:4px;")
        lay.addWidget(scroll, 1)

        close_btn = QPushButton("Close")
        close_btn.setFixedWidth(90)
        close_btn.clicked.connect(self.close)
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_row.addWidget(close_btn)
        lay.addLayout(btn_row)

        # Size dialog to 85% of available screen, capped at image native size.
        screen = QApplication.primaryScreen().availableGeometry()
        w = min(pm.width()  + 32, int(screen.width()  * 0.85))
        h = min(pm.height() + 80, int(screen.height() * 0.85))
        self.resize(max(w, 400), max(h, 300))


# ── Metrics chart ──────────────────────────────────────────────────────────

class MetricsChart(QWidget):
    SERIES = [
        ("content_pct",  _GREEN,  "Content %"),
        ("modality_acc", _BLUE,   "Modality"),
        ("metadata_acc", _YELLOW, "Metadata"),
    ]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(_CHART_H)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._records: list[dict] = []

    def add_record(self, rec: dict) -> None:
        self._records.append(rec)
        self.update()

    def clear(self) -> None:
        self._records.clear()
        self.update()

    def paintEvent(self, _e) -> None:
        if not self._records:
            return
        p = QPainter(self)
        p.setRenderHint(_ANTIALIAS)
        w, h = self.width(), self.height()
        pl, pr, pt, pb = 46, 12, 14, 26
        cw = w - pl - pr
        ch = h - pt - pb

        p.fillRect(0, 0, w, h, QColor(_DARK))
        p.fillRect(pl, pt, cw, ch, QColor(_PANEL))

        n = len(self._records)
        all_v = [rec[k] for rec in self._records for k, _, _ in self.SERIES if k in rec]
        if not all_v:
            return
        y0 = max(0.0, min(all_v) - 0.05)
        y1 = min(1.0, max(all_v) + 0.05)
        yr = max(y1 - y0, 1e-6)

        def to_px(i: int, v: float):
            x = pl + int((i / max(n - 1, 1)) * cw)
            y = pt + int(ch - ((v - y0) / yr) * ch)
            return x, y

        grid = QPen(QColor(_BORDER), 1, _DOT_LINE)
        for frac in (0.0, 0.25, 0.5, 0.75, 1.0):
            vy = y0 + frac * yr
            _, py = to_px(0, vy)
            p.setPen(grid)
            p.drawLine(pl, py, pl + cw, py)
            p.setPen(QPen(QColor(_SUB)))
            p.setFont(QFont("Segoe UI", 8))
            p.drawText(2, py + 4, f"{vy:.2f}")

        lx = pl + 4
        for key, color, label in self.SERIES:
            pts = [(i, rec[key]) for i, rec in enumerate(self._records) if key in rec]
            if not pts:
                continue
            pen = QPen(QColor(color), 2)
            p.setPen(pen)
            for j in range(1, len(pts)):
                p.drawLine(*to_px(*pts[j-1]), *to_px(*pts[j]))
            ex, ey = to_px(*pts[-1])
            p.setBrush(QColor(color))
            p.drawEllipse(ex - 3, ey - 3, 6, 6)
            p.setPen(QPen(QColor(color), 2))
            p.drawLine(lx, pt + 6, lx + 14, pt + 6)
            p.setPen(QPen(QColor(_SUB)))
            p.setFont(QFont("Segoe UI", 9))
            p.drawText(lx + 18, pt + 10, label)
            lx += 100

        p.setPen(QPen(QColor(_SUB)))
        p.setFont(QFont("Segoe UI", 9))
        step = max(1, n // 6)
        for i in range(0, n, step):
            ep = self._records[i].get("epoch", i + 1)
            x, _ = to_px(i, y0)
            p.drawText(x - 8, h - 4, f"e{ep}")


# ── Thumbnail ──────────────────────────────────────────────────────────────

class ThumbCard(QWidget):
    clicked = Signal(Path)

    def __init__(self, png: Path, epoch: int, pct: Optional[float], parent=None):
        super().__init__(parent)
        self._path = png
        self.setFixedSize(_THUMB_W + 8, _THUMB_H + 26)
        self.setCursor(_POINTING_HAND)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 2)
        lay.setSpacing(2)
        img = QLabel()
        img.setAlignment(_ALIGN_CENTER)
        img.setPixmap(
            QPixmap(str(png)).scaled(
                QSize(_THUMB_W, _THUMB_H), _KEEP_ASPECT, _SMOOTH_TRANSFORM
            )
        )
        lay.addWidget(img)
        pct_str = f"  {pct*100:.1f}%" if pct is not None else ""
        lbl = QLabel(f"Epoch {epoch}{pct_str}")
        lbl.setAlignment(_ALIGN_CENTER)
        lbl.setStyleSheet(f"color:{_SUB};font-size:10px;")
        lay.addWidget(lbl)

    def mousePressEvent(self, _e):
        self.clicked.emit(self._path)


# ── Latest viewer ──────────────────────────────────────────────────────────

class LatestViewer(QLabel):
    zoom_requested = Signal(Path)  # emitted when the user clicks the viewer

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAlignment(_ALIGN_CENTER)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumHeight(120)
        self.setText("Waiting for first epoch…")
        self.setStyleSheet(f"color:{_SUB};border:1px dashed {_BORDER};border-radius:4px;")
        self.setCursor(_POINTING_HAND)
        self._last: Optional[Path] = None

    def show_png(self, path: Path):
        self._last = path
        self._reload()

    def mousePressEvent(self, _e):
        # Intention: clicking the live viewer opens the same zoom dialog as
        # clicking a thumbnail, so the user can always get a full-size view.
        if self._last and self._last.exists():
            self.zoom_requested.emit(self._last)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._reload()

    def _reload(self):
        if self._last and self._last.exists():
            self.setPixmap(
                QPixmap(str(self._last)).scaled(
                    self.size(), _KEEP_ASPECT, _SMOOTH_TRANSFORM
                )
            )

    def clear_view(self, text: str = "Waiting for first epoch...") -> None:
        self._last = None
        self.clear()
        self.setText(text)


# ── History grid ───────────────────────────────────────────────────────────

class HistoryGrid(QWidget):
    thumb_clicked = Signal(Path)
    _COLS = 3

    def __init__(self, parent=None):
        super().__init__(parent)
        self._lay = QVBoxLayout(self)
        self._lay.setContentsMargins(4, 4, 4, 4)
        self._lay.setSpacing(4)
        self._row_lay: Optional[QHBoxLayout] = None
        self._row_n = 0

    def add_card(self, png: Path, epoch: int, pct: Optional[float]):
        if self._row_n == 0 or self._row_n >= self._COLS:
            row_w = QWidget()
            self._row_lay = QHBoxLayout(row_w)
            self._row_lay.setContentsMargins(0, 0, 0, 0)
            self._row_lay.setSpacing(4)
            self._row_lay.addStretch()
            self._lay.addWidget(row_w)
            self._row_n = 0
        card = ThumbCard(png, epoch, pct)
        card.clicked.connect(self.thumb_clicked)
        self._row_lay.insertWidget(self._row_lay.count() - 1, card)
        self._row_n += 1

    def clear(self):
        while self._lay.count():
            item = self._lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._row_lay = None
        self._row_n = 0


# ── Clickable image label ──────────────────────────────────────────────────

class ClickableLabel(QLabel):
    """An image-displaying QLabel that emits zoom_requested on click.

    Intention: CLEAN — separates the "show image" and "emit click" concerns
    from the containing widget. Any image surface in the GUI can become
    click-to-zoom by using this label instead of a plain QLabel.
    """
    zoom_requested = Signal(Path)

    def __init__(self, w: int, h: int, placeholder: str = "—", parent=None):
        super().__init__(placeholder, parent)
        self._img_w = w
        self._img_h = h
        self._path: Optional[Path] = None
        self._loaded_path: Optional[Path] = None   # last path actually rendered
        self.setFixedSize(w, h)
        self.setAlignment(_ALIGN_CENTER)
        self.setCursor(_POINTING_HAND)
        self.setStyleSheet(
            f"color:{_SUB}; border:1px dashed {_BORDER}; border-radius:3px;"
        )

    def set_image(self, path: Path) -> None:
        """Load and display path scaled to fit.

        Intention: SMOOTH — skips the disk read and QPixmap construction when
        path hasn't changed since the last render. With 8 configs × 2 images
        polled every second this avoids 16 redundant file reads per tick once
        all cards are up to date.
        """
        if path == self._loaded_path:
            return
        self._path = path
        self._loaded_path = path
        self.setPixmap(
            QPixmap(str(path)).scaled(
                QSize(self._img_w, self._img_h), _KEEP_ASPECT, _SMOOTH_TRANSFORM
            )
        )
        self.setStyleSheet(f"border:1px solid {_BORDER}; border-radius:3px;")

    def mousePressEvent(self, _e):
        if self._path and self._path.exists():
            self.zoom_requested.emit(self._path)


# ── Sweep config card ──────────────────────────────────────────────────────

class SweepConfigCard(QWidget):
    """Compact card displaying the latest reconstruction images for one
    tori sweep configuration.

    Shows the most recent tori overview image (left) and holo overview
    image (right) side-by-side, with a metrics line beneath. Clicking
    either image opens a ZoomDialog at full resolution.

    Intention: ADAPTIVE — the card discovers its own latest images from
    disk on each refresh() call. It does not need to be told which epoch
    is current; it reads the most recent file from the samples directory.
    CLEAN: each card owns only its own run_dir state; no shared mutable
    state between cards.
    """

    _IMG_W = 132
    _IMG_H = 66

    def __init__(self, num_tori: int, run_dir: Path, parent=None):
        super().__init__(parent)
        self._num_tori = num_tori
        self._run_dir  = run_dir

        self.setStyleSheet(
            f"background:{_CARD}; border:1px solid {_BORDER}; border-radius:6px;"
        )
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.setSpacing(4)

        # Title: num_tori in BLUE.
        # Intention: immediately identifies which config this card belongs to
        # without requiring the user to read filenames or hover for a tooltip.
        title = QLabel(f"tori = {num_tori}")
        title.setAlignment(_ALIGN_CENTER)
        title.setStyleSheet(
            f"color:{_BLUE}; font-size:11px; font-weight:bold; border:none;"
        )
        lay.addWidget(title)

        # Image row: tori (left) + holo (right) side by side.
        # Intention: SMOOTH comparison — the two architectures are visible
        # in the same card so the user can see divergence or convergence
        # at a glance without switching views.
        img_row = QHBoxLayout()
        img_row.setContentsMargins(0, 0, 0, 0)
        img_row.setSpacing(4)

        tori_col = QVBoxLayout()
        tori_col.setSpacing(2)
        tori_tag = QLabel("TORI")
        tori_tag.setAlignment(_ALIGN_CENTER)
        tori_tag.setStyleSheet(f"color:{_BLUE}; font-size:9px; border:none;")
        tori_col.addWidget(tori_tag)
        self._tori_img = ClickableLabel(self._IMG_W, self._IMG_H, "—")
        self._tori_img.zoom_requested.connect(self._open_zoom)
        tori_col.addWidget(self._tori_img)
        img_row.addLayout(tori_col)

        holo_col = QVBoxLayout()
        holo_col.setSpacing(2)
        holo_tag = QLabel("HOLO")
        holo_tag.setAlignment(_ALIGN_CENTER)
        holo_tag.setStyleSheet(f"color:{_GREEN}; font-size:9px; border:none;")
        holo_col.addWidget(holo_tag)
        self._holo_img = ClickableLabel(self._IMG_W, self._IMG_H, "—")
        self._holo_img.zoom_requested.connect(self._open_zoom)
        holo_col.addWidget(self._holo_img)
        img_row.addLayout(holo_col)

        lay.addLayout(img_row)

        # Metrics line: epoch, tori val%, holo val%, advantage.
        # Intention: SMOOTH — the advantage sign and colour flip continuously
        # as training progresses, giving an instant read on which encoder
        # is ahead without opening any secondary view.
        self._metrics_lbl = QLabel("—")
        self._metrics_lbl.setAlignment(_ALIGN_CENTER)
        self._metrics_lbl.setStyleSheet(
            f"color:{_SUB}; font-size:10px; border:none;"
        )
        # Set RichText format once here so _refresh_metrics doesn't have to
        # set it on every poll tick.
        self._metrics_lbl.setTextFormat(Qt.TextFormat.RichText)
        lay.addWidget(self._metrics_lbl)

    # ── Refresh ────────────────────────────────────────────────────────────

    def refresh(self) -> None:
        """Update images and metrics from disk.

        Intention: called every poll tick. Reads only the most recently
        modified file in each samples directory — O(1) per poll tick after
        the glob completes.
        """
        self._refresh_image(
            self._run_dir / "tori" / "samples", self._tori_img
        )
        self._refresh_image(
            self._run_dir / "holo" / "samples", self._holo_img
        )
        self._refresh_metrics()

    def _refresh_image(self, samples: Path, label: ClickableLabel) -> None:
        """Load the most recent overview PNG into label, if any exists."""
        if not samples.exists():
            return
        pngs = sorted(samples.glob("epoch_*_overview.png"))
        latest = samples / "latest_overview.png"
        if latest.exists():
            pngs.append(latest)
            pngs.sort(key=lambda path: path.stat().st_mtime)
        if pngs:
            label.set_image(pngs[-1])

    def _refresh_metrics(self) -> None:
        """Read the last record from comparison.jsonl and update the metrics
        label. Intention: SMOOTH — metrics update continuously each epoch
        as the comparison file grows, not only when the run finishes."""
        comp = self._run_dir / "comparison.jsonl"
        if not comp.exists():
            return
        try:
            lines = [ln for ln in comp.read_text().strip().splitlines() if ln.strip()]
            if not lines:
                return
            rec   = json.loads(lines[-1])
            ep    = rec.get("epoch", "?")
            t_pct = rec.get("tori_val_content_pct", 0.0) * 100
            h_pct = rec.get("holo_val_content_pct", 0.0) * 100
            adv   = t_pct - h_pct
            sign  = "+" if adv >= 0 else ""
            color = _GREEN if adv >= 0 else _RED
            self._metrics_lbl.setText(
                f"E{ep}  T:{t_pct:.1f}%  H:{h_pct:.1f}%  "
                f"<span style='color:{color}'>{sign}{adv:.1f}pp</span>"
            )
        except Exception:
            pass

    def _open_zoom(self, path: Path) -> None:
        """Open a full-size ZoomDialog for path.

        Intention: each card manages its own zoom independently — no
        coordination with the parent window is required, keeping the card
        fully self-contained.
        """
        ZoomDialog(path, parent=self).exec()


# ── Sweep gallery panel ────────────────────────────────────────────────────

class SweepGalleryPanel(QWidget):
    """Scrollable grid of SweepConfigCards — one per num_tori config.

    On each refresh() call, scans the sweep root for tori_NNNN directories
    and creates new cards or updates existing ones. Cards are arranged in a
    4-column grid and the panel scrolls vertically when there are more rows.

    Intention: ADAPTIVE — cards appear automatically as the sweep creates
    new run directories. No manual reconfiguration or GUI restart needed.
    CLEAN: the panel only reads from disk; it writes nothing and holds no
    training state.
    """

    _COLS = 4

    def __init__(self, parent=None):
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(4, 4, 4, 4)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(_SCROLLBAR_OFF)
        scroll.setStyleSheet("border:none;")

        self._grid_w = QWidget()
        self._grid_w.setStyleSheet(f"background:{_DARK};")
        self._grid_lay = QVBoxLayout(self._grid_w)
        self._grid_lay.setContentsMargins(4, 4, 4, 4)
        self._grid_lay.setSpacing(8)
        self._grid_lay.addStretch()   # keeps rows pinned to the top

        scroll.setWidget(self._grid_w)
        outer.addWidget(scroll)

        self._cards: dict[int, SweepConfigCard] = {}  # num_tori → card
        self._row_lays: list[QHBoxLayout] = []        # one layout per grid row

    def refresh(self, sweep_root: Path) -> None:
        """Scan sweep_root for tori_NNNN dirs and update all cards.

        New directories get a freshly created SweepConfigCard inserted into
        the grid. Existing cards call their own refresh() to pull the latest
        images and metrics from disk.

        Intention: SMOOTH — called every poll tick; discovery and update
        happen in a single O(N) pass without rebuilding the widget tree.
        """
        if not sweep_root.exists():
            return
        for run_dir in sorted(sweep_root.glob("tori_*")):
            if not run_dir.is_dir():
                continue
            try:
                num_tori = int(run_dir.name.split("_")[1])
            except (IndexError, ValueError):
                continue
            if num_tori not in self._cards:
                card = SweepConfigCard(num_tori, run_dir)
                self._place_card(card)
                self._cards[num_tori] = card
            else:
                self._cards[num_tori].refresh()

    def _place_card(self, card: SweepConfigCard) -> None:
        """Insert card into the grid, creating a new row when the current
        row is full. Intention: row layout is created on demand — no
        pre-allocation needed, and no empty row ever appears in the grid."""
        idx = len(self._cards)   # count before this insertion
        col = idx % self._COLS
        if col == 0:
            row_w = QWidget()
            row_w.setStyleSheet(f"background:{_DARK};")
            rl = QHBoxLayout(row_w)
            rl.setContentsMargins(0, 0, 0, 0)
            rl.setSpacing(8)
            rl.addStretch()
            # Insert before the trailing stretch kept in _grid_lay.
            self._grid_lay.insertWidget(self._grid_lay.count() - 1, row_w)
            self._row_lays.append(rl)
        # Insert before the trailing stretch in the current row.
        self._row_lays[-1].insertWidget(self._row_lays[-1].count() - 1, card)
        card.refresh()

    def clear(self) -> None:
        """Remove all gallery cards so deleted runs disappear immediately."""
        while self._grid_lay.count():
            item = self._grid_lay.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self._grid_lay.addStretch()
        self._cards.clear()
        self._row_lays.clear()


# ── Main window ────────────────────────────────────────────────────────────

class UHEWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("UHE - Universal Holographic Encoder")
        self.resize(960, 460)
        self._process: Optional[QProcess] = None
        self._run_dir: Optional[Path] = None
        self._tmp_cfg_path: Optional[str] = None
        self._watcher = QFileSystemWatcher()
        self._watcher.directoryChanged.connect(self._scan_samples)
        # Holographic model samples tracking.
        self._seen: set[int] = set()
        # Tori model samples tracking (dual-mode only).
        self._seen_tori: set[int] = set()
        # Dual-mode flag: True when alternating trainer output is detected.
        # Intention: ADAPTIVE — the GUI infers mode from directory structure
        # rather than requiring the user to manually select a mode.
        self._dual_mode: bool = False
        self._poll = QTimer()
        self._poll.setInterval(_POLL_MS)
        self._poll.timeout.connect(self._poll_tick)
        self._detail_tick = 0
        self._last_graph_detail = "Graph nodes: waiting for checkpoint"
        self._build_ui()
        self.setStyleSheet(_STYLE)
        self._load_defaults()
        self._refresh_reset_model_combo()

    # ── UI ─────────────────────────────────────────────────────────────────

    def _build_ui(self):
        root_w = QWidget()
        root_scroll = QScrollArea()
        root_scroll.setWidgetResizable(True)
        root_scroll.setHorizontalScrollBarPolicy(_SCROLLBAR_OFF)
        root_scroll.setStyleSheet("border:none;")
        root_scroll.setWidget(root_w)
        self.setCentralWidget(root_scroll)
        root = QVBoxLayout(root_w)
        root.setContentsMargins(10, 10, 10, 6)
        root.setSpacing(8)

        # ── Parameters + folders ──────────────────────────────────────────
        top = QHBoxLayout()
        top.setSpacing(10)

        params = QGroupBox("Training Parameters")
        pl = QVBoxLayout(params)
        pl.setSpacing(6)

        def row(label, widget, stretch=False):
            h = QHBoxLayout()
            lb = QLabel(label)
            lb.setFixedWidth(130)
            h.addWidget(lb)
            if stretch:
                h.addWidget(widget, 1)
            else:
                h.addWidget(widget)
                h.addStretch()
            return h

        def section_label(text: str) -> QLabel:
            label = QLabel(text.upper())
            label.setObjectName("section")
            return label

        pl.addWidget(section_label("Run"))
        self._name_edit = QLineEdit("uhe-image-v1")
        self._name_edit.setToolTip("Name used for new run folders.")
        pl.addLayout(row("Name:", self._name_edit, stretch=True))

        self._epochs_edit = QLineEdit("50")
        self._epochs_edit.setValidator(QIntValidator(1, 100_000))
        self._epochs_edit.setFixedWidth(80)
        self._epochs_edit.setToolTip("Total sweep rounds to train.")
        pl.addLayout(row("Epochs:", self._epochs_edit))

        pl.addWidget(section_label("Data"))
        self._batch_edit = QLineEdit("32")
        self._batch_edit.setValidator(QIntValidator(1, 4096))
        self._batch_edit.setFixedWidth(80)
        self._batch_edit.setToolTip("Starting batch size. The overseer may adjust it inside the range below.")
        pl.addLayout(row("Batch size:", self._batch_edit))

        self._samples_edit = QLineEdit("10000")
        self._samples_edit.setValidator(QIntValidator(100, 10_000_000))
        self._samples_edit.setFixedWidth(100)
        self._samples_edit.setToolTip("Starting training items per epoch.")
        pl.addLayout(row("Samples:", self._samples_edit))

        self._workers_edit = QLineEdit("0")
        self._workers_edit.setValidator(QIntValidator(0, 64))
        self._workers_edit.setFixedWidth(80)
        self._workers_edit.setToolTip("DataLoader worker processes. Use 0 if Windows multiprocessing causes issues.")
        pl.addLayout(row("Data workers:", self._workers_edit))

        pl.addWidget(section_label("Adaptive Bounds"))
        self._batch_min_edit = QLineEdit("1")
        self._batch_min_edit.setValidator(QIntValidator(1, 4096))
        self._batch_min_edit.setFixedWidth(58)
        self._batch_max_edit = QLineEdit("32")
        self._batch_max_edit.setValidator(QIntValidator(1, 4096))
        self._batch_max_edit.setFixedWidth(58)
        batch_range = QHBoxLayout()
        batch_range.addWidget(self._batch_min_edit)
        batch_range.addWidget(QLabel("to"))
        batch_range.addWidget(self._batch_max_edit)
        batch_range.addStretch()
        pl.addLayout(row("Batch range:", _wrap_layout(batch_range)))

        self._samples_min_edit = QLineEdit("2000")
        self._samples_min_edit.setValidator(QIntValidator(100, 10_000_000))
        self._samples_min_edit.setFixedWidth(72)
        self._samples_max_edit = QLineEdit("40000")
        self._samples_max_edit.setValidator(QIntValidator(100, 10_000_000))
        self._samples_max_edit.setFixedWidth(88)
        samples_range = QHBoxLayout()
        samples_range.addWidget(self._samples_min_edit)
        samples_range.addWidget(QLabel("to"))
        samples_range.addWidget(self._samples_max_edit)
        samples_range.addStretch()
        pl.addLayout(row("Sample range:", _wrap_layout(samples_range)))

        self._noise_min_edit = QLineEdit("0.05")
        self._noise_min_edit.setValidator(QDoubleValidator(0.0, 1.0, 4))
        self._noise_min_edit.setFixedWidth(58)
        self._noise_max_edit = QLineEdit("0.30")
        self._noise_max_edit.setValidator(QDoubleValidator(0.0, 1.0, 4))
        self._noise_max_edit.setFixedWidth(58)
        noise_range = QHBoxLayout()
        noise_range.addWidget(self._noise_min_edit)
        noise_range.addWidget(QLabel("to"))
        noise_range.addWidget(self._noise_max_edit)
        noise_range.addStretch()
        pl.addLayout(row("Noise range:", _wrap_layout(noise_range)))

        # Mode is always Alternating sweep — no user control.
        # Intention: ADAPTIVE — the sweep explores all configured num_tori
        # values automatically. There is no "standard holo-only" mode because
        # the holo model always trains alongside each tori config for a fair
        # comparison. The design is the constraint; no mode selector needed.


        top.addWidget(params, 2)

        ds = QGroupBox("Image Folders")
        dl = QVBoxLayout(ds)
        dl.setSpacing(4)
        self._folder_list = QListWidget()
        self._folder_list.setMaximumHeight(78)
        dl.addWidget(self._folder_list)
        fb = QHBoxLayout()
        add_btn = QPushButton("+ Add Folder")
        add_btn.clicked.connect(self._add_folder)
        fb.addWidget(add_btn)
        rm_btn = QPushButton("- Remove")
        rm_btn.clicked.connect(self._remove_folder)
        fb.addWidget(rm_btn)
        fb.addStretch()
        dl.addLayout(fb)
        top.addWidget(ds, 3)

        root.addLayout(top)

        # ── Buttons ───────────────────────────────────────────────────────
        bb = QHBoxLayout()
        self._start_btn = QPushButton("Start Training")
        self._start_btn.setObjectName("start")
        self._start_btn.clicked.connect(self._start)
        bb.addWidget(self._start_btn)

        self._retrain_btn = QPushButton("Restart Run")
        self._retrain_btn.setObjectName("retrain")
        self._retrain_btn.setToolTip("Stop current run and continue training with current settings.")
        self._retrain_btn.setEnabled(False)
        self._retrain_btn.clicked.connect(self._retrain)
        bb.addWidget(self._retrain_btn)

        self._stop_btn = QPushButton("Stop")
        self._stop_btn.setObjectName("stop")
        self._stop_btn.setEnabled(False)
        self._stop_btn.clicked.connect(self._stop)
        bb.addWidget(self._stop_btn)

        self._clear_tests_btn = QPushButton("Clear Old Tests")
        self._clear_tests_btn.setToolTip("Delete old sweep results and picture tests.")
        self._clear_tests_btn.clicked.connect(self._clear_old_tests)
        bb.addWidget(self._clear_tests_btn)

        self._reset_combo = QComboBox()
        self._reset_combo.setMinimumWidth(170)
        bb.addWidget(self._reset_combo)

        self._reset_model_btn = QPushButton("Reset Model")
        self._reset_model_btn.setToolTip("Delete the selected model run so it starts from scratch.")
        self._reset_model_btn.clicked.connect(self._reset_selected_model)
        bb.addWidget(self._reset_model_btn)

        bb.addStretch()
        self._meta_lbl = QLabel("Meta: overseer + tori-count active")
        self._meta_lbl.setStyleSheet(
            f"color:{_SUB}; font-size:11px; padding:4px 8px;"
            f" border:1px solid {_BORDER}; border-radius:4px;"
        )
        bb.addWidget(self._meta_lbl)

        # Mode indicator: sweep is the normal system path.
        self._mode_lbl = QLabel("SWEEP READY")
        self._mode_lbl.setStyleSheet(
            f"color:{_GREEN}; font-size:11px; padding:4px 8px;"
            f" border:1px solid {_BORDER}; border-radius:4px;"
        )
        bb.addWidget(self._mode_lbl)
        root.addLayout(bb)

        # ── Splitter ──────────────────────────────────────────────────────
        splitter = QSplitter(_HORIZONTAL)

        left_w = QWidget()
        ll = QVBoxLayout(left_w)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.setSpacing(6)

        # ── Holographic panel (always visible) ────────────────────────────
        # Intention: the holo model is the fixed baseline and is always
        # present regardless of training mode.
        holo_gb = QGroupBox("HOLOGRAPHIC")
        holo_gb.setStyleSheet(
            f"QGroupBox {{ border-color:{_GREEN}; color:{_GREEN}; }}"
        )
        holo_gbl = QVBoxLayout(holo_gb)
        holo_gbl.setContentsMargins(4, 14, 4, 4)
        holo_gbl.setSpacing(4)
        self._viewer = LatestViewer()
        holo_gbl.addWidget(self._viewer, 1)
        self._chart = MetricsChart()
        holo_gbl.addWidget(self._chart)
        ll.addWidget(holo_gb, 3)

        # ── Tori panel (hidden until dual mode is detected) ───────────────
        # Intention: ADAPTIVE — appears only when the alternating trainer's
        # tori output directory is detected. No manual mode-switching needed.
        self._tori_gb = QGroupBox("TORI")
        self._tori_gb.setStyleSheet(
            f"QGroupBox {{ border-color:{_BLUE}; color:{_BLUE}; }}"
        )
        tori_gbl = QVBoxLayout(self._tori_gb)
        tori_gbl.setContentsMargins(4, 14, 4, 4)
        tori_gbl.setSpacing(4)
        self._tori_viewer = LatestViewer()
        tori_gbl.addWidget(self._tori_viewer, 1)
        self._tori_chart = MetricsChart()
        tori_gbl.addWidget(self._tori_chart)
        self._tori_gb.setVisible(False)
        ll.addWidget(self._tori_gb, 3)

        splitter.addWidget(left_w)

        right_w = QWidget()
        rl = QVBoxLayout(right_w)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(4)

        # ── Holographic history ───────────────────────────────────────────
        hist_lbl = QLabel("Holographic History")
        hist_lbl.setStyleSheet(f"color:{_GREEN};font-size:11px;")
        rl.addWidget(hist_lbl)
        self._history = HistoryGrid()
        self._history.thumb_clicked.connect(self._viewer.show_png)
        self._history.thumb_clicked.connect(self._zoom_image)
        self._viewer.zoom_requested.connect(self._zoom_image)
        scroll = QScrollArea()
        scroll.setWidget(self._history)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(_SCROLLBAR_OFF)
        rl.addWidget(scroll, 1)

        # ── Tori history (hidden until dual mode) ─────────────────────────
        self._tori_hist_lbl = QLabel("Tori History")
        self._tori_hist_lbl.setStyleSheet(f"color:{_BLUE};font-size:11px;")
        self._tori_hist_lbl.setVisible(False)
        rl.addWidget(self._tori_hist_lbl)
        self._tori_history = HistoryGrid()
        self._tori_history.thumb_clicked.connect(self._tori_viewer.show_png)
        self._tori_history.thumb_clicked.connect(self._zoom_image)
        self._tori_viewer.zoom_requested.connect(self._zoom_image)
        tori_scroll = QScrollArea()
        tori_scroll.setWidget(self._tori_history)
        tori_scroll.setWidgetResizable(True)
        tori_scroll.setHorizontalScrollBarPolicy(_SCROLLBAR_OFF)
        self._tori_scroll = tori_scroll
        self._tori_scroll.setVisible(False)
        rl.addWidget(tori_scroll, 1)

        splitter.addWidget(right_w)
        splitter.setSizes([760, 480])

        # ── Tabs: Live View | Sweep Gallery ───────────────────────────────
        # Intention: ADAPTIVE — the Sweep Gallery tab is always present and
        # immediately shows whatever configs exist on disk. It does not
        # require training to have started or the Live View to be visible.
        # Live View shows the single currently-training config; Sweep Gallery
        # shows all configs simultaneously so the user can compare them.
        tabs = QTabWidget()
        tabs.setStyleSheet(
            f"QTabWidget::pane {{ border:1px solid {_BORDER}; border-radius:4px; }}"
            f"QTabBar::tab {{ background:{_CARD}; color:{_SUB}; padding:5px 16px;"
            f"  border:1px solid {_BORDER}; border-bottom:none;"
            f"  border-radius:4px 4px 0 0; margin-right:2px; }}"
            f"QTabBar::tab:selected {{ background:{_DARK}; color:{_TEXT}; }}"
            f"QTabBar::tab:hover {{ background:#313244; }}"
        )
        live_tab = QWidget()
        live_lay = QVBoxLayout(live_tab)
        live_lay.setContentsMargins(0, 4, 0, 0)
        live_lay.setSpacing(0)
        live_lay.addWidget(splitter, 1)
        tabs.addTab(live_tab, "Live View")

        self._gallery = SweepGalleryPanel()
        tabs.addTab(self._gallery, "Sweep Gallery")

        detail_tab = QWidget()
        detail_lay = QVBoxLayout(detail_tab)
        detail_lay.setContentsMargins(4, 4, 4, 4)
        self._detail_text = QPlainTextEdit()
        self._detail_text.setReadOnly(True)
        self._detail_text.setPlainText("Waiting for training details...")
        detail_lay.addWidget(self._detail_text, 1)
        tabs.addTab(detail_tab, "System Details")

        log_tab = QWidget()
        log_lay = QVBoxLayout(log_tab)
        log_lay.setContentsMargins(4, 4, 4, 4)
        self._log = QPlainTextEdit()
        self._log.setReadOnly(True)
        self._log.setMaximumBlockCount(_MAX_LOG)
        log_lay.addWidget(self._log, 1)
        tabs.addTab(log_tab, "Log")

        root.addWidget(tabs, 1)

        # ── Log ───────────────────────────────────────────────────────────
        self._status = QStatusBar()
        self.setStatusBar(self._status)
        self._status.showMessage("Ready - configure and press Start Training.")

    # ── Config helpers ─────────────────────────────────────────────────────

    def _load_defaults(self):
        if not _DEFAULT_CONFIG.exists() or tomllib is None:
            return
        try:
            with open(_DEFAULT_CONFIG, "rb") as fh:
                raw = tomllib.load(fh)
            self._name_edit.setText(raw.get("experiment_name", "uhe-image-v1"))
            t = raw.get("train", {})
            self._epochs_edit.setText(str(t.get("epochs", 50)))
            d = raw.get("data", {})
            self._batch_edit.setText(str(d.get("batch_size", 32)))
            self._samples_edit.setText(str(d.get("epoch_samples", 10000)))
            self._workers_edit.setText(str(d.get("num_workers", 0)))
            o = raw.get("overseer", {})
            self._batch_min_edit.setText(str(o.get("min_batch_size", 1)))
            self._batch_max_edit.setText(str(o.get("max_batch_size", max(32, d.get("batch_size", 32)))))
            self._samples_min_edit.setText(str(o.get("min_epoch_samples", 2000)))
            self._samples_max_edit.setText(str(o.get("max_epoch_samples", max(40000, d.get("epoch_samples", 10000)))))
            self._noise_min_edit.setText(str(o.get("min_noise_ceiling", 0.05)))
            self._noise_max_edit.setText(str(o.get("max_noise_ceiling", 0.30)))
            for folder in d.get("custom_image_dirs", []):
                if folder.strip():
                    self._folder_list.addItem(folder)
        except Exception:
            pass

    def _write_temp_config(self) -> str:
        if _DEFAULT_CONFIG.exists() and tomllib is not None:
            with open(_DEFAULT_CONFIG, "rb") as fh:
                raw = tomllib.load(fh)
        else:
            raw = {}

        raw["experiment_name"] = self._name_edit.text().strip() or "uhe-image-v1"
        raw.setdefault("train", {})
        raw["train"]["epochs"]        = int(self._epochs_edit.text() or 50)
        raw.setdefault("data", {})
        batch_size = int(self._batch_edit.text() or 32)
        epoch_samples = int(self._samples_edit.text() or 10000)
        raw["data"]["batch_size"]    = batch_size
        raw["data"]["epoch_samples"] = epoch_samples
        raw["data"]["num_workers"] = int(self._workers_edit.text() or 0)
        raw["data"]["custom_image_dirs"] = [
            self._folder_list.item(i).text()
            for i in range(self._folder_list.count())
        ]
        # Force absolute paths so runs always land in APEX/UHE regardless of
        # what directory the GUI process happens to have as its cwd.
        # Intention: relative paths like "runs" resolve against the process cwd
        # which is unpredictable when launched by the GUI -- using absolute paths
        # derived from this file's location makes them deterministic.
        # Always force absolute paths -- relative paths like "runs" resolve against
        # the process cwd which is unpredictable when launched via run.py or a
        # desktop shortcut. Absolute paths derived from _HERE (this file's parent
        # directory = APEX/UHE/) are deterministic regardless of cwd.
        raw.setdefault("output", {})
        raw["output"]["root"] = str((_HERE / "runs").resolve())
        raw.setdefault("data", {})
        if not raw["data"].get("root"):
            raw["data"]["root"] = str((_HERE / "data" / "uhe").resolve())

        # Always write tori_sweep settings — sweep is the only mode.
        # Intention: CLEAN — the config file is the single source of truth.
        # total_epochs drives the alternating trainer; num_tori values come
        # from the sweep config and are never user-settable.
        epochs = int(self._epochs_edit.text() or 50)
        raw.setdefault("tori_sweep", {})
        raw["tori_sweep"]["total_epochs"] = epochs

        raw.setdefault("overseer", {})
        raw["overseer"]["live_training_epochs"] = int(raw["overseer"].get("live_training_epochs", 10))
        batch_min = int(self._batch_min_edit.text() or 1)
        batch_max = int(self._batch_max_edit.text() or batch_size)
        samples_min = int(self._samples_min_edit.text() or 100)
        samples_max = int(self._samples_max_edit.text() or epoch_samples)
        noise_min = float(self._noise_min_edit.text() or 0.0)
        noise_max = float(self._noise_max_edit.text() or raw["train"].get("noise_ceiling", 0.20))
        raw["overseer"]["min_batch_size"] = max(1, min(batch_min, batch_max, batch_size))
        raw["overseer"]["max_batch_size"] = max(batch_size, batch_min, batch_max)
        raw["overseer"]["min_epoch_samples"] = max(1, min(samples_min, samples_max, epoch_samples))
        raw["overseer"]["max_epoch_samples"] = max(epoch_samples, samples_min, samples_max)
        raw["overseer"]["min_noise_ceiling"] = max(0.0, min(noise_min, noise_max, float(raw["train"].get("noise_ceiling", 0.20))))
        raw["overseer"]["max_noise_ceiling"] = min(1.0, max(float(raw["train"].get("noise_ceiling", 0.20)), noise_min, noise_max))
        raw.setdefault("tori_count", {})
        raw["tori_count"]["live_training_epochs"] = int(raw["tori_count"].get("live_training_epochs", 10))

        import tempfile as _tf
        tmp = _tf.NamedTemporaryFile(mode="wb", suffix=".toml", prefix="uhe_", delete=False)
        if tomli_w is not None:
            tomli_w.dump(raw, tmp)
        else:
            lines = []
            for k, v in raw.items():
                if isinstance(v, dict):
                    lines.append(f"\n[{k}]")
                    for sk, sv in v.items():
                        lines.append(f"{sk} = {_tv(sv)}")
                else:
                    lines.append(f"{k} = {_tv(v)}")
            tmp.write(("\n".join(lines) + "\n").encode())
        tmp.close()
        self._tmp_cfg_path = tmp.name
        return tmp.name

    # Run/output controls -------------------------------------------------

    def _sweep_root(self) -> Path:
        return _HERE / "runs" / "tori_sweep"

    def _configured_tori_values(self) -> list[int]:
        values = [4, 8, 16, 32, 64, 128, 256, 512]
        if _DEFAULT_CONFIG.exists() and tomllib is not None:
            try:
                with open(_DEFAULT_CONFIG, "rb") as fh:
                    raw = tomllib.load(fh)
                raw_values = raw.get("tori_sweep", {}).get("num_tori_values", values)
                values = [int(v) for v in raw_values]
            except Exception:
                pass
        return sorted(set(values))

    def _refresh_reset_model_combo(self) -> None:
        current = self._reset_combo.currentData() if hasattr(self, "_reset_combo") else None
        self._reset_combo.blockSignals(True)
        self._reset_combo.clear()
        self._reset_combo.addItem("All models", ("all", None))
        self._reset_combo.addItem("Overseer controller", ("controller", "overseer"))
        self._reset_combo.addItem("TORI-count controller", ("controller", "tori_count"))
        configured = self._configured_tori_values()
        seen = set(configured)
        for n in configured:
            self._reset_combo.addItem(f"TORI {n}", ("tori", n))
        root = self._sweep_root()
        if root.exists():
            for run_dir in sorted(root.glob("tori_*")):
                try:
                    n = int(run_dir.name.split("_")[1])
                except (IndexError, ValueError):
                    continue
                if n not in seen:
                    seen.add(n)
                    self._reset_combo.addItem(f"TORI {n}", ("tori", n))
        if current is not None:
            idx = self._reset_combo.findData(current)
            if idx >= 0:
                self._reset_combo.setCurrentIndex(idx)
        self._reset_combo.blockSignals(False)

    def _reset_live_state(self, clear_log: bool = True) -> None:
        self._history.clear()
        self._chart.clear()
        self._seen.clear()
        self._tori_history.clear()
        self._tori_chart.clear()
        self._seen_tori.clear()
        self._run_dir = None
        self._dual_mode = False
        self._tori_gb.setVisible(False)
        self._tori_hist_lbl.setVisible(False)
        self._tori_scroll.setVisible(False)
        self._viewer.clear_view()
        self._tori_viewer.clear_view()
        if hasattr(self, "_meta_lbl"):
            self._meta_lbl.setText("Meta: overseer + tori-count active")
        if hasattr(self, "_detail_text"):
            self._detail_text.setPlainText("Waiting for training details...")
        self._last_graph_detail = "Graph nodes: waiting for checkpoint"
        self._detail_tick = 0
        if clear_log:
            self._log.clear()
        for path in self._watcher.directories():
            self._watcher.removePath(path)

    def _confirm_stop_for_reset(self) -> bool:
        if self._process is None:
            return True
        answer = QMessageBox.question(
            self,
            "Stop training?",
            "Training is running. Stop it before changing saved model outputs?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return False
        self._stop_process(wait_ms=3000)
        return True

    def _remove_under_runs(self, path: Path) -> bool:
        runs_root = (_HERE / "runs").resolve()
        target = path.resolve()
        if target == runs_root or runs_root not in target.parents:
            return False
        if target.exists():
            shutil.rmtree(target)
        return True

    @Slot()
    def _clear_old_tests(self) -> None:
        if not self._confirm_stop_for_reset():
            return
        root = self._sweep_root()
        if root.exists():
            self._remove_under_runs(root)
        for extra in (_HERE / "runs" / "overseer", _HERE / "runs" / "tori_count"):
            if extra.exists():
                self._remove_under_runs(extra)
        root.mkdir(parents=True, exist_ok=True)
        self._reset_live_state(clear_log=True)
        self._gallery.clear()
        self._refresh_reset_model_combo()
        self._status.showMessage("Old sweep tests cleared. Ready to start over.")
        self._log.appendPlainText("[gui] Cleared old sweep tests and picture outputs.")

    @Slot()
    def _reset_selected_model(self) -> None:
        if not self._confirm_stop_for_reset():
            return
        kind, value = self._reset_combo.currentData()
        root = self._sweep_root()
        if kind == "all":
            if root.exists():
                self._remove_under_runs(root)
            for extra in (_HERE / "runs" / "overseer", _HERE / "runs" / "tori_count"):
                if extra.exists():
                    self._remove_under_runs(extra)
            root.mkdir(parents=True, exist_ok=True)
            msg = "Reset all model runs."
        elif kind == "controller":
            removed = False
            for target in (_HERE / "runs" / str(value), root / str(value)):
                if target.exists():
                    removed = self._remove_under_runs(target) or removed
            root.mkdir(parents=True, exist_ok=True)
            label = str(value).replace("_", "-")
            msg = f"Reset {label} controller." if removed else f"{label} controller was already clear."
        else:
            run_dir = root / f"tori_{int(value):04d}"
            if run_dir.exists():
                self._remove_under_runs(run_dir)
            root.mkdir(parents=True, exist_ok=True)
            msg = f"Reset TORI {int(value)} run."
        self._reset_live_state(clear_log=False)
        self._gallery.clear()
        self._gallery.refresh(root)
        self._refresh_reset_model_combo()
        self._status.showMessage(msg)
        self._log.appendPlainText(f"[gui] {msg}")

    # ── Folder controls ────────────────────────────────────────────────────

    @Slot()
    def _add_folder(self):
        d = QFileDialog.getExistingDirectory(self, "Select image folder")
        if d:
            self._folder_list.addItem(d)

    @Slot()
    def _remove_folder(self):
        for item in self._folder_list.selectedItems():
            self._folder_list.takeItem(self._folder_list.row(item))

    # ── Training controls ──────────────────────────────────────────────────

    @Slot()
    def _start(self):
        if self._process is not None:
            return
        self._history.clear()
        self._chart.clear()
        self._seen.clear()
        self._tori_history.clear()
        self._tori_chart.clear()
        self._seen_tori.clear()
        self._run_dir = None
        self._dual_mode = False
        self._tori_gb.setVisible(False)
        self._tori_hist_lbl.setVisible(False)
        self._tori_scroll.setVisible(False)
        self._mode_lbl.setText("SWEEP - HOLO / TORI")
        self._mode_lbl.setStyleSheet(
            f"color:{_BLUE}; font-size:11px; padding:4px 8px;"
            f" border:1px solid {_BLUE}; border-radius:4px;"
        )
        self._viewer.setText("Waiting for first epoch...")
        self._tori_viewer.setText("Waiting for first epoch...")
        self._log.clear()
        self._launch()

    @Slot()
    def _retrain(self):
        if self._process is not None:
            self._stop_process(wait_ms=3000)
        # Intention: clear ALL UI state from the previous run so the new run
        # starts with a blank slate — both holo and tori panels reset cleanly.
        self._history.clear()
        self._chart.clear()
        self._seen.clear()
        self._tori_history.clear()
        self._tori_chart.clear()
        self._seen_tori.clear()
        self._run_dir = None
        self._dual_mode = False
        self._tori_gb.setVisible(False)
        self._tori_hist_lbl.setVisible(False)
        self._tori_scroll.setVisible(False)
        self._mode_lbl.setText("SWEEP - HOLO / TORI")
        self._mode_lbl.setStyleSheet(
            f"color:{_BLUE}; font-size:11px; padding:4px 8px;"
            f" border:1px solid {_BLUE}; border-radius:4px;"
        )
        self._viewer.setText("Waiting for first epoch...")
        self._tori_viewer.setText("Waiting for first epoch...")
        self._log.clear()
        self._launch()

    @Slot()
    def _stop(self):
        self._stop_process(wait_ms=3000)

    def _stop_process(self, wait_ms: int = 3000) -> None:
        """Stop the active training subprocess and do not restart it."""
        if self._process is not None:
            try:
                self._process.finished.disconnect()
            except (RuntimeError, TypeError):
                pass
            self._process.terminate()
            if not self._process.waitForFinished(wait_ms):
                self._process.kill()
                self._process.waitForFinished(wait_ms)
            self._process = None
        self._start_btn.setEnabled(True)
        self._retrain_btn.setEnabled(False)
        self._stop_btn.setEnabled(False)
        self._poll.stop()
        self._status.showMessage("Training stopped.")

    def closeEvent(self, event) -> None:
        """Closing the GUI always stops training; no run is resumed implicitly."""
        self._stop_process(wait_ms=3000)
        super().closeEvent(event)

    def _launch(self):
        cfg = self._write_temp_config()
        # Always run the tori sweep — it is the only training mode.
        # Intention: ADAPTIVE — the sweep explores all num_tori values from
        # the config automatically. The holo baseline always trains alongside
        # so the comparison is built in by design, not by user selection.
        args = [str(_RUN_PY), "--headless", cfg, "--sweep-tori"]
        self._process = QProcess(self)
        env = QProcessEnvironment.systemEnvironment()
        env.insert("UHE_GUI_SUBPROCESS", "1")
        self._process.setProcessEnvironment(env)
        # Pin working directory to APEX/UHE/ so all relative paths inside
        # run.py and sweep_tori.py resolve correctly regardless of where
        # the GUI process was launched from.
        # Intention: CLEAN — without this, QProcess inherits whatever CWD the
        # GUI was opened from, causing runs/ to appear in the wrong location.
        self._process.setWorkingDirectory(str(_HERE))
        self._process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self._process.readyRead.connect(self._on_stdout)
        self._process.finished.connect(self._on_finished)
        self._process.start(sys.executable, args)
        self._start_btn.setEnabled(False)
        self._retrain_btn.setEnabled(True)
        self._stop_btn.setEnabled(True)
        self._poll.start()
        self._status.showMessage("Training started...")

    # ── Subprocess I/O ─────────────────────────────────────────────────────

    @Slot()
    def _on_stdout(self):
        if self._process is None:
            return
        data = bytes(self._process.readAll()).decode("utf-8", errors="replace")
        for line in data.splitlines():
            self._log.appendPlainText(line)
            if "run_dir=" in line:
                # Update run_dir on every occurrence — mid-sweep the alternating
                # trainer prints a new run_dir= line for each num_tori config.
                # Intention: ADAPTIVE — the GUI follows the currently-training
                # config automatically without any user action.
                self._try_set_run_dir(line)

    def _try_set_run_dir(self, line: str):
        try:
            rd = line.split("run_dir=")[-1].strip()
            p = Path(rd)
            if p.exists():
                self._run_dir = p
                # Dual-mode check: alternating trainer writes to holo/ and tori/
                # subdirectories. Detect these and activate the split panel layout.
                # Intention: ADAPTIVE — the GUI infers which mode was launched
                # from the directory structure that the trainer creates.
                holo_samples = p / "holo" / "samples"
                tori_samples = p / "tori" / "samples"
                if holo_samples.exists() and tori_samples.exists():
                    self._activate_dual_mode(holo_samples, tori_samples)
                else:
                    # Standard mode: watch run_dir/samples/ as before.
                    samples = p / "samples"
                    samples.mkdir(exist_ok=True)
                    self._watcher.addPath(str(samples))
                    self._status.showMessage(f"Watching {samples}")
        except Exception:
            pass

    def _activate_dual_mode(self, holo_samples: Path, tori_samples: Path) -> None:
        """Switch UI to dual-model layout and watch both sample directories.

        Called when the alternating trainer's holo/ and tori/ subdirectories
        are first detected. Safe to call multiple times — idempotent after the
        first activation. Intention: SMOOTH transition — panels slide into view
        only when there is data to show, not at launch.
        """
        if not self._dual_mode:
            self._dual_mode = True
            self._tori_gb.setVisible(True)
            self._tori_hist_lbl.setVisible(True)
            self._tori_scroll.setVisible(True)
            self._mode_lbl.setText("ALTERNATING - HOLO / TORI")
            self._mode_lbl.setStyleSheet(
                f"color:{_BLUE}; font-size:11px; padding:4px 8px;"
                f" border:1px solid {_BLUE}; border-radius:4px;"
            )
        self._watcher.addPath(str(holo_samples))
        self._watcher.addPath(str(tori_samples))
        self._status.showMessage("Dual-model mode - watching holographic + tori")

    @Slot(int, QProcess.ExitStatus)
    def _on_finished(self, code: int, _):
        self._process = None
        self._start_btn.setEnabled(True)
        self._retrain_btn.setEnabled(False)
        self._stop_btn.setEnabled(False)
        self._poll.stop()
        self._scan_samples("")
        msg = "Training finished." if code == 0 else f"Process exited (code {code})."
        self._status.showMessage(msg)
        self._log.appendPlainText(f"\n[gui] {msg}")

    # ── Sample watching ─────────────────────────────────────────────────────

    def _poll_tick(self):
        if self._run_dir is None:
            for line in reversed(self._log.toPlainText().splitlines()):
                if "run_dir=" in line:
                    self._try_set_run_dir(line)
                    break
        elif not self._dual_mode:
            # Deferred dual-mode detection: the alternating trainer creates holo/
            # and tori/ subdirs lazily after the first epoch completes. Poll until
            # they appear, then switch the UI into dual-model layout.
            # Intention: ADAPTIVE — no need for the user to pre-select mode.
            holo_s = self._run_dir / "holo" / "samples"
            tori_s = self._run_dir / "tori" / "samples"
            if holo_s.exists() and tori_s.exists():
                self._activate_dual_mode(holo_s, tori_s)
        # Refresh the sweep gallery every tick so all tori configs stay current.
        # Intention: ADAPTIVE — the gallery root is derived from the same output
        # path the trainer uses, so no extra configuration is needed. Configs
        # appear in the gallery as soon as their run_dir is created on disk.
        self._gallery.refresh(_HERE / "runs" / "tori_sweep")
        self._refresh_reset_model_combo()
        self._refresh_meta_status()
        self._refresh_detail_status()
        self._scan_samples("")

    def _refresh_meta_status(self) -> None:
        parts = []
        if self._run_dir is not None:
            ov = self._last_jsonl(self._run_dir / "overseer_active_changes.jsonl")
            if ov:
                new = ov.get("new", {})
                noise = new.get("noise_ceiling", 0.0)
                try:
                    noise_text = f"{float(noise):.2f}"
                except Exception:
                    noise_text = "?"
                parts.append(
                    f"batch {new.get('batch_size', '?')} | items {new.get('epoch_samples', '?')} | noise {noise_text}"
                )
        tc = self._last_jsonl(self._sweep_root() / "tori_count_active_changes.jsonl")
        if tc:
            parts.append(f"new tori {tc.get('num_tori', '?')}")
        self._meta_lbl.setText("Meta: " + (" ; ".join(parts) if parts else "overseer + tori-count active"))

    def _refresh_detail_status(self) -> None:
        if not hasattr(self, "_detail_text"):
            return
        root = self._sweep_root()
        run_dir = self._run_dir
        lines: list[str] = []

        if run_dir is None:
            lines.append("Current: waiting for active run directory")
        else:
            lines.append(f"Current: {run_dir.name}")
            progress = self._read_json(run_dir / "progress.json")
            if progress:
                batch = progress.get("batch", "?")
                total = progress.get("total_batches", "?")
                lines.append(f"Phase: {progress.get('label', '?')}  [{batch}/{total}]")
                if "batch_content_pct" in progress:
                    lines.append(
                        "Current batch: "
                        f"content {float(progress.get('batch_content_pct', 0.0))*100.0:.2f}% | "
                        f"modality {float(progress.get('batch_modality_acc', 0.0))*100.0:.2f}% | "
                        f"meta {float(progress.get('batch_metadata_acc', 0.0))*100.0:.2f}% | "
                        f"loss {float(progress.get('batch_loss', 0.0)):.4f}"
                    )
                if "running_content_pct" in progress:
                    lines.append(
                        "Running epoch: "
                        f"content {float(progress.get('running_content_pct', 0.0))*100.0:.2f}% | "
                        f"modality {float(progress.get('running_modality_acc', 0.0))*100.0:.2f}% | "
                        f"meta {float(progress.get('running_metadata_acc', 0.0))*100.0:.2f}%"
                    )
            comparison = self._last_jsonl(run_dir / "comparison.jsonl")
            if comparison:
                h = float(comparison.get("holo_val_content_pct", 0.0)) * 100.0
                t = float(comparison.get("tori_val_content_pct", 0.0)) * 100.0
                adv = float(comparison.get("tori_advantage_pp", t - h))
                lines.append(f"Latest score: HOLO {h:.2f}% | TORI {t:.2f}% | advantage {adv:+.2f}pp")

        best = self._best_completed_result(root)
        if best:
            lines.append(
                f"Best completed: TORI {int(best.get('num_tori', 0))} "
                f"score {float(best.get('tori_val_content_pct', 0.0))*100.0:.2f}% "
                f"adv {float(best.get('tori_advantage_pp', 0.0)):+.2f}pp"
            )

        ov = self._last_jsonl((run_dir or root) / "overseer_active_changes.jsonl")
        if ov:
            old = ov.get("old", {})
            new = ov.get("new", {})
            lines.append(
                "Overseer: "
                f"batch {old.get('batch_size', '?')}->{new.get('batch_size', '?')}, "
                f"samples {old.get('epoch_samples', '?')}->{new.get('epoch_samples', '?')}, "
                f"noise {self._fmt_float(old.get('noise_ceiling'))}->{self._fmt_float(new.get('noise_ceiling'))}"
            )
        else:
            best_ov = self._read_json(root / "overseer" / "overseer_best_result.json")
            if best_ov and best_ov.get("selected_result"):
                sel = best_ov["selected_result"]
                lines.append(f"Overseer: best candidate follows TORI {sel.get('num_tori', '?')}")

        tc = self._last_jsonl(root / "tori_count_active_changes.jsonl")
        best_tc = self._read_json(root / "tori_count" / "tori_count_best_result.json")
        if tc:
            lines.append(f"TORI-count: added TORI {tc.get('num_tori', '?')}")
        if best_tc:
            lines.append(
                f"TORI-count best: predicts {best_tc.get('predicted_count', '?')} "
                f"near tested TORI {best_tc.get('selected_result', {}).get('num_tori', '?')}"
            )

        self._detail_tick += 1
        if self._detail_tick == 1 or self._detail_tick % 5 == 0:
            self._last_graph_detail = self._graph_detail_text(run_dir, root)
        lines.append(self._last_graph_detail)
        self._detail_text.setPlainText("\n".join(lines))

    def _read_json(self, path: Path) -> dict | None:
        if not path.exists():
            return None
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return None

    def _best_completed_result(self, root: Path) -> dict | None:
        best = None
        for comp in root.glob("tori_*/comparison.jsonl"):
            rec = self._last_jsonl(comp)
            if rec is None:
                continue
            if best is None or rec.get("tori_val_content_pct", 0.0) > best.get("tori_val_content_pct", 0.0):
                best = rec
        return best

    def _graph_detail_text(self, run_dir: Path | None, root: Path) -> str:
        parts: list[str] = []
        if run_dir is not None:
            counts = self._checkpoint_graph_counts(run_dir / "checkpoint_latest.pt")
            if counts:
                parts.extend(counts)
            else:
                parts.append("Graph nodes: current checkpoint pending")
        ov = self._controller_graph_count(root / "overseer" / "overseer_best.pt", "Overseer")
        tc = self._controller_graph_count(root / "tori_count" / "tori_count_best.pt", "TORI-count")
        if ov:
            parts.append(ov)
        if tc:
            parts.append(tc)
        return " | ".join(parts) if parts else "Graph nodes: waiting for checkpoint"

    def _checkpoint_graph_counts(self, path: Path) -> list[str]:
        if not path.exists():
            return []
        try:
            import torch
            ck = torch.load(path, map_location="cpu", weights_only=False)
        except Exception:
            return ["Graph nodes: checkpoint unreadable"]
        parts = []
        for label, key in (("HOLO", "holo_state"), ("TORI", "tori_state")):
            sd = ck.get(key)
            if isinstance(sd, dict):
                part = self._mask_count(sd.get("backbone.active_mask"), label)
                if part:
                    parts.append(part)
        sd = ck.get("tori_state")
        if isinstance(sd, dict):
            for label, key in (
                ("TORI attention", "encoder.meta.attention_graph.active_mask"),
                ("TORI frequency", "encoder.meta.frequency_graph.active_mask"),
                ("TORI count", "encoder.meta.count_graph.active_mask"),
            ):
                part = self._mask_count(sd.get(key), label)
                if part:
                    parts.append(part)
        return parts

    def _controller_graph_count(self, path: Path, label: str) -> str | None:
        if not path.exists():
            return None
        try:
            import torch
            ck = torch.load(path, map_location="cpu", weights_only=False)
            sd = ck.get("state_dict", {})
            return self._mask_count(sd.get("backbone.active_mask"), label)
        except Exception:
            return f"{label}: checkpoint unreadable"

    def _mask_count(self, mask, label: str) -> str | None:
        if mask is None or not hasattr(mask, "shape"):
            return None
        try:
            active = int((mask > 0.5).sum().item())
            levels = [int((mask[i] > 0.5).sum().item()) for i in range(mask.shape[0])]
            return f"{label}: {active}/{int(mask.numel())} active nodes levels {levels}"
        except Exception:
            return None

    def _fmt_float(self, value) -> str:
        try:
            return f"{float(value):.2f}"
        except Exception:
            return "?"

    def _last_jsonl(self, path: Path) -> dict | None:
        if not path.exists():
            return None
        try:
            lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
            return json.loads(lines[-1]) if lines else None
        except Exception:
            return None

    @Slot(str)
    def _scan_samples(self, _=""):
        """Dispatch sample scanning based on current mode.

        In STANDARD mode, scans run_dir/samples/ for a single model.
        In DUAL mode, scans both run_dir/holo/samples/ and run_dir/tori/samples/
        independently so each panel updates at its own cadence.
        Intention: ADAPTIVE — no conditional logic at the call sites; mode is
        resolved once here and delegated to _scan_model_dir.
        """
        if self._run_dir is None:
            return
        if self._dual_mode:
            self._scan_model_dir(
                self._run_dir / "holo" / "samples",
                self._seen, self._viewer, self._chart, self._history,
                label="HOLO",
            )
            self._scan_model_dir(
                self._run_dir / "tori" / "samples",
                self._seen_tori, self._tori_viewer, self._tori_chart, self._tori_history,
                label="TORI",
            )
        else:
            samples = self._run_dir / "samples"
            if not samples.exists():
                return
            self._scan_model_dir(
                samples,
                self._seen, self._viewer, self._chart, self._history,
                label="",
            )

    def _scan_model_dir(
        self,
        samples: Path,
        seen: set,
        viewer: "LatestViewer",
        chart: "MetricsChart",
        history: "HistoryGrid",
        label: str,
    ) -> None:
        """Scan one model samples directory and update its UI panels.

        Processes all unvisited epoch_*_record.json files in samples, loads
        the corresponding overview (or sample_00 fallback) PNG, and updates the
        viewer, chart, and history thumbnail grid.

        Args:
            samples: Directory to scan (run_dir/samples/ or run_dir/model/samples/).
            seen:    Set of already-processed epoch numbers (mutated in place).
            viewer:  LatestViewer to display the most recent overview image.
            chart:   MetricsChart to receive the epoch metrics record.
            history: HistoryGrid to receive the new thumbnail card.
            label:   Short prefix for status bar message ("HOLO", "TORI", or "").
        """
        if not samples.exists():
            return
        latest = samples / "latest_overview.png"
        if latest.exists():
            viewer.show_png(latest)
            prefix = f"[{label}] " if label else ""
            self._status.showMessage(f"{prefix}Live preview updated")
        for rec_p in sorted(samples.glob("epoch_*_record.json")):
            try:
                epoch = int(rec_p.stem.split("_")[1])
            except (IndexError, ValueError):
                continue
            if epoch in seen:
                continue
            try:
                rec = json.loads(rec_p.read_text())
            except Exception:
                continue
            # Prefer the overview grid (all samples) over just sample_00.
            # Intention: overview.png gives the user all N_VIZ pairs at
            # a glance. Fall back to sample_00 for older run directories.
            overview = samples / f"epoch_{epoch:04d}_overview.png"
            sample0  = samples / f"epoch_{epoch:04d}_sample_00.png"
            png = overview if overview.exists() else sample0
            if not png.exists():
                continue
            seen.add(epoch)
            pct = rec.get("val_content_pct")
            history.add_card(png, epoch, pct)
            viewer.show_png(png)
            chart.add_record({
                "epoch":        epoch,
                "content_pct":  rec.get("val_content_pct", 0.0),
                "modality_acc": rec.get("val_modality_acc", 0.0),
                "metadata_acc": rec.get("val_metadata_acc", 0.0),
            })
            prefix = f"[{label}] " if label else ""
            self._status.showMessage(
                f"{prefix}Epoch {epoch}  |  "
                f"content={rec.get('val_content_pct', 0)*100:.1f}%  "
                f"modality={rec.get('val_modality_acc', 0)*100:.1f}%  "
                f"meta={rec.get('val_metadata_acc', 0)*100:.1f}%"
            )

    @Slot(Path)
    def _zoom_image(self, path: Path):
        """Open a full-size zoom dialog for the given image path.

        Intention: SMOOTH — clicking any reconstruction image (thumbnail or
        live viewer) opens a scrollable full-resolution view without leaving
        the application or losing training focus.
        """
        if path and path.exists():
            dlg = ZoomDialog(path, parent=self)
            dlg.exec()

    def closeEvent(self, e):
        # Kill the training subprocess before the window closes so it does not
        # become a zombie process. Intention: CLEAN -- no orphaned trainers.
        if self._process is not None:
            self._process.kill()
            self._process.waitForFinished(2000)
        super().closeEvent(e)


# -- TOML value serialiser (fallback when tomli_w is unavailable) ----------

def _tv(v) -> str:
    """Convert a Python value to a TOML literal string.

    Covers the types produced by _write_temp_config: bool, int, float, str,
    and list-of-str (for custom_image_dirs). Anything else falls back to repr.
    Intention: lets the GUI write a valid temp config even when tomli_w is not
    installed -- the only hard dependency is tomllib (stdlib in 3.11+).
    """
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    if isinstance(v, str):
        import json as _json
        return _json.dumps(v)
    if isinstance(v, list):
        return "[" + ", ".join(_tv(x) for x in v) + "]"
    return repr(v)


# -- Entry point ------------------------------------------------------------

def main() -> None:
    """Launch the UHE training GUI."""
    app = QApplication.instance() or QApplication(sys.argv)
    font = app.font()
    if font.pointSize() <= 0:
        font.setPointSize(9)
        app.setFont(font)
    win = UHEWindow()

    def compact_geometry() -> None:
        screen = app.primaryScreen()
        if screen is None:
            win.resize(960, 460)
            return
        available = screen.availableGeometry()
        width = min(960, max(700, available.width() - 120))
        height = min(460, max(360, available.height() - _TERMINAL_RESERVE_H))
        x = available.x() + 24
        y = available.y() + 24
        win.showNormal()
        win.setMinimumSize(0, 0)
        win.setMaximumSize(16777215, max(360, available.height() - _TERMINAL_RESERVE_H))
        win.setGeometry(x, y, width, height)

    screen = app.primaryScreen()
    if screen is not None:
        compact_geometry()
    win.show()
    QTimer.singleShot(0, compact_geometry)
    QTimer.singleShot(250, compact_geometry)
    sys.exit(app.exec())


def run_gui() -> None:
    """Compatibility entry point used by run.py and the CLI."""
    main()


if __name__ == "__main__":
    main()
