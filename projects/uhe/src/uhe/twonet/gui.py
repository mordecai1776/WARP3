# Path: APEX/UHE/src/uhe/twonet/gui.py
#
# Used by: user (live viewer for the two-network holo/tori test)
# Uses:    run_twonet.py (training subprocess), runs/twonet/ (compare.jsonl,
#          progress.json, samples/latest.png), PySide6
#
# Description:
#   Clean live viewer for the new two-network format. Shows the holo-vs-tori
#   PSNR comparison curve, the latest [ORIGINAL | HOLO | TORI] reconstruction
#   panel, a status readout (epoch, both PSNRs, who is ahead), and Start/Stop
#   training. No sweep gallery, no tori-count/overseer panels -- those belonged
#   to the old format.
#
# User intention (2026-06-03): the GUI still compares holo vs tori, in the new
#   two-network writer/reader format.

from __future__ import annotations

import json
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QProcess, QProcessEnvironment
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QApplication, QHBoxLayout, QLabel, QMainWindow, QPushButton, QStatusBar,
    QVBoxLayout, QWidget,
)

HOLO_COLOR = "#ff9d4d"   # orange
TORI_COLOR = "#4da3ff"   # blue
RUN_DIR = Path("runs/twonet")


def _read_compare(run_dir: Path) -> list[dict]:
    path = run_dir / "compare.jsonl"
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            try:
                rows.append(json.loads(line))
            except Exception:
                pass
    return rows


class PsnrChart(QWidget):
    """Line chart: holo (orange) vs tori (blue) validation PSNR over epochs."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._rows: list[dict] = []
        self.setMinimumHeight(240)

    def set_rows(self, rows: list[dict]) -> None:
        self._rows = rows
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#16161a"))
        w, h = self.width(), self.height()
        pad = 36
        p.setPen(QPen(QColor("#444"), 1))
        p.drawLine(pad, h - pad, w - 8, h - pad)
        p.drawLine(pad, 8, pad, h - pad)
        if len(self._rows) < 1:
            p.setPen(QColor("#888"))
            p.drawText(self.rect(), Qt.AlignCenter, "waiting for training data…")
            return
        ys = [r.get("holo_psnr", 0.0) for r in self._rows] + [r.get("tori_psnr", 0.0) for r in self._rows]
        lo, hi = min(ys), max(ys)
        if hi - lo < 1e-6:
            hi = lo + 1.0
        n = max(len(self._rows), 2)

        def pt(i, val):
            x = pad + (w - pad - 8) * (i / (n - 1))
            y = (h - pad) - (h - pad - 8) * ((val - lo) / (hi - lo))
            return x, y

        for key, color in (("holo_psnr", HOLO_COLOR), ("tori_psnr", TORI_COLOR)):
            p.setPen(QPen(QColor(color), 2))
            prev = None
            for i, r in enumerate(self._rows):
                cur = pt(i, r.get(key, 0.0))
                if prev is not None:
                    p.drawLine(int(prev[0]), int(prev[1]), int(cur[0]), int(cur[1]))
                prev = cur
        p.setPen(QColor("#aaa"))
        p.drawText(pad + 4, 18, f"PSNR dB   [{lo:.1f} .. {hi:.1f}]   holo=orange  tori=blue")


class TwoNetWindow(QMainWindow):
    def __init__(self, run_dir: Path = RUN_DIR) -> None:
        super().__init__()
        self._run_dir = run_dir
        self.setWindowTitle("APEX — holo vs tori (two-network)")
        self.resize(900, 760)
        self._proc: QProcess | None = None

        central = QWidget()
        root = QVBoxLayout(central)

        self._status = QLabel("idle")
        self._status.setFont(QFont("", 12))
        root.addWidget(self._status)

        self._chart = PsnrChart()
        root.addWidget(self._chart)

        recon_label = QLabel("ORIGINAL  |  HOLO  |  TORI")
        recon_label.setAlignment(Qt.AlignCenter)
        root.addWidget(recon_label)
        self._recon = QLabel()
        self._recon.setAlignment(Qt.AlignCenter)
        self._recon.setMinimumHeight(200)
        root.addWidget(self._recon, 1)

        buttons = QHBoxLayout()
        self._start_btn = QPushButton("Start training")
        self._start_btn.clicked.connect(self._start)
        self._stop_btn = QPushButton("Stop")
        self._stop_btn.clicked.connect(self._stop)
        self._stop_btn.setEnabled(False)
        buttons.addWidget(self._start_btn)
        buttons.addWidget(self._stop_btn)
        root.addLayout(buttons)

        self.setCentralWidget(central)
        self.setStatusBar(QStatusBar())

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._refresh)
        self._timer.start(1500)
        self._refresh()

    def _refresh(self) -> None:
        rows = _read_compare(self._run_dir)
        self._chart.set_rows(rows)
        prog = self._run_dir / "progress.json"
        if prog.exists():
            try:
                d = json.loads(prog.read_text(encoding="utf-8"))
                lead = "tori" if d.get("tori_psnr", 0) >= d.get("holo_psnr", 0) else "holo"
                self._status.setText(
                    f"epoch {d.get('epoch')}/{d.get('epochs')}   "
                    f"holo {d.get('holo_psnr', 0):.2f} dB   tori {d.get('tori_psnr', 0):.2f} dB   "
                    f"→ {lead} ahead by {abs(d.get('tori_minus_holo_psnr', 0)):.2f} dB"
                )
            except Exception:
                pass
        latest = self._run_dir / "samples" / "latest.png"
        if latest.exists():
            pix = QPixmap(str(latest))
            if not pix.isNull():
                self._recon.setPixmap(pix.scaledToWidth(min(860, pix.width() * 2),
                                                        Qt.SmoothTransformation))

    def _start(self) -> None:
        if self._proc is not None:
            return
        proc = QProcess(self)
        env = QProcessEnvironment.systemEnvironment()
        env.insert("PYTHONPATH", "src;../adaptive_layers_by_attention/src")
        proc.setProcessEnvironment(env)
        proc.setProgram(sys.executable)
        proc.setArguments(["run_twonet.py"])
        proc.finished.connect(self._on_finished)
        proc.start()
        self._proc = proc
        self._start_btn.setEnabled(False)
        self._stop_btn.setEnabled(True)
        self.statusBar().showMessage("training started")

    def _stop(self) -> None:
        if self._proc is not None:
            self._proc.kill()

    def _on_finished(self) -> None:
        self._proc = None
        self._start_btn.setEnabled(True)
        self._stop_btn.setEnabled(False)
        self.statusBar().showMessage("training stopped")


def main() -> None:
    app = QApplication(sys.argv)
    win = TwoNetWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
