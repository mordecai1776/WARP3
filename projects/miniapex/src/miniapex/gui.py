# Path: APEX/MiniAPEX/src/miniapex/gui.py
#
# Used by: user (live MiniAPEX viewer)
# Uses:    run_train.py (training subprocess), runs/ (compare.jsonl, progress.json,
#          samples/latest.png), PySide6
#
# Description:
#   Live viewer for MiniAPEX. Beyond the holo-vs-tori PSNR curve and the
#   [ORIGINAL | HOLO | TORI] reconstruction, it shows the thing that makes this
#   APEX: the CONVERGENCE LOOPS — concept-loop and action-loop DEPTH and ENERGY
#   for both models, live. As training learns what to fire, the depths should
#   fall from the max toward data-dependent values.

from __future__ import annotations

import json
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QProcess, QProcessEnvironment
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QApplication, QGridLayout, QGroupBox, QHBoxLayout, QLabel, QMainWindow,
    QProgressBar, QPushButton, QStatusBar, QVBoxLayout, QWidget,
)

HOLO = "#ff9d4d"
TORI = "#4da3ff"
RUN_DIR = Path("runs")
MAX_DEPTH = 8

_STYLE = """
QMainWindow, QWidget { background:#16161a; color:#ddd; }
QGroupBox { border:1px solid #333; border-radius:6px; margin-top:8px; }
QGroupBox::title { subcontrol-origin: margin; left:8px; padding:0 4px; color:#aaa; }
QPushButton { background:#2a2a32; border:1px solid #444; border-radius:5px; padding:6px 14px; }
QPushButton:disabled { color:#666; }
QProgressBar { background:#222; border:1px solid #333; border-radius:4px; height:12px; text-align:center; }
"""


def _read_rows(run_dir: Path) -> list[dict]:
    p = run_dir / "compare.jsonl"
    if not p.exists():
        return []
    rows = []
    for line in p.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                rows.append(json.loads(line))
            except Exception:
                pass
    return rows


