# WARP2/warp2/app/parts/eye_web.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/app/parts/eye_web.py
#  Used by   : warp2/app/parts/eye_now.py (the web in use, down the right of
#              the Eye tab).
#  Uses      : warp2/app/parts/graph.py (GraphView, Link — the same graph a
#              person moves around in on the KG tab), warp2/app/theme.py,
#              PySide6.
#  Description:
#    THE EYE'S WEB IN USE, drawn. The names the Eye is using this moment are
#    bright dots; the other names of their group that stand in a relation
#    with them are quieter dots around them; every relation that stands
#    between any two of them is a line — green when they go together, red
#    when they are opposites, thicker the stronger. So the part of the Eye in
#    use is seen as the web it is, not as a list. Drag, zoom and click as on
#    any graph; clicking a name picks it. When the web is bigger than the view
#    can show readably, one name is the focus and only its ties are drawn;
#    clicking a dot walks there.
#  User intention (Andrew, 2026-09-26): "I should see the eye web currently
#    used on the right". "make sure the in use is navagatable for when it
#    is large."
# ============================================================================
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPen

from warp2.app import theme
from warp2.app.parts.graph import GraphView, Link


class SignedLink(Link):
    """A relation: green together, red opposite, as thick as it is strong."""

    def __init__(self, a, b, label: str, value: float) -> None:
        """Intention: the link with its weight, set before it is first drawn."""
        self.value = float(value)
        super().__init__(a, b, label)

    def light(self, on: bool) -> None:
        """Intention: its sign's colour always; brighter and thicker when one of its ends is lit."""
        colour = QColor(theme.GOOD if self.value >= 0 else theme.BAD)
        colour.setAlpha(255 if on else 150)
        self.setPen(QPen(colour, (1.0 + 3.0 * abs(self.value)) * (1.4 if on else 1.0)))


def ties_of(name: str, relations: list, among: set) -> set:
    """Intention: the names tied to one name by a relation that stands, among some names."""
    out = set()
    for a, b, _v, _c in relations:
        if a == name and b in among:
            out.add(b)
        elif b == name and a in among:
            out.add(a)
    return out


def web_of(in_use: list, relations: list, group: list) -> tuple:
    """The nodes and signed edges of the web in use: ([{id, label, colour, size}], [(a, b, label, value)]).

    Intention: the names in use, and every other name of their group tied
    to one of them by a relation that stands — the web they are using; the
    lines are every standing relation among all of these.
    """
    using = [str(n) for n in dict.fromkeys(in_use)]
    near = set(using)
    group = set(group or ())
    for a, b, _v, _c in relations:
        if a in near and b in group:
            near.add(b)
        elif b in near and a in group:
            near.add(a)
    nodes = [{"id": n, "label": n.split(": ", 1)[-1], "colour": theme.WARN if n in using else "#64748B",
              "size": 12 if n in using else 7, "tip": n} for n in sorted(near, key=lambda n: (n not in using, n))]
    edges = [(a, b, f"{float(v):+.2f}", float(v)) for a, b, v, _c in relations if a in near and b in near]
    return nodes, edges


class EyeWeb(GraphView):
    """The web the Eye is using, as a graph — whole while it fits, else walked one name at a time."""

    # Intention: the room one dot needs to be read, in the view's own pixels.
    ROOM = 46

    def fits(self) -> int:
        """Intention: how many dots this view can show and still be read — from its own size, not a set number."""
        return max(4, (self.width() * self.height()) // (self.ROOM * self.ROOM))

    def show_web(self, in_use: list, relations: list, group: list, focus: str = "", whole: bool = False) -> dict:
        """The web in use drawn fresh, its links coloured by their sign. What was shown: {"shown", "of", "focus"}.

        Intention: NAVIGABLE WHEN LARGE (Andrew, 2026-09-26: "make sure the in
        use is navagatable for when it is large"). While the whole web fits
        the view, it is all drawn. When it does not, one name is the focus
        and only it and the names tied to it are drawn; clicking a dot walks
        the focus there (see `step`). The focus starts on the name in use
        with the most ties.
        """
        nodes, edges = web_of(in_use, relations, group)
        self.web = (list(in_use), list(relations), list(group))
        names = {n["id"] for n in nodes}
        focus = focus if focus in names else ""
        if not whole and len(nodes) > self.fits():
            using = [n for n in in_use if n in names] or sorted(names)
            focus = focus or max(using, key=lambda n: (len(ties_of(n, relations, names)), n))
            keep = {focus} | ties_of(focus, relations, names)
            nodes = [n for n in nodes if n["id"] in keep]
            edges = [e for e in edges if e[0] in keep and e[1] in keep]
        else:
            focus = ""
        self.focus = focus
        self.values = {(a, b): v for a, b, _l, v in edges}
        # A dense web used to scan all of a dot's existing links for every
        # edge. During this fresh drawing, remember each undirected pair once.
        self._drawing_links = set()
        try:
            self.show_graph(nodes, [(a, b, label) for a, b, label, _v in edges], focus=focus)
        finally:
            self._drawing_links = None
        return {"shown": len(nodes), "of": len(names), "focus": focus}

    def step(self, name: str) -> dict:
        """Intention: the focus walked to one name, when the web is being walked; the whole web kept when it fits."""
        if not getattr(self, "web", None):
            return {}
        return self.show_web(*self.web, focus=name)

    def fit(self) -> None:
        """Intention: the web filling the view — a margin that follows the web's own size, so a small web is not lost in the middle."""
        rect = self.scene().itemsBoundingRect()
        pad = max(rect.width(), rect.height()) * 0.12 + 12
        rect = rect.adjusted(-pad, -pad, pad, pad)
        self.scene().setSceneRect(rect)
        self.fitInView(rect, Qt.AspectRatioMode.KeepAspectRatio)
        self._labels()

    def _add_link(self, a: str, b: str, label: str) -> None:
        """Intention: one signed link between two things already in the scene, once."""
        if a not in self.dots or b not in self.dots:
            return
        drawing = getattr(self, "_drawing_links", None)
        if drawing is not None:
            pair = (a, b) if a <= b else (b, a)
            if pair in drawing:
                return
            drawing.add(pair)
        elif any((link.a.name, link.b.name) in ((a, b), (b, a)) for link in self.dots[a].links):
            # Interactive expansion/collapse can remove edges; outside a
            # fresh drawing the scene itself remains the source of truth.
            return
        value = getattr(self, "values", {}).get((a, b), getattr(self, "values", {}).get((b, a), 0.0))
        link = SignedLink(self.dots[a], self.dots[b], label, value)
        self.scene().addItem(link)
        self.dots[a].links.append(link)
        self.dots[b].links.append(link)
