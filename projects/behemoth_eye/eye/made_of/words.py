# WARP3/projects/behemoth_eye/eye/made_of/words.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/made_of/words.py
#  Used by   : eye/made_of/tests/test_text_is_cut_at_its_own_joins.py; the later stages of docs/MADE_OF_PLAN.md.
#  Uses      : (stdlib) dataclasses, re.
#  Description:
#    TEXT CUT INTO ITS SMALLER THINGS AT ITS OWN JOINS. Text is the one kind of input whose smaller things are
#    already marked in it: a line ends, a sentence stops, a space parts two words. Cutting it in halves by
#    length, as cut.py cuts an array, would cut through the middle of words - so text is cut where it is
#    joined: lines, then sentences, then words. A level whose cut finds only what the level above already had
#    is left out (one sentence on its line is not two things). Every piece says where in the text it is, and
#    the pieces of a level with what lies between them are the text, exactly.
#  User intention (Andrew, 2026-12-03 16:30): "get that system set up for every modality". (2026-12-01 01:20):
#    "then lets get the sentence parts in".
# ============================================================================
"""Cut text into lines, sentences and words - where it is joined, never through a word."""
from __future__ import annotations

import re
from dataclasses import dataclass

# Intention: the joins, coarsest first. A line is what a line break ends; a sentence is what a full stop, a
# question mark or an exclamation mark ends when space or the line's end follows it (so the stop inside 3.5
# ends nothing); a word is what space does not break.
JOINS = (("line", re.compile(r"[^\n]+")),
         ("sentence", re.compile(r"\S.*?(?:[.!?]+(?=\s|$)|$)")),
         ("word", re.compile(r"\S+")))


@dataclass(frozen=True)
class TextPiece:
    """One smaller thing of a text: its words, what kind of join made it, and where in the text it is."""

    text: str
    kind: str
    where: tuple

    def name(self) -> str:
        """Intention: the place as words - "word at 4:9"."""
        return f"{self.kind} at {self.where[0]}:{self.where[1]}"


def _cut(piece: TextPiece, kind: str, join) -> list:
    """Intention: one piece cut at one kind of join; each smaller piece keeps its place in the WHOLE text."""
    start = piece.where[0]
    return [TextPiece(found.group(), kind, (start + found.start(), start + found.end()))
            for found in join.finditer(piece.text)]


def levels(text: str) -> list:
    """Intention: every level of the text, the whole first, then each kind of join that makes anything smaller."""
    out = [[TextPiece(str(text), "text", (0, len(str(text))))]]
    for kind, join in JOINS:
        under = [smaller for piece in out[-1] for smaller in _cut(piece, kind, join)]
        if under and [piece.where for piece in under] != [piece.where for piece in out[-1]]:
            out.append(under)
    return out


def smallest_first(text: str) -> list:
    """Intention: BOTTOM UP - words, then the sentences they make, then the lines, the whole text last."""
    return [piece for level in reversed(levels(text)) for piece in level]
