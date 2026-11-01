# WARP2/warp2/app/parts/eye_now.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/app/parts/eye_now.py
#  Used by   : warp2/app/pages/eye_tree.py (always on, down the right of the
#              Eye tree tab).
#  Uses      : state/models/eye/now.json (written by the WARP's Eye every
#              time it looks or a part reads alone — projects/behemoth_eye/eye/
#              warp_eye.py), warp2/app/parts/{eye_web,relation_bars,worker}.py,
#              warp2/app/pages/capability.py (ago), PySide6, qfluentwidgets;
#              (stdlib) json, time, pathlib.
#  Description:
#    WHAT THE EYE IS USING NOW, always in view while the Eye tab is open, as
#    part of the Now view down the right — under what the warp is doing. It says what the Eye is doing (a
#    look at a piece, or one part reading alone), how long ago, and how new
#    it was; THE WEB IN USE, drawn (parts/eye_web.py): the names in use and
#    their group's names tied to them, joined by the relations that stand;
#    the pairs that fired, cycle by cycle, or the part's own concepts
#    and the group it brought in, as bars; the actions it took.
#    NAVIGABLE: the group in use is shown as its path from the top of the
#    tree down — every step a link — and its sides under it; every name is a
#    link too. Clicking any of them picks it in the tree and in "One name".
#    AND WHEN IT IS LARGE: the web is walked one name at a time (its ties
#    only) once it is bigger than the view can show; every name in use is in
#    a list with a find box; the cycles say how many fired instead of
#    listing names nobody could read.
#    Read again on every quick reading (about a second), only when the Eye
#    has written a new moment.
#  User intention (Andrew, 2026-09-26): "the eye tab should have and active
#    thing constant on the right like the warp" — "it should show the one in
#    use that can be navigated through." "I should see the eye web
#    currently used on the right".
# ============================================================================
from __future__ import annotations

import json
import time
from html import escape
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QVBoxLayout
from PySide6.QtWidgets import QListWidgetItem
from qfluentwidgets import BodyLabel, CaptionLabel, ListWidget, SearchLineEdit, StrongBodyLabel, SubtitleLabel

from warp2.app import theme
from warp2.app.pages.capability import ago
from warp2.app.parts.eye_web import EyeWeb
from warp2.app.parts.relation_bars import RelationBars
from warp2.app.parts.worker import later


def read(path: Path) -> dict:
    """Intention: the moment the Eye last wrote; {} when there is none."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def in_use(now: dict) -> list:
    """Intention: every name the moment used — what fired, or the part's own and what it brought."""
    if now.get("kind") == "part":
        return list(dict.fromkeys(list(now.get("own") or []) + list(now.get("brought") or [])))
    return list(dict.fromkeys(n for _c, names in now.get("cycles") or [] for n in names))


def path_to(tree: dict | None, names: list) -> list:
    """The groups from the top of the tree down to the smallest one holding every name in use that is in the tree.

    Intention: the same rule the Eye gives a part its group by
    (hierarchy.py `group_of`), so the window shows the group the Eye uses.
    """
    if not tree:
        return []
    wanted = set(names) & set(tree.get("members") or [])
    if not wanted:
        return []
    out, node = [tree], tree
    while True:
        inner = next((s for s in node.get("sides") or [] if wanted <= set(s.get("members") or [])), None)
        if inner is None:
            return out
        out.append(inner)
        node = inner


def link(key: str, words: str, colour: str = theme.ACCENT) -> str:
    """Intention: one clickable word, carrying what it points at."""
    return f"<a href='{escape(key, quote=True)}' style='color:{colour}; text-decoration:none'>{escape(words)}</a>"