class PsnrChart(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._rows: list[dict] = []
        self.setMinimumHeight(200)

    def set_rows(self, rows: list[dict]) -> None:
        self._rows = rows
        self.update()

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#101014"))
        w, h, pad = self.width(), self.height(), 34
        p.setPen(QPen(QColor("#444"), 1))
        p.drawLine(pad, h - pad, w - 8, h - pad)
        p.drawLine(pad, 8, pad, h - pad)
        if not self._rows:
            p.setPen(QColor("#777"))
            p.drawText(self.rect(), Qt.AlignCenter, "waiting for training…")
            return
        vals = [r["holo"]["psnr"] for r in self._rows] + [r["tori"]["psnr"] for r in self._rows]
        lo, hi = min(vals), max(vals)
        hi = hi if hi - lo > 1e-6 else lo + 1.0
        n = max(len(self._rows), 2)
        for key, color in (("holo", HOLO), ("tori", TORI)):
            p.setPen(QPen(QColor(color), 2))
            prev = None
            for i, r in enumerate(self._rows):
                x = pad + (w - pad - 8) * (i / (n - 1))
                y = (h - pad) - (h - pad - 8) * ((r[key]["psnr"] - lo) / (hi - lo))
                if prev:
                    p.drawLine(int(prev[0]), int(prev[1]), int(x), int(y))
                prev = (x, y)
        p.setPen(QColor("#aaa"))
        p.drawText(pad + 4, 16, f"val PSNR dB  [{lo:.1f}..{hi:.1f}]   holo=orange  tori=blue")


class LoopGauges(QGroupBox):
    """Live concept/action loop depth + energy for holo and tori."""

    def __init__(self, parent=None) -> None:
        super().__init__("Convergence loops  (depth → falls as it learns to stop;  energy)", parent)
        grid = QGridLayout(self)
        self._bars: dict[str, QProgressBar] = {}
        self._labels: dict[str, QLabel] = {}
        grid.addWidget(QLabel(""), 0, 0)
        grid.addWidget(self._hdr("concept depth"), 0, 1)
        grid.addWidget(self._hdr("concept energy"), 0, 2)
        grid.addWidget(self._hdr("action depth"), 0, 3)
        grid.addWidget(self._hdr("action energy"), 0, 4)
        for r, (model, color) in enumerate((("holo", HOLO), ("tori", TORI)), start=1):
            tag = QLabel(model.upper()); tag.setStyleSheet(f"color:{color}; font-weight:bold;")
            grid.addWidget(tag, r, 0)
            for c, key in enumerate(("concept_depth", "concept_energy", "action_depth", "action_energy"), start=1):
                bar = QProgressBar(); bar.setTextVisible(True)
                bar.setStyleSheet(f"QProgressBar::chunk{{background:{color};border-radius:3px;}}")
                self._bars[f"{model}.{key}"] = bar
                grid.addWidget(bar, r, c)

    @staticmethod
    def _hdr(text: str) -> QLabel:
        lbl = QLabel(text); lbl.setStyleSheet("color:#888; font-size:10px;"); return lbl

    def update_from(self, prog: dict) -> None:
        for model in ("holo", "tori"):
            d = prog.get(model, {})
            for key, top in (("concept_depth", MAX_DEPTH), ("concept_energy", 10.0),
                             ("action_depth", MAX_DEPTH), ("action_energy", 3.0)):
                bar = self._bars[f"{model}.{key}"]
                val = float(d.get(key, 0.0))
                bar.setMaximum(1000)
                bar.setValue(int(min(val / top, 1.0) * 1000))
                bar.setFormat(f"{val:.2f}")


class MiniApexWindow(QMainWindow):
    def __init__(self, run_dir: Path = RUN_DIR) -> None:
        super().__init__()
        self._run_dir = run_dir
        self._proc: QProcess | None = None
        self.setWindowTitle("MiniAPEX — holo vs tori convergence loop")
        self.resize(960, 860)
        self.setStyleSheet(_STYLE)

        central = QWidget(); root = QVBoxLayout(central)
        self._status = QLabel("idle"); self._status.setFont(QFont("", 13))
        root.addWidget(self._status)
        self._gauges = LoopGauges(); root.addWidget(self._gauges)
        self._chart = PsnrChart(); root.addWidget(self._chart)
        cap = QLabel("ORIGINAL    |    HOLO    |    TORI"); cap.setAlignment(Qt.AlignCenter)
        root.addWidget(cap)
        self._recon = QLabel(); self._recon.setAlignment(Qt.AlignCenter); self._recon.setMinimumHeight(180)
        root.addWidget(self._recon, 1)
        btns = QHBoxLayout()
        self._start = QPushButton("Start training"); self._start.clicked.connect(self._start_training)
        self._stop = QPushButton("Stop"); self._stop.clicked.connect(self._stop_training); self._stop.setEnabled(False)
        btns.addWidget(self._start); btns.addWidget(self._stop); btns.addStretch(1)
        root.addLayout(btns)
        self.setCentralWidget(central); self.setStatusBar(QStatusBar())

        self._timer = QTimer(self); self._timer.timeout.connect(self._refresh); self._timer.start(1500)
        self._refresh()

    def _refresh(self) -> None:
        self._chart.set_rows(_read_rows(self._run_dir))
        prog = self._run_dir / "progress.json"
        if prog.exists():
            try:
                d = json.loads(prog.read_text(encoding="utf-8"))
                self._gauges.update_from(d)
                hp, tp = d.get("holo", {}).get("psnr", 0), d.get("tori", {}).get("psnr", 0)
                lead = "tori" if tp >= hp else "holo"
                self._status.setText(f"epoch {d.get('epoch')}/{d.get('epochs')}   "
                                     f"holo {hp:.2f} dB   tori {tp:.2f} dB   → {lead} ahead")
            except Exception:
                pass
        latest = self._run_dir / "samples" / "latest.png"
        if latest.exists():
            pix = QPixmap(str(latest))
            if not pix.isNull():
                self._recon.setPixmap(pix.scaledToWidth(min(900, pix.width() * 2), Qt.SmoothTransformation))

    def _start_training(self) -> None:
        if self._proc is not None:
            return
        proc = QProcess(self)
        env = QProcessEnvironment.systemEnvironment()
        env.insert("PYTHONPATH", "src;../UHE/src;../adaptive_layers_by_attention/src")
        proc.setProcessEnvironment(env)
        proc.setProgram(sys.executable); proc.setArguments(["run_train.py"])
        proc.finished.connect(self._on_finished); proc.start()
        self._proc = proc
        self._start.setEnabled(False); self._stop.setEnabled(True)
        self.statusBar().showMessage("training started")

    def _stop_training(self) -> None:
        if self._proc is not None:
            self._proc.kill()

    def _on_finished(self) -> None:
        self._proc = None
        self._start.setEnabled(True); self._stop.setEnabled(False)
        self.statusBar().showMessage("training stopped")


def main() -> None:
    app = QApplication(sys.argv)
    win = MiniApexWindow(); win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
