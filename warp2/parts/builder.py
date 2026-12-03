# WARP3/warp2/parts/builder.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/parts/builder.py
#  Used by   : warp2/models/worker.py (a new file is built in parts before it
#              is ever asked for whole), warp2/parts/__init__.py.
#  Uses      : warp2/parts/{piece,skeleton,outline_of_a_test,outline_ask,
#              simple_body,body_ask,imports_fill,header_write,part_check}.py;
#              warp2/parts/from_siblings.py (a part the tree already writes
#              one common way), handed in by warp2/models/roster.py.
#  Description:
#    A new file, built part by part, each part by the smallest thing that can
#    do it: the outline by code when code knows it (a test), else by a model;
#    each function by code when code can write it, else by a model, one at a
#    time and checked alone — a refused part is asked again at once, from
#    the other model; the imports and the header by code. The joined file
#    then goes through the whole gate like any other.
#  User intention (Andrew, 2026-09-18):
#    "it should also be trying to do every part of a task with smaller or
#    simpler parts." Per part of the file, file work first.
# ============================================================================
from __future__ import annotations

import textwrap
import time

from warp2.parts.body_ask import BodyAsk
from warp2.parts.header_write import HeaderWrite
from warp2.parts.imports_fill import ImportsFill
from warp2.parts.outline_ask import OutlineAsk
from warp2.parts.outline_of_a_test import OutlineOfATest
from warp2.parts.part_check import PartCheck
from warp2.parts.piece import CODE, Piece
from warp2.parts.simple_body import SimpleBody
from warp2.parts.skeleton import Skeleton

# Intention: the kinds that make a NEW file. A revise already asks for one
# function at a time when its test names the one that failed.
KINDS = ("build", "test", "design_test")


class PartsBuilder:
    """Builds one new file in parts, or says it could not and the whole-file ask runs."""

    def __init__(self, root, table=None) -> None:
        """Intention: every part-doer, smallest first where there is a choice."""
        self.outline_of_a_test = OutlineOfATest(root)
        self.outline_ask = OutlineAsk()
        self.simple_body = SimpleBody()
        self.body_ask = BodyAsk()
        self.imports = ImportsFill(root, table)
        self.header = HeaderWrite()
        # Intention: THE COMMON SET, BEFORE ANY MODEL (Andrew, 2026-09-23).
        # The roster hands in a FromSiblings; None asks the models as before.
        self.siblings = None
        self.check = PartCheck()

    def can_build(self, kind: str, path: str, context: dict) -> bool:
        """Intention: a new Python file of a kind that makes one — not a file being repaired."""
        return kind in KINDS and path.endswith(".py") and not context.get("previous")

    def build(self, worker, item: dict, sliced: dict, path: str, first: str) -> dict | None:
        """The attempt, shaped as the worker's own; None when there was no outline.

        Intention: None is not a failure — it hands the unit to the bigger
        way, the whole file asked of one model, exactly as before.
        """
        started = time.monotonic()
        kind = str(item.get("kind") or "")
        context = sliced.get("context") or {}
        pieces = []
        outline, by = self._outline(worker, first, kind, item, sliced, path)
        if not outline.stubs():
            return None
        pieces.append(Piece("outline", "outline", by, 1))
        plan = outline.source
        intention = str(context.get("proves_intention") or "")
        second = worker.fleet.second(kind, after=first) or first
        for name in outline.stubs():
            outline, piece = self._part(worker, outline, name, path, plan, intention, (first, second))
            pieces.append(piece)
            if piece.issue:
                # Intention: one part no one could write sinks the file; the
                # rest are not asked for, so no time goes on a file that will
                # be refused anyway. The complaint names the part.
                return self._attempt(first, path, "", pieces, started,
                                     f"part `{name}` could not be written: {piece.issue}")
        code, added = self.imports(path, outline.source)
        pieces.append(Piece("imports", "imports", CODE, 1 if added else 0))
        code = self.header(path, code, kind, intention, str(context.get("intention_source") or ""))
        pieces.append(Piece("header", "header", CODE, 1))
        return self._attempt(first, path, code, pieces, started, "")

    def _outline(self, worker, first, kind, item, sliced, path) -> tuple:
        """Intention: code's outline when it knows it for sure, else the model's."""
        known = self.outline_of_a_test(kind, sliced.get("context") or {})
        if known:
            return Skeleton(known), CODE
        return self.outline_ask(worker, first, item, sliced, path), first

    def _part(self, worker, outline, name, path, plan, intention, models) -> tuple:
        """One part: code if it can, else each model once, told why the last was refused.

        Intention: the second try goes to the other model, because the same
        small model told its reason does not always learn from being told.
        """
        stub = outline.part(name)
        simple = self.simple_body(name, stub, outline.parameters(name))
        if simple:
            return outline.fill(name, simple), Piece(name, "body", CODE, 1)
        # Intention: A PART THE TREE ALREADY WRITES ONE COMMON WAY is written
        # that way by code (warp2/parts/from_siblings.py) — if it passes the
        # part's own check and fits the file. Otherwise the models are asked.
        if self.siblings is not None:
            written, source = self.siblings(name, stub, outline.parameters(name))
            if written and not self.check.issue(textwrap.dedent(written)):
                try:
                    return outline.fill(name, written), Piece(name, "body", f"{CODE}:{source}", 1)
                except (KeyError, ValueError):
                    pass
        piece = Piece(name, "body")
        for model in dict.fromkeys(models):
            piece.tries += 1
            written, why = self.body_ask(worker, model, name, stub, path, plan, intention, piece.issue)
            if written:
                try:
                    filled = outline.fill(name, written)
                except (KeyError, ValueError) as exc:
                    piece.issue = f"it would not fit into the file: {exc}"
                    continue
                piece.by, piece.issue = model, ""
                return filled, piece
            piece.issue = why
        return outline, piece

    @staticmethod
    def _attempt(model, path, code, pieces, started, said) -> dict:
        """Intention: the same shape `Worker._attempt` answers with, plus the parts."""
        return {"model": model, "files": {path: code} if code else {}, "said": said,
                "issues": [], "seconds": round(time.monotonic() - started, 3),
                "parts": [p.says() for p in pieces]}