class EyeNow(QFrame):
    """What the Eye uses this moment, and the way to it through the tree."""

    group_picked = Signal(int)
    name_picked = Signal(str)
    using = Signal(list)

    def __init__(self, state, parent=None) -> None:
        """Intention: the heading, what it is doing, the path to its group, what fired, and what it did."""
        super().__init__(parent)
        self.path = Path(state) / "models" / "eye" / "now.json"
        self.stamp = None
        self.now: dict = {}
        self.tree: dict | None = None
        self.relations: list = []
        self.setObjectName("eyenow")
        self.setStyleSheet("#eyenow {border-top: 1px solid rgba(148,163,184,60); background: transparent}")
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 12, 0, 0)
        box.setSpacing(8)
        box.addWidget(SubtitleLabel("The Eye, in use now"))
        self.doing = StrongBodyLabel("Waiting for the Eye's first live update")
        self.doing.setWordWrap(True)
        box.addWidget(self.doing)
        self.when = CaptionLabel("")
        self.when.setTextColor("#64748B", "#94A3B8")
        box.addWidget(self.when)
        box.addWidget(self._caption("Its group — click to go there"))
        self.route = BodyLabel("")
        self.route.setWordWrap(True)
        self.route.setTextFormat(Qt.TextFormat.RichText)
        self.route.linkActivated.connect(self._went)
        box.addWidget(self.route)
        box.addWidget(self._caption("The web in use — green together, red opposite"))
        self.web = EyeWeb()
        self.web.setFixedHeight(270)
        self.web.picked_thing.connect(self._walk)
        box.addWidget(self.web)
        self.web_note = CaptionLabel("")
        self.web_note.setTextColor("#64748B", "#94A3B8")
        self.web_note.setWordWrap(True)
        self.web_note.setTextFormat(Qt.TextFormat.RichText)
        self.web_note.linkActivated.connect(self._went)
        box.addWidget(self.web_note)
        # Intention: EVERY NAME IN USE, found by any part of it — the way in
        # when there are more than can be read at once.
        self.find = SearchLineEdit()
        self.find.setPlaceholderText("Find a name in use")
        self.find.textChanged.connect(self._filter)
        box.addWidget(self.find)
        self.names = ListWidget()
        self.names.setFixedHeight(150)
        self.names.itemClicked.connect(lambda item: self._walk(item.data(Qt.ItemDataRole.UserRole)))
        box.addWidget(self.names)
        box.addWidget(self._caption("What it used"))
        self.used = BodyLabel("")
        self.used.setWordWrap(True)
        self.used.setTextFormat(Qt.TextFormat.RichText)
        self.used.linkActivated.connect(self._went)
        box.addWidget(self.used)
        self.bars = RelationBars("")
        self.bars.setVisible(False)
        box.addWidget(self.bars)
        box.addWidget(self._caption("What it did"))
        self.did = BodyLabel("")
        self.did.setWordWrap(True)
        box.addWidget(self.did)
        box.addStretch(1)
        self._asked = False
        self.in_use_groups: list = []

    @staticmethod
    def _caption(words: str) -> CaptionLabel:
        """Intention: a quiet heading over one part of the view."""
        label = CaptionLabel(words)
        label.setTextColor("#64748B", "#94A3B8")
        return label

    def tick(self, _stand: dict = None) -> None:
        """Intention: on each quick reading, the moment read again off the window's thread — only when the Eye wrote a new one."""
        if self.now:
            self.when.setText(self._when())
        try:
            stamp = self.path.stat().st_mtime_ns
        except OSError:
            return
        if stamp == self.stamp or self._asked:
            return
        self._asked = True

        def received(now):
            """Intention: the Eye's moment came back — allow the next read, and fill only when there is something new."""
            self._asked = False
            if now:
                self.stamp = stamp
                self._fill(now)
        later(lambda: read(self.path), received, lambda _w: setattr(self, "_asked", False))

    def set_side(self, side: dict) -> None:
        """Intention: the side the page shows — its tree, for the path to the group in use, and its relations, for the web."""
        self.tree = (side or {}).get("tree")
        self.relations = (side or {}).get("relations") or []
        if self.now:
            self._fill(self.now)

    def _when(self) -> str:
        """Intention: how long ago, and how new what it saw was."""
        gap = self.now.get("gap")
        return (f"{ago(time.time() - float(self.now.get('at') or 0))}"
                + (f" · {float(gap):.0%} new" if gap is not None else ""))

    def _fill(self, now: dict) -> None:
        """Intention: the moment drawn, and the groups in use given to the page to ring."""
        self.now = now or {}
        if not self.now:
            return
        names = in_use(self.now)
        if self.now.get("kind") == "part":
            self.doing.setText(f"{self.now.get('part')} reading alone")
            strengths = self.now.get("strengths") or {}
            self.bars.set(sorted(((n.split(': ', 1)[-1], v) for n, v in strengths.items()),
                                 key=lambda r: -abs(r[1]))[:10])
            self.bars.setVisible(bool(strengths))
            brought = self.now.get("brought") or []
            self.used.setText(("brought its group: " + ", ".join(link(f"n:{n}", n) for n in brought))
                              if brought else "its own concepts only")
            self.did.setText("")
        else:
            self.doing.setText(f"a {'quiet ' if self.now.get('quiet') else ''}look at {self.now.get('piece')}")
            cycles = [(c, fired) for c, fired in self.now.get("cycles") or [] if fired]
            # Intention: names inline while they can be read; counts when there
            # are more than the web can show, with the list above to find them.
            many = sum(len(f) for _c, f in cycles) > self.web.fits()
            self.used.setText("<br>".join(
                f"cycle {c}: " + (f"{len(fired)} fired" if many else ", ".join(link(f"n:{n}", n) for n in fired))
                for c, fired in cycles) or "nothing fired")
            self.bars.set([])
            self.bars.setVisible(False)
            acts = self.now.get("actions") or []
            made = self.now.get("made") or []
            self.did.setText("; ".join(f"{a} → {c}" for a, c, _s in acts) + (f"; made {', '.join(made)}" if made else "")
                             or "no action taken")
        self.when.setText(self._when())
        steps = path_to(self.tree, names)
        self.route.setText(" › ".join(link(f"g:{s['uid']}", f"group {s['uid']} ({len(s.get('members') or [])})")
                                      for s in steps) or "no tree yet")
        if steps:
            below = steps[-1].get("sides") or []
            if below:
                self.route.setText(self.route.text() + "<br>sides: " + " | ".join(
                    link(f"g:{s['uid']}", f"group {s['uid']} ({len(s.get('members') or [])})", theme.QUIET) for s in below))
        self.group = (steps[-1].get("members") or []) if steps else []
        self._show_web(getattr(self.web, "focus", ""), whole=False)
        self._list(names)
        self.in_use_groups = [s["uid"] for s in steps[-1:]]
        self.using.emit(list(self.in_use_groups))

    def _show_web(self, focus: str, whole: bool) -> None:
        """Intention: the web drawn, and a line saying how much of it is shown and how to see the rest."""
        shown = self.web.show_web(in_use(self.now), self.relations, getattr(self, "group", []), focus, whole)
        if shown.get("focus"):
            self.web_note.setText(f"{shown['shown']} of {shown['of']} names — the ties of "
                                  f"<b>{shown['focus']}</b>; click a dot to walk the web, or "
                                  + link("w:whole", "see it whole"))
        else:
            self.web_note.setText(f"{shown.get('shown', 0)} names" + (f" · {link('w:walk', 'walk it')}"
                                                                    if shown.get("of", 0) > self.web.fits() else ""))

    def _list(self, names: list) -> None:
        """Intention: every name in use in the list, the ones that fired first at the top."""
        self.names.clear()
        for name in names:
            item = QListWidgetItem(name)
            item.setData(Qt.ItemDataRole.UserRole, name)
            self.names.addItem(item)
        self._filter(self.find.text())

    def _filter(self, words: str) -> None:
        """Intention: only the names holding the words shown in the list."""
        words = str(words or "").strip().lower()
        for i in range(self.names.count()):
            item = self.names.item(i)
            item.setHidden(bool(words) and words not in item.text().lower())

    def _walk(self, name: str) -> None:
        """Intention: a name reached — the web walked there when it is being walked, and the name shown on the page."""
        if name:
            if getattr(self.web, "focus", ""):
                self._show_web(name, whole=False)
            self.name_picked.emit(name)

    def _went(self, key: str) -> None:
        """Intention: a link followed — a group picked in the tree, or a name in "One name"."""
        kind, _, what = str(key).partition(":")
        if kind == "w":
            self._show_web(getattr(self.web, "focus", "") or "", whole=(what == "whole"))
        elif kind == "g":
            self.group_picked.emit(int(what))
        elif kind == "n":
            self.name_picked.emit(what)
