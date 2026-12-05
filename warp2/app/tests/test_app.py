# WARP3/warp2/app/tests/test_app.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/app/tests/test_app.py
#  Used by   : pytest (run_tests.py, RUN_TESTS.bat).
#  Uses      : warp2/app/* (with PySide6 drawing off screen), warp2/store/store.py,
#              warp2/ask/thread.py.
#  Description:
#    The one window proven without a screen: it opens on a real (scratch)
#    workspace, every page draws a reading without falling over and only the
#    page shown is held (BUILD_LOG 1642c), the chat
#    shows the conversation and keeps what he typed, the layouts are the same
#    every time, and the chart history thins without losing its ends.
#  User intention (Andrew): every part proven before it goes live.
# ============================================================================
from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")
pytest.importorskip("qfluentwidgets")
pytest.importorskip("pyqtgraph")


@pytest.fixture(scope="module")
def app():
    """Intention: one Qt application for every test here, dark Fluent theme set."""
    from PySide6.QtWidgets import QApplication
    application = QApplication.instance() or QApplication([])
    from warp2.app import theme
    theme.apply()
    return application


def _pump(app, seconds: float) -> None:
    """Intention: the window's events run for a while, as they would on screen."""
    import time
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.02)


def test_every_page_opens_and_draws_a_reading_and_only_the_page_shown_is_held(app, tmp_path):
    """Intention: the window opens on a real workspace and every page draws what the feed read; (BUILD_LOG 1642c) a page
    is made when its tab is shown and let go when another is - one page held at a time."""
    from pathlib import Path

    from warp2.app.window import WarpWindow
    from warp2.store.store import Store, store_home
    state = tmp_path / "state"
    store = Store(store_home(state), run="app")
    store.assert_fact("warp2/a.py", "has", attr="status", value="built")
    store.assert_fact("warp2/a.py", "depends_on", "warp2/b.py")
    store.close()
    window = WarpWindow(Path("."), state)
    window.show()
    # Intention (1642c): the first full reading is waited for while the reader is at it - on the live machine it took
    # past ten seconds beside the start's other readings.
    for _ in range(600):
        _pump(app, 0.1)
        if window.feed.last or not window.feed.reader.isRunning():
            break
    assert window.feed.last, "the feed read the machine"
    for name, slot in window.pages.items():
        window.switchTo(slot)
        _pump(app, 0.2)
        assert slot.page is not None and slot.page.isVisible(), name
        held = [key for key, other in window.pages.items() if other.page is not None]
        assert held == [name], f"only the page shown is held, not {held}"
    window.close()
    assert all(slot.page is None for slot in window.slots()), "closing the window lets every page go"


def test_the_chat_shows_the_conversation(app, tmp_path):
    """Intention: the turns on disk are drawn as bubbles; system side-work is left out."""
    from warp2.app.feed import Feed
    from warp2.app.pages.chat import ChatPage
    from warp2.ask.thread import ANDREW, WARP, Thread
    state = tmp_path / "state"
    thread = Thread(state)
    thread.add(ANDREW, "how is it going?")
    thread.add(WARP, "Webs: 3 use webs")
    thread.add(WARP, "well — nine parts proven")
    page = ChatPage(Feed(tmp_path, state))
    page.show()
    _pump(app, 0.3)
    page.take({})
    bubbles = [page.turns_box.itemAt(i).widget() for i in range(page.turns_box.count() - 1)]
    assert len(bubbles) == 2
    page.close_page()


def test_layouts_are_the_same_every_time():
    """Intention: the same graph is always laid out the same way; a flowchart reads top to bottom."""
    from warp2.app.parts.graph import layered_layout, spring_layout
    names = ["a", "b", "c", "d"]
    edges = [("a", "b"), ("b", "c"), ("c", "a"), ("c", "d")]
    assert spring_layout(names, edges) == spring_layout(names, edges)
    rows = layered_layout(names, edges, loops=[("c", "a")])
    assert rows["a"][1] < rows["b"][1] < rows["c"][1] < rows["d"][1]


def test_chart_history_thins_but_keeps_its_ends():
    """Intention: a long history is thinned in its old half, never cut, so both ends stay."""
    from warp2.app.feed import History
    history = History()
    for i in range(1000):
        history.add("x", i, at=float(i))
    times, values = history.of("x")
    assert values[0] == 0 and values[-1] == 999 and len(values) <= 700


def test_the_side_has_no_eye_panel_and_every_page_still_opens(app, tmp_path, monkeypatch):
    """Intention (BUILD_LOG 1480): "lets get rid of the eye in use now" - the right side carries only what the warp does;
    (BUILD_LOG 1642c) every opener still opens its tab, made when shown."""
    from pathlib import Path
    from warp2.app.feed import Feed
    from warp2.app.window import WarpWindow
    monkeypatch.setattr(Feed, "start", lambda self: None)
    window = WarpWindow(Path("."), tmp_path / "state")
    from PySide6.QtCore import Qt
    window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    window.show()
    try:
        window.open_page("eye_tree")
        _pump(app, 0.1)
        assert not hasattr(window.now, "carry") and not hasattr(window.page("eye_tree"), "now")
        window.feed.standing.emit({"doing": "Warp working"})
        _pump(app, 0.1)
        assert window.now.doing.text() == "Warp working"
        window.open_cap("work:later")
        window._add_caps([{"key": "work:later", "name": "Later", "kind": "work"}])
        _pump(app, 0.1)
        assert window.stackedWidget.currentWidget() is window.cap_pages["work:later"]
        assert window.page("work:later") is not None and window.page("eye_tree") is None
        from warp2.app.parts.tiles import HeldTile
        for key in HeldTile.DESTINATIONS.values():
            window.open_page(key)
            _pump(app, 0.05)
            assert window.stackedWidget.currentWidget() is window.pages[key]
            assert window.page(key) is not None, key
        _pump(app, 0.6)
        window.grab().save(str(tmp_path / "side.png"))
    finally:
        window.close()


