# WARP3/bench/gui_shots.py
#
# ============================================================================
#  Pathway   : WARP3/bench/gui_shots.py
#  Used by   : run by hand or through the command lane: python -B bench/gui_shots.py ; writes one picture a tab
#              to state/diagnostics/gui_shots/<key>.png. BUILD_LOG 2591.
#  Uses      : warp2/app/feed.py (Feed - its last kept reading only; the reader is NOT started),
#              warp2/app/lean/parts.py (PARTS - every tab and its maker), warp2/app/theme.py; PySide6 (each tab
#              drawn with WA_DontShowOnScreen - the machine's real fonts, nothing put on the screen).
#  Description:
#    EVERY TAB OF THE WINDOW DRAWN OFF SCREEN AND SAVED AS A PICTURE, so the whole window can be looked at tab by
#    tab without touching the screen a person is using. It does not open the window (so it does not take the one
#    window's place), does not start a reader, and writes nothing but the pictures: each tab is made by its own
#    maker from the feed's last kept reading, given that reading, left a moment to draw, and saved.
#  User intention (Andrew, 2026-12-03 19:38): "lets work on the gui and try to clean it up and just have what a
#    person would want to see on each tab".
# ============================================================================
"""Every tab of the window drawn off screen from the last kept reading and saved as a picture."""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

OUT = ROOT / "state" / "diagnostics" / "gui_shots"


def _pump(app, seconds: float) -> None:
    """Intention: the events run for a while, as they would on screen, so a tab draws what it was given."""
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.02)


def run(seconds_a_tab: float) -> list:
    """Intention: each tab made, given the last reading, drawn and saved; what was saved, said."""
    from PySide6.QtCore import QSize, Qt
    from PySide6.QtGui import QColor, QPalette
    from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget
    app = QApplication.instance() or QApplication([])
    from warp2.app import theme
    from warp2.app.feed import Feed
    from warp2.app.lean.parts import PARTS
    theme.apply()
    feed = Feed(ROOT, ROOT / "state")
    OUT.mkdir(parents=True, exist_ok=True)
    said = []
    for key, words, _holds, _icon, _bottom, maker in PARTS:
        began = time.time()
        try:
            page = maker(feed)
            # Intention: drawn by the machine's own window system (so its real fonts) but never put on the screen,
            # on the dark ground the window gives a page (a page alone has none of its own).
            ground = QWidget()
            ground.setAttribute(Qt.WA_DontShowOnScreen, True)
            ground.setAutoFillBackground(True)
            dark = ground.palette()
            dark.setColor(QPalette.Window, QColor(32, 32, 32))   # fault: ok the Fluent dark window's own ground, for a picture
            ground.setPalette(dark)
            box = QVBoxLayout(ground)
            box.setContentsMargins(0, 0, 0, 0)
            box.addWidget(page)
            ground.resize(QSize(1180, 900))   # fault: ok the middle of the window at its opening size, for a picture
            ground.show()
            if feed.last and hasattr(page, "take"):
                page.take(feed.last)   # Intention: as the window's slot hands a page the newest reading (lean/slot.py).
            _pump(app, seconds_a_tab)
            ground.grab().save(str(OUT / f"{key}.png"))
            ground.close()
            ground.deleteLater()
            row = {"tab": key, "name": words, "seconds": round(time.time() - began, 1)}
        except Exception as error:  # fault: ok - a tab that will not draw is named in the measure, not hidden
            row = {"tab": key, "name": words, "error": repr(error)}
        said.append(row)
        print(row, flush=True)
    return said


if __name__ == "__main__":
    run(float(sys.argv[1]) if len(sys.argv) > 1 else 6.0)
    os._exit(0)   # Intention: no reader or worker a tab started is waited for; the pictures are saved.
