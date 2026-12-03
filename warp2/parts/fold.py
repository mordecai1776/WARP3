# WARP3/warp2/parts/fold.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/parts/fold.py
#  Used by   : warp2/models/worker.py (Worker.prompt — a file too big to write
#              back is SHOWN in its parts, folded to fit what the model can
#              read).
#  Uses      : stdlib ast; the connection web warp2/parts/web.py makes,
#              handed in by the worker.
#  Description:
#    A view of one file that fits a budget: the part the work is about in
#    full, then the parts nearest to it in full while there is room, and every
#    other part folded to its first line. As the file grows the view folds
#    more of it, a part at a time — never all at once.
#  User intention (Andrew, 2026-09-23): "This should be a smooth system" —
#    "nothing is done in chunks. Everything is done at a gradient that can be
#    weighted or done by exact mathematical principal for the situation."
#    Measured that day: the model asked to connect `curve` in
#    spot/expressible.py was shown the first 15,651 characters of the file —
#    all of it the opening comment — and never saw `curve` at all.
# ============================================================================
from __future__ import annotations

import ast

FOLDED = "  # folded here: {lines} lines, kept exactly as they are"


class Part:
    """One top-level piece of the file: its full text (with the comments above it), its folded text, and the names it uses."""

    def __init__(self, node, lines: list, index: int, after: int) -> None:
        """Intention: read one top-level part's line span, full text with its comments, the names it
        uses, and its folded text.
        """
        start = min([node.lineno] + [d.lineno for d in getattr(node, "decorator_list", [])])
        self.start, self.end, self.index = start, node.end_lineno or node.lineno, index
        self.name = getattr(node, "name", "")
        # Intention: THE COMMENTS ABOVE A PART ARE PART OF IT. Andrew's
        # intention notes sit there, so the part is shown with them or not at
        # all; folded, it keeps only the lines that say what it is.
        self.full = "".join(lines[after:self.end])
        self.uses = {n.id for n in ast.walk(node) if isinstance(n, ast.Name)} | \
                    {n.attr for n in ast.walk(node) if isinstance(n, ast.Attribute)}
        self.folded = self._fold(node, lines)

    def _fold(self, node, lines: list) -> str:
        """Intention: a definition folds to the lines that say what it is; anything else is short and stays whole."""
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) or not node.body:
            return "".join(lines[self.start - 1:self.end])
        head_end = node.body[0].lineno - 1
        head = "".join(lines[self.start - 1:head_end]).rstrip("\n")
        return head + FOLDED.format(lines=self.end - head_end) + "\n"


class Fold:
    """Fits a file into a budget of characters, the nearest parts first."""

    def __init__(self, budget: int) -> None:
        """Intention: keep the number of characters the file must fit into."""
        self.budget = int(budget)

    def parts(self, source: str) -> list:
        """Intention: the file as its top-level pieces, in order; [] when it does not parse."""
        try:
            tree = ast.parse(source)
        except SyntaxError:
            return []
        lines = source.splitlines(keepends=True)
        out, after = [], 0
        for index, node in enumerate(tree.body):
            out.append(Part(node, lines, index, after))
            after = out[-1].end
        return out

    @staticmethod
    def nearness(part: Part, focus: Part | None, count: int, linked=()) -> float:
        """How near a part is to the one the work is about: 1 for it, falling smoothly with distance.

        Intention: TWO DISTANCES, BOTH MEASURED. A part the focus uses, or one
        that uses the focus, is one step away; any other part is as far as its
        place in the file. Nearness is 1 / (1 + steps), so there is no line
        where a part stops counting — only a budget that runs out.
        """
        if focus is None:
            return 1.0 / (1 + part.index)
        if part is focus:
            return 1.0
        near = (part.name and (part.name in focus.uses or part.name in linked)) or \
               (focus.name and focus.name in part.uses)
        steps = 1 if near else 1 + abs(part.index - focus.index) / max(1, count)
        return 1.0 / (1 + steps)

    def view(self, source: str, focus: str = "", linked=()) -> str:
        """The file within the budget: nearest parts whole, the rest folded, in the file's own order.

        Intention: `linked` is the part's connection web (warp2/parts/web.py)
        — the names of the parts it touches — so the parts the web names are
        one step away and open first.
        """
        source = str(source or "")
        if len(source) <= self.budget or self.budget <= 0:
            return source
        parts = self.parts(source)
        if not parts:
            return source[:self.budget]
        target = next((p for p in parts if p.name and p.name == focus.split(".")[0]), None)
        shown = {p.index: p.folded for p in parts}
        # Intention: THE PART THE WORK IS ABOUT IS ALWAYS WHOLE, whatever the
        # budget — asked to change what it cannot see, a model can only guess.
        if target is not None:
            shown[target.index] = target.full
        spent = sum(len(text) for text in shown.values())
        linked = {str(name).split(".")[0] for name in linked}
        for part in sorted(parts, key=lambda p: -self.nearness(p, target, len(parts), linked)):
            grow = len(part.full) - len(shown[part.index])
            if grow > 0 and spent + grow <= self.budget:
                shown[part.index] = part.full
                spent += grow
        return "\n".join(shown[p.index].rstrip("\n") for p in parts) + "\n"