def test_live_feed_updates_while_full_snapshot_is_waiting(app, tmp_path, monkeypatch):
    """Intention: a slow store cannot freeze the active Eye's update signal."""
    from threading import Event
    from warp2.app.feed import Feed
    from warp2.ui.snapshot import ObserverSnapshot
    release = Event()
    monkeypatch.setattr(ObserverSnapshot, "read_part", lambda self, name: (release.wait(10), {})[1])
    feed = Feed(tmp_path, tmp_path / "state")
    monkeypatch.setattr(feed.reader, "_quick", lambda: {"doing": "still working"})
    readings = []
    feed.standing.connect(readings.append)
    feed.start()
    try:
        for _ in range(20):
            _pump(app, 0.1)
            if readings:
                break
        assert readings and readings[0]["doing"] == "still working"
    finally:
        release.set()
        feed.close()


def test_a_page_shown_again_draws_what_it_last_read_at_once(app, tmp_path, monkeypatch):
    """Intention (BUILD_LOG 1643c): Capabilities, a capability's tab and Home's outline keep their last answer
    (warp2/app/lean/last_read.py), so shown again after being let go they are filled at once, not empty until the whole
    record is walked again."""
    from pathlib import Path
    from warp2.app.feed import Feed
    from warp2.app.lean import last_read
    from warp2.app.window import WarpWindow
    monkeypatch.setattr(Feed, "start", lambda self: None)
    cap = {"key": "work:later", "name": "Later", "kind": "work", "says": "work for later"}
    standing = {"runs": 3, "ago": 60.0, "last": {"outcome": "ok"}, "outcomes": {"ok": 3}, "record": {"runs": 3}}
    last_read.keep("capabilities", {"rows": [(cap, standing)], "held": []})
    last_read.keep("home:outline", {"rows": [(cap, standing)], "held": []})
    window = WarpWindow(Path("."), tmp_path / "state")
    from PySide6.QtCore import Qt
    window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    window.show()
    try:
        _pump(app, 0.1)
        assert len(window.page("home").tiles.tiles) >= 1, "Home's outline drawn at once"
        window.open_page("capabilities")
        _pump(app, 0.1)
        assert window.page("capabilities").table.rowCount() >= 1, "Capabilities drawn at once"
    finally:
        window.close()


def test_each_part_of_the_reading_is_shown_as_soon_as_it_is_read(app, tmp_path, monkeypatch):
    """Intention (BUILD_LOG 1644c): a slow part does not hold the others back - the cheap parts are read first and
    arrive while it is still being read, the slow one is shown from the last reading and named as such until it ends."""
    from threading import Event
    from warp2.app.feed import Feed
    from warp2.ui.snapshot import ObserverSnapshot
    slow = Event()
    reads: list = []

    def read_part(self, name):
        """Intention: every part cheap but the knowledge graph, which waits until the test lets it go."""
        reads.append(name)
        if name == "kg":
            slow.wait(20)
            return {"total_facts": 7}
        return {"done": 3} if name == "ledger" else []
    monkeypatch.setattr(ObserverSnapshot, "read_part", read_part)
    feed = Feed(tmp_path, tmp_path / "state")
    feed.reader.base = {"kg": {"total_facts": 1}}
    readings = []
    feed.snapshot.connect(readings.append)
    feed.start()
    try:
        for _ in range(100):
            _pump(app, 0.1)
            if any(r.get("ledger", {}).get("done") == 3 for r in readings):
                break
        early = [r for r in readings if r.get("ledger", {}).get("done") == 3]
        assert early, "the cheap parts arrived while the slow one was still being read"
        assert early[-1]["kg"] == {"total_facts": 1} and "kg" in early[-1]["from_last"]
        assert reads.index("kg") == len(reads) - 1, "the cheap parts are read first"
        slow.set()
        for _ in range(100):
            _pump(app, 0.1)
            if any((r.get("kg") or {}).get("total_facts") == 7 for r in readings):
                break
        last = [r for r in readings if (r.get("kg") or {}).get("total_facts") == 7]
        assert last and last[-1]["from_last"] == []
    finally:
        slow.set()
        feed.close()


def test_a_style_sheet_file_is_read_once_not_once_per_widget(app, monkeypatch):
    """WHAT THE WINDOW FROZE ON MOST (2026-12-05).

    Intention: its own record of its freezes had 403 of them inside the
    library's `getStyleSheetFromFile`, 523 seconds in all — the file read off
    the disk again for every widget made, which is why a tab stayed blank
    while it opened. Read once by its path, kept while the window runs.
    """
    from qfluentwidgets.common import style_sheet as sheets
    from warp2.app import theme

    reads = []

    def counting(path):
        """Intention: stands in for the library's own read, counting the files it is asked for."""
        reads.append(str(path))
        return "QWidget { }"

    monkeypatch.setattr(sheets, "getStyleSheetFromFile", counting)
    monkeypatch.setattr(sheets, "_warp_holds_them", False, raising=False)
    assert theme.hold_the_style_sheets() is True
    assert sheets.getStyleSheetFromFile("a.qss") == "QWidget { }"
    assert sheets.getStyleSheetFromFile("a.qss") == "QWidget { }"
    assert sheets.getStyleSheetFromFile("b.qss") == "QWidget { }"
    assert reads == ["a.qss", "b.qss"]
    # Intention: put in place once — a second call leaves the one holding it.
    held = sheets.getStyleSheetFromFile
    assert theme.hold_the_style_sheets() is True
    assert sheets.getStyleSheetFromFile is held
